from dataclasses import dataclass
import logging
from multiprocessing import Queue
from multiprocessing.synchronize import Event as SyncEvent
import os
from typing import List, Optional

from archive_files.filters.group import FileFilterFactory
from archive_files.mp_common import guarded_mp_entrypoint, publish_to_queue, raise_on_shutdown
from archive_files.mp_logging import setup_mp_logging
from archive_files.progress import ProgressTracker

logger = logging.getLogger(__name__)


@dataclass
class ScannerWorkerArgs:
    """Arguments for scanner_worker function."""

    shutdown_event: SyncEvent
    path: str
    exclude_paths: List[str]
    queue: Queue
    filter_factory: FileFilterFactory
    progress: ProgressTracker
    log_queue: Optional[Queue] = None
    log_level: int = logging.DEBUG
    follow_symlinks: bool = False


@guarded_mp_entrypoint
def scanner_worker(args: ScannerWorkerArgs) -> None:
    """Main scanner worker function that processes directory trees."""
    # Configure logging for this worker process
    if args.log_queue is not None:
        setup_mp_logging(args.log_queue, args.log_level)

    exclude_paths = [os.path.abspath(p) for p in args.exclude_paths]

    # If the filter factory can provide files/folders to exclude, use them
    files_by_filter, excludes_by_filter = args.filter_factory.logical_pass()
    logger.debug(f"Files provided by filter: {files_by_filter}")
    logger.debug(f"Excludes provided by filter: {excludes_by_filter}")

    exclude_paths.extend(excludes_by_filter)

    # Publish files provided directly by the filter
    for file_info in files_by_filter:
        publish_to_queue(args.queue, file_info, args.shutdown_event, logger=logger)

    # Create a filter function inside this process using the factory
    try:
        filter_fn = args.filter_factory.create_filter()
    except ValueError as e:
        logger.error(f"Error creating filter: {e}")
        return

    # Walk through the directory tree
    for root, _, files in os.walk(args.path, followlinks=args.follow_symlinks):
        raise_on_shutdown(args.shutdown_event)

        abs_root = os.path.abspath(root)

        # Check if this directory should be excluded
        if _is_directory_excluded(abs_root, exclude_paths):
            continue

        # Process files in this directory
        _process_files_in_directory(
            root,
            files,
            filter_fn,
            args.queue,
            args.shutdown_event,
            args.progress,
            args.follow_symlinks,
        )

    args.progress.mark_retrievals_complete()


def _is_directory_excluded(abs_root: str, exclude_paths: List[str]) -> bool:
    """Check if a directory should be excluded based on exclude paths."""
    return any(abs_root.startswith(exclude_path) for exclude_path in exclude_paths)


def _process_files_in_directory(
    directory: str,
    files: List[str],
    filter_fn,
    queue: Queue,
    shutdown_event: SyncEvent,
    progress: ProgressTracker,
    follow_symlinks: bool,
) -> None:
    """Process all files in a directory. Publish file info to the queue if it
    passes the filter."""
    for file in files:
        raise_on_shutdown(shutdown_event)

        full_path = os.path.join(directory, file)
        file_info = _get_file_info(full_path, follow_symlinks)

        if file_info and filter_fn(file_info):
            publish_to_queue(queue, file_info, shutdown_event, logger=logger)
            progress.increment_file_listed()


def _get_file_info(full_path: str, follow_symlinks: bool) -> Optional[tuple]:
    """Get file information (path, uid, gid) or None if file cannot be accessed."""
    try:
        stat = os.stat(full_path, follow_symlinks=follow_symlinks)
        return (full_path, stat.st_uid, stat.st_gid)
    except (OSError, FileNotFoundError, PermissionError) as e:
        logger.warning(f"Could not stat file {full_path}. {type(e).__name__}: {e}")
        return None
