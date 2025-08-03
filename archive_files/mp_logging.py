import logging
import logging.handlers
import multiprocessing as mp
from multiprocessing import Queue
from multiprocessing.synchronize import Event
from queue import Empty
import sys
from typing import Optional

from archive_files.mp_common import ShutdownInterrupt, guarded_mp_entrypoint, raise_on_shutdown
from archive_files.types import EndOfQueue


def setup_mp_logging(log_queue: Queue, log_level: int = logging.DEBUG) -> None:
    """
    Configure logging for worker processes to use QueueHandler.

    This should be called at the start of each worker process to redirect
    all logging output to the centralized logging queue.

    Args:
        log_queue: Multiprocessing queue for sending log records
        log_level: Logging level to set
    """
    # Remove any existing handlers to avoid duplicate logs
    root_logger = logging.getLogger()
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # Set up queue handler
    queue_handler = logging.handlers.QueueHandler(log_queue)
    root_logger.addHandler(queue_handler)
    root_logger.setLevel(log_level)


def _create_log_formatter() -> logging.Formatter:
    """Create a standardized log formatter."""
    return logging.Formatter(
        "[%(asctime)s][PID %(process)d][%(processName)s][%(name)s][%(levelname)s] %(message)s"
    )


def _setup_console_handler(logger: logging.Logger, formatter: logging.Formatter) -> None:
    """Set up console logging handler."""
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)


def _setup_file_handler(
    logger: logging.Logger, formatter: logging.Formatter, log_file_path: str
) -> None:
    """Set up file logging handler."""
    try:
        file_handler = logging.FileHandler(log_file_path, mode="w", encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except Exception as e:
        logger.error(f"Failed to create file handler for {log_file_path}: {e}")


def _configure_listener_logger(
    log_level: int, terminal_logging: bool, log_file_path: Optional[str]
) -> logging.Logger:
    """Configure the logging listener's own logger."""
    logger = logging.getLogger()
    logger.setLevel(log_level)

    # Clear any existing handlers
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)

    formatter = _create_log_formatter()

    if terminal_logging:
        _setup_console_handler(logger, formatter)

    if log_file_path:
        _setup_file_handler(logger, formatter, log_file_path)

    return logger


def _process_log_record(log_queue: Queue, logger: logging.Logger) -> bool:
    """
    Process a single log record from the queue.

    Returns:
        True if should continue processing, False if should shutdown
    """
    try:
        record = log_queue.get(timeout=0.1)

        if record is EndOfQueue:
            logger.debug("Received shutdown signal")
            return False

        logger.handle(record)
        return True

    except Empty:
        # Timeout is expected, continue checking for shutdown
        return True
    except Exception as e:
        # Log errors in the listener itself to stderr
        print(f"Logging listener error: {e}", file=sys.stderr)
        return True


def _flush_all_handlers(logger: logging.Logger) -> None:
    """Flush all handlers to ensure logs are written."""
    for handler in logger.handlers:
        handler.flush()


@guarded_mp_entrypoint
def logging_listener_worker(
    log_queue: Queue,
    shutdown_event: Event,
    log_file_path: Optional[str] = None,
    log_level: int = logging.DEBUG,
    terminal_logging: bool = False,
) -> None:
    """
    Logging listener process that reads from queue and writes to handlers.

    This process runs continuously until it receives a None record or
    the shutdown event is set.

    Args:
        log_queue: Queue to read log records from
        shutdown_event: Event to signal shutdown
        log_file_path: Optional file path for file logging
        log_level: Logging level
        terminal_logging: Whether to enable console logging
    """
    logger = _configure_listener_logger(log_level, terminal_logging, log_file_path)
    logger.debug("Logging listener started")

    try:
        while not raise_on_shutdown(shutdown_event):
            if not _process_log_record(log_queue, logger):
                break
    except ShutdownInterrupt:
        logger.debug("Logging listener interrupted")
    finally:
        logger.debug("Logging listener shutting down")
        _flush_all_handlers(logger)


class LoggingManager:
    """
    Manager for multiprocessing-safe logging setup.

    This class handles the lifecycle of the logging listener process
    and provides methods to configure worker processes.
    """

    def __init__(self, log_file_path: Optional[str] = None, log_level: int = logging.DEBUG):
        self.log_file_path = log_file_path
        self.log_level = log_level
        self.log_queue: Optional[Queue] = None
        self.shutdown_event: Optional[Event] = None
        self.listener_process: Optional[mp.Process] = None

    def start(self) -> None:
        """Start the logging listener process."""
        if self.listener_process is not None:
            # Logging manager already started
            return

        self.log_queue = mp.Queue()
        self.shutdown_event = mp.Event()

        self.listener_process = mp.Process(
            target=logging_listener_worker,
            args=(self.log_queue, self.shutdown_event, self.log_file_path, self.log_level),
            name="LoggingListener",
        )
        self.listener_process.start()

    def stop(self, timeout: float = 5.0) -> None:
        """Stop the logging listener process."""
        if self.listener_process is None:
            return

        # Signal shutdown
        if self.shutdown_event:
            self.shutdown_event.set()

        # Send None record to ensure listener wakes up
        if self.log_queue:
            try:
                self.log_queue.put_nowait(EndOfQueue)
            except Exception:
                pass

        # Wait for graceful shutdown
        self.listener_process.join(timeout=timeout)

        if self.listener_process.is_alive():
            self.listener_process.terminate()
            self.listener_process.join(timeout=1.0)

        self.listener_process = None
        self.log_queue = None
        self.shutdown_event = None

    def configure_worker_logging(self) -> None:
        """Configure logging for the current worker process."""
        if self.log_queue is None:
            raise RuntimeError("Logging manager not started")
        setup_mp_logging(self.log_queue, self.log_level)

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
