import functools
import logging
from multiprocessing import Queue
from multiprocessing.synchronize import Event
from queue import Full
import signal
from typing import TYPE_CHECKING, Any, Callable, TypeVar, cast

if TYPE_CHECKING:
    from archive_files.mp_logging import LoggingManager

logger = logging.getLogger(__name__)


class ShutdownInterrupt(KeyboardInterrupt):
    pass


def raise_on_shutdown(shutdown_event: Event) -> bool:
    """
    Raises a `ShutdownInterrupt` when `shutdown_event` is set.

    Return False
    (to be used in a while loop `while not raise_on_shutdown(shutdown_event)`)
    """
    if shutdown_event.is_set():
        raise ShutdownInterrupt()

    return False


def block_signals():
    """
    Ignore SIGINT (Ctrl+C) in this process.

    Useful for child processes when running under `uv`, which may propagate
    SIGINT to all subprocesses. Call this early in workers to let only the
    main process handle shutdown.
    """
    signal.signal(signal.SIGINT, signal.SIG_IGN)


F = TypeVar("F", bound=Callable[..., Any])


def guarded_mp_entrypoint(func: F) -> F:
    """
    Decorator for multiprocessing entrypoint functions to ensure safe and
    predictable behavior in subprocesses.

    Features:
      - Ignores SIGINT (see `block_signals()`)
      - Catches `ShutdownInterrupt` for coordinated shutdown. Therefore
        call `raise_on_shutdown(shutdown_event)` in the wrapped function
        on dedicated locations. (e.g. in a while loop)
      - Logs unexpected exceptions with traceback for easier debugging.

    Intended for use in worker processes when the main process manages shutdown logic
    and signal handling (e.g., under `uv`, where SIGINT may reach all processes).

    Example:
        @guarded_mp_entrypoint
        def worker(...):
            ...
    """

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            block_signals()
            result = func(*args, **kwargs)
            logger.debug("Work done")
            return result
        except ShutdownInterrupt:
            logger.debug("Shutting down by shutdown_event")
        except Exception as e:
            logger.error(f"{type(e).__name__}: {e}")
            logger.debug("Shutting down due to error. Trace:\n", exc_info=True)

    return cast(F, wrapper)


def configure_worker_logging(logging_manager: "LoggingManager") -> None:
    """
    Configure logging for worker processes.

    This should be called at the start of each worker process to set up
    the QueueHandler for centralized logging.
    """
    if logging_manager:
        logging_manager.configure_worker_logging()


def publish_to_queue(
    queue: Queue,
    item: Any,
    shutdown_event: Event,
    timeout: int = 1,
    logger: logging.Logger | None = None,
) -> bool:
    """
    Publish an item to a queue with retry logic until shutdown or success.

    Args:
        queue: The queue to publish to
        item: The item to publish
        shutdown_event: Event to check for shutdown
        timeout: Timeout for each put attempt in seconds
        logger: Optional logger for debug messages

    Returns:
        True if published successfully, False if shutdown was requested
    """
    if logger is None:
        logger = logging.getLogger(__name__)

    published = False
    while not raise_on_shutdown(shutdown_event) and not published:
        try:
            queue.put(item, timeout=timeout)
            published = True
        except Full:
            logger.debug("Waiting for queue to free space")

    return published
