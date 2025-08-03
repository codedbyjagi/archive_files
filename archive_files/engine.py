from dataclasses import dataclass
import logging
from multiprocessing import Event, Process, Queue
from multiprocessing.synchronize import Event as SyncEvent
from queue import Empty
import time
from typing import Any, Callable, Dict, List, Optional, Union

from archive_files.deduplicator import DeduplicatorWorkerArgs, deduplicator_worker
from archive_files.file_mover import FileMover
from archive_files.filters.group import FileFilterFactory
from archive_files.mp_common import guarded_mp_entrypoint, raise_on_shutdown
from archive_files.mp_logging import LoggingManager, setup_mp_logging
from archive_files.progress import ProgressTracker
from archive_files.scanner import ScannerWorkerArgs, scanner_worker
from archive_files.types import EndOfQueue, FileInfo
from archive_files.ui import AppUi

logger = logging.getLogger(__name__)

GRACEFUL_SHUTDOWN_TIMEOUT = 5  # seconds
EMPTY_QUEUE_TIMEOUT = 1


@dataclass
class MoverWorkerArgs:
    """Arguments for mover_worker function."""

    shutdown_event: SyncEvent
    in_queue: Queue
    mover_kwargs: Dict[str, Any]
    progress: ProgressTracker
    log_queue: Optional[Queue] = None
    log_level: int = logging.DEBUG


@guarded_mp_entrypoint
def mover_worker(args: MoverWorkerArgs) -> None:
    # Configure logging for this worker process
    if args.log_queue is not None:
        setup_mp_logging(args.log_queue, args.log_level)

    file_mover = FileMover(**args.mover_kwargs)
    while not raise_on_shutdown(args.shutdown_event):
        try:
            # avoid long time blocking call
            file_info = args.in_queue.get(timeout=EMPTY_QUEUE_TIMEOUT)
        except Empty:
            continue

        if file_info is EndOfQueue:
            logger.debug("Received end of queue signal.")
            break

        try:
            file_mover.process(file_info)
            args.progress.mark_success()
        except Exception as e:
            logger.error(f"Error processing {file_info[0]}: {e}")
            args.progress.mark_error()


def wait_for(processes: List[Process], timeout: float) -> bool:
    """
    Waits for `timeout` seconds on all `processes` to complete.

    Return True if any process not completed
    """
    start = time.time()
    remaining = timeout

    def all_completed():
        return all(not process.is_alive() for process in processes)

    for p in processes:
        if remaining <= 0:
            return not all_completed()
        p.join(remaining)
        remaining = timeout - (time.time() - start)

    return not all_completed()


class PipelineOrchestrator:
    """Orchestrates the file moving pipeline."""

    def __init__(
        self,
        ui: AppUi,
        search_paths: List[str],
        exclude_paths: List[str],
        filter: FileFilterFactory,
        mover: FileMover,
        progress: ProgressTracker,
        logging_manager: LoggingManager,
        num_writers: int = 1,
        queue_size: int = 100_000,
        follow_symlinks: bool = False,
    ):
        self.ui = ui
        self.ui_update_interval = 0.5  # seconds
        self.logging_manager = logging_manager
        self.queue_size = queue_size
        self.num_writers = num_writers

        # Extract logging configuration
        log_queue = logging_manager.log_queue
        log_level = logging_manager.log_level

        # shutdown event
        self.shutdown_event = Event()

        # Create queues
        self.scanner_queue: Queue[Union[FileInfo, None]] = Queue(maxsize=queue_size)
        self.deduped_queue: Queue[Union[FileInfo, None]] = Queue(maxsize=queue_size)

        # Create scanner args for each search path
        # TODO it make sense not split by search path/mount point, but (automatic)
        # by device, so benefit from paralell reads (and the user doesn't care about
        # mount points)
        self.scanner_args = [
            ScannerWorkerArgs(
                shutdown_event=self.shutdown_event,
                path=path,
                exclude_paths=exclude_paths,
                queue=self.scanner_queue,
                filter_factory=filter,
                progress=progress,
                log_queue=log_queue,
                log_level=log_level,
                follow_symlinks=follow_symlinks,
            )
            for path in search_paths
        ]

        self.deduplicator_args = DeduplicatorWorkerArgs(
            shutdown_event=self.shutdown_event,
            progress=progress,
            in_queue=self.scanner_queue,
            out_queue=self.deduped_queue,
            log_queue=log_queue,
            log_level=log_level,
        )

        self.mover_args = [
            MoverWorkerArgs(
                shutdown_event=self.shutdown_event,
                in_queue=self.deduped_queue,
                mover_kwargs=mover.ctor_args(),
                progress=progress,
                log_queue=log_queue,
                log_level=log_level,
            )
            for _ in range(num_writers)
        ]

    def _create_all_processes(self) -> tuple[List[Process], Process, List[Process]]:
        """Create all worker processes."""
        scanners = [
            Process(
                target=scanner_worker,
                args=(args,),
                name=f"Scanner-{i}",
            )
            for i, args in enumerate(self.scanner_args)
        ]

        deduplicator = Process(
            target=deduplicator_worker,
            args=(self.deduplicator_args,),
            name="Deduplicator",
        )

        movers = [
            Process(
                target=mover_worker,
                args=(args,),
                name=f"Mover-{i}",
            )
            for i, args in enumerate(self.mover_args)
        ]

        return scanners, deduplicator, movers

    def _start_processes(self, all_processes: List[Process]) -> None:
        """Start all processes."""
        for process in all_processes:
            process.start()

    def _wait_for_stage_completion(
        self,
        processes: List[Process],
        stage_name: str,
        completion_callback: Optional[Callable] = None,
    ) -> None:
        """Wait for a pipeline stage to complete and handle UI updates."""
        while wait_for(processes, timeout=self.ui_update_interval):
            self.ui.update_progress()

        logger.debug(f"{stage_name} completed")
        if completion_callback:
            completion_callback()

    def _handle_graceful_shutdown(self, all_processes: List[Process]) -> None:
        """Handle graceful shutdown of all processes."""
        self.ui.display(
            f"User interruption received. Sending shutdown Event to all "
            f"processes. Waiting for {GRACEFUL_SHUTDOWN_TIMEOUT} seconds "
            "to complete ...",
            update_last_line=True,
        )
        logger.debug(
            f"Sending shutdown event to all processes. "
            f"Waiting for {GRACEFUL_SHUTDOWN_TIMEOUT} to finish..."
        )

        self.shutdown_event.set()
        wait_for(all_processes, GRACEFUL_SHUTDOWN_TIMEOUT)

        # Force terminate any remaining processes
        for process in all_processes:
            if process.is_alive():
                logger.debug(
                    f"Process {process.name} did not terminate gracefully. "
                    "Terminating it forcefully."
                )
                process.terminate()
                process.join(timeout=1)
                if process.is_alive():
                    logger.warning(
                        f"Process {process.name} (PID:{process.pid}) " "did not terminate on kill"
                    )

        self.ui.display("All Processes stopped.")

    def execute(self) -> None:
        """Execute the complete pipeline."""
        scanners, deduplicator, movers = self._create_all_processes()
        all_processes = scanners + [deduplicator] + movers

        try:
            self._start_processes(all_processes)

            # Wait for scanners to complete
            self._wait_for_stage_completion(
                scanners,
                "File scanning",
                # Signal end of scanning
                completion_callback=lambda: self.scanner_queue.put(EndOfQueue),
            )

            # Wait for deduplicator to complete
            def signal_movers():
                """Signal end of deduplication to each mover"""
                for _ in movers:
                    self.deduped_queue.put(EndOfQueue)

            self._wait_for_stage_completion(
                [deduplicator],
                "File deduplication",
                # Signal end to movers
                completion_callback=signal_movers,
            )

            # Wait for movers to complete
            self._wait_for_stage_completion(movers, "File moving")

        except KeyboardInterrupt:
            self._handle_graceful_shutdown(all_processes)
            # Empty line for final progress update
            self.ui.display("")
            raise
        finally:
            self.ui.update_progress()
