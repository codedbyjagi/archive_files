"""Provide functionality to archive files."""

import logging
import multiprocessing as mp
import os
from pathlib import Path
import sys
import tempfile
from typing import List, Optional

from archive_files.cli import DEMO_THROTTLE, parse_args
from archive_files.engine import PipelineOrchestrator, ProgressTracker
from archive_files.file_mover import COPY_THROTTLE_DEACTIVATED, FileMover
from archive_files.filters.group import UserGroupFilterFactory
from archive_files.lock_manager import LockError, LockManager
from archive_files.mp_logging import LoggingManager
from archive_files.ui import AppUi

logger = logging.getLogger("archive_files")

LOG_FILE_ENV_VAR = "AF_LOG_FILE"
LOCK_FILE_ENV_VAR = "AF_LOCK_FILE"

DEFAULT_LOG_FILE = "local_data/logs/app.log"
DEFAULT_LOCK_FILE = str(
    Path(tempfile.gettempdir()) / "archive_files.8afe68f1-f749-4e1f-8599-d53e2e569936.lock"
)
DEFAULT_SEARCH_PATHS = ["/"]

RETURN_CODE_SUCCESS = 0
RETURN_CODE_LOCK_ERROR = 1
RETURN_CODE_USER_INTERRUPTION = 2
RETURN_CODE_UNKNOWN_ERROR = 3


def get_lockfile_path() -> str:
    """Get the path for the lock file, either from environment variable or default."""
    return os.environ.get(LOCK_FILE_ENV_VAR, DEFAULT_LOCK_FILE)


def get_logfile_path() -> str:
    """Get the path for the log file, either from environment variable or default.

    Creates the log directory if it doesn't exist.
    """
    log_file = os.environ.get(LOG_FILE_ENV_VAR, DEFAULT_LOG_FILE)

    # Create log directory if needed
    log_file_path = Path(log_file)
    if log_file_path.parent and not log_file_path.parent.exists():
        log_file_path.parent.mkdir(parents=True, exist_ok=True)

    return log_file


def configure_logging(verbose: bool = False, log_file_path: Optional[str] = None) -> LoggingManager:
    """Configure centralized multiprocessing-safe logging."""
    log_level = logging.DEBUG if verbose else logging.INFO

    # Create and start the logging manager
    logging_manager = LoggingManager(log_file_path=log_file_path, log_level=log_level)
    logging_manager.start()

    # Configure main process logging to use the same queue
    logging_manager.configure_worker_logging()

    return logging_manager


def main():
    """Run the archive files command."""
    ui = None

    def print_in_panic(msg: str):
        if ui:
            ui.display(msg)
        else:
            print(msg)

    try:
        mp.set_start_method("spawn")
        args = parse_args()
        log_file = get_logfile_path()
        logging_manager = configure_logging(args.verbose, log_file)
    except Exception as exc:
        msg = f"App initialisation failed. {type(exc).__name__}: {exc}"
        logger.error(msg)
        logger.debug("Trace:\n", exc_info=exc)
        print_in_panic(msg)
        return RETURN_CODE_UNKNOWN_ERROR

    try:
        lock_file = get_lockfile_path()
        progress = ProgressTracker()
        ui = AppUi(log_file, lock_file, progress)

        def build_exclude_paths(cli_args: List[str], lockfile: str) -> List[str]:
            return cli_args + [lockfile]

        with LockManager(lock_file, group=args.group):
            ui.display_starting_message(args)

            # NOTE This could be further cli args
            # TODO add to acceptance tests
            queue_size = 100_000
            follow_symlinks = False
            preserve_permissions = True
            preserve_metadata = False
            copy = False
            filter_factory = UserGroupFilterFactory(args.group)

            PipelineOrchestrator(
                ui=ui,
                search_paths=args.search,
                exclude_paths=build_exclude_paths(args.exclude, lock_file),
                filter=filter_factory,
                mover=FileMover(
                    destination_root=args.dest,
                    dry_run=args.dry_run,
                    create_user_dir=args.create_user_dir,
                    follow_symlinks=follow_symlinks,
                    preserve_permissions=preserve_permissions,
                    preserve_metadata=preserve_metadata,
                    copy_instead_of_move=copy,
                    simulation_throttle=DEMO_THROTTLE if args.demo else COPY_THROTTLE_DEACTIVATED,
                ),
                progress=progress,
                num_writers=args.write_workers,
                queue_size=queue_size,
                follow_symlinks=follow_symlinks,
                logging_manager=logging_manager,
            ).execute()

            ui.display_completion_message()

    except LockError as exc:
        logger.warning(f"Lockfile can not be acquired: {exc}")
        print_in_panic(
            "Another process is currently running. Please try again later.\n"
            f"(Details: If process with PID={exc.pid} is not running, you can manually "
            f"remove the lock file at '{exc.log_file}' and retry.)"
        )
        return RETURN_CODE_LOCK_ERROR

    except KeyboardInterrupt:
        logger.info("User requested termination.")
        print_in_panic("Archiving process interrupted by user.")
        return RETURN_CODE_USER_INTERRUPTION

    except Exception as exc:
        logger.error(f"An error occurred: {exc}")
        logger.debug("Trace:\n", exc_info=exc)
        print_in_panic(f"An error occurred: {exc}\n" "Check the log file for more details.")
        return RETURN_CODE_UNKNOWN_ERROR

    finally:
        logging_manager.stop()

    return RETURN_CODE_SUCCESS


if __name__ == "__main__":
    sys.exit(main())
