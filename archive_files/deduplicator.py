from dataclasses import dataclass
import logging
from multiprocessing import Queue
from multiprocessing.synchronize import Event
import os
from queue import Empty
from typing import Optional

from archive_files.mp_common import guarded_mp_entrypoint, publish_to_queue, raise_on_shutdown
from archive_files.mp_logging import setup_mp_logging
from archive_files.progress import ProgressTracker
from archive_files.types import EndOfQueue, FileKey

logger = logging.getLogger(__name__)

EMPTY_QUEUE_TIMEOUT = 1  # sec


@dataclass
class DeduplicatorWorkerArgs:
    """Arguments for deduplicator_worker function."""

    shutdown_event: Event
    progress: ProgressTracker
    in_queue: Queue
    out_queue: Queue
    log_queue: Optional[Queue] = None
    log_level: int = logging.DEBUG


@guarded_mp_entrypoint
def deduplicator_worker(args: DeduplicatorWorkerArgs) -> None:
    # Configure logging for this worker process
    if args.log_queue is not None:
        setup_mp_logging(args.log_queue, args.log_level)

    seen: set[FileKey] = set()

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
            path, _, _ = file_info
            stat = os.stat(path, follow_symlinks=True)
            file_key: FileKey = (stat.st_dev, stat.st_ino)

            if file_key in seen:
                args.progress.mark_duplicate()
                logger.debug(f"Detected duplicate : {path}")
                continue

            seen.add(file_key)
            publish_to_queue(args.out_queue, file_info, args.shutdown_event, logger=logger)

        except (FileNotFoundError, PermissionError):
            # we can ignore this failure
            # (file might been moved or permission has changed since scanner got it)
            pass
        except Exception as e:
            logger.error(f"Deduplication failed on {file_info}: {e}")
            args.progress.mark_error()
