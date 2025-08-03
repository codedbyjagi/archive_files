from dataclasses import dataclass
import errno
import json
import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)


class LockError(RuntimeError):
    """Custom exception for lock management errors."""

    pid: int
    log_file: str

    def __init__(self, message: str, pid: int, log_file: str):
        super().__init__(message)
        self.pid = pid
        self.log_file = log_file


@dataclass
class LockInfo:
    pid: int
    group: str


class LockManager:
    """
    This class provides methods to acquire and release locks on a specified file,
    ensuring that only one process can perform operations at a time.
    """

    def __init__(self, lockfile_path: str, group: str) -> None:
        self.lockfile_path = lockfile_path
        self.fd: Optional[int] = None

        # TODO For reusability: Dispatch group as data and encapsulate domain logic in
        #     derived class.
        # NOTE For extension: Check group for disjoint sets of users and allow in case
        #     they are.
        self.group = group

    def acquire(self) -> None:
        try:
            pid = os.getpid()
            logger.debug(f"Acquiring lock on '{self.lockfile_path}' (PID: {pid}) ... ")
            self.fd = os.open(self.lockfile_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            logger.debug("...success")
            lock_info = LockInfo(pid=pid, group=self.group)
            content = json.dumps(lock_info.__dict__)
            os.write(self.fd, content.encode("utf-8"))
        except OSError as exc:
            if exc.errno == errno.EEXIST:
                existing_lock = self._read_existing()
                raise LockError(
                    message=(
                        f"Lock file '{self.lockfile_path}' already exists "
                        f"(PID: {existing_lock.pid}, Group: {existing_lock.group})."
                    ),
                    pid=existing_lock.pid,
                    log_file=self.lockfile_path,
                ) from exc
            else:
                raise

    def release(self) -> None:
        logger.debug(f"Releasing lock on '{self.lockfile_path}' ... ")
        if self.fd is not None:
            logger.debug("... lock file closed")
            os.close(self.fd)
            self.fd = None
        if os.path.exists(self.lockfile_path):
            os.unlink(self.lockfile_path)
            logger.debug("... lock file deleted")
        logger.debug("... success")

    def _read_existing(self) -> LockInfo:
        try:
            with open(self.lockfile_path, "r") as f:
                content = json.load(f)
                return LockInfo(pid=content.get("pid", -1), group=content.get("group", ""))
        except Exception:
            logger.warning(f"Failed to read lock file '{self.lockfile_path}'.")
            return LockInfo(pid=-1, group="")

    def __enter__(self) -> None:
        self.acquire()

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.release()
