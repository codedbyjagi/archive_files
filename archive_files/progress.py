import logging
import multiprocessing

logger = logging.getLogger(__name__)


class ProgressTracker:
    def __init__(self) -> None:
        self.retrievals = multiprocessing.Value("i", 0)
        self.success = multiprocessing.Value("i", 0)
        self.errors = multiprocessing.Value("i", 0)
        self.duplicated = multiprocessing.Value("i", 0)
        self.retrievals_complete = multiprocessing.Value("b", False)

    @property
    def processed(self) -> int:
        return self.success.value + self.errors.value

    def increment_file_listed(self) -> None:
        with self.retrievals.get_lock():
            self.retrievals.value += 1

    def mark_success(self) -> None:
        with self.success.get_lock():
            self.success.value += 1

    def mark_error(self) -> None:
        with self.errors.get_lock():
            self.errors.value += 1

    def mark_duplicate(self) -> None:
        with self.duplicated.get_lock():
            self.duplicated.value += 1

    def mark_retrievals_complete(self) -> None:
        with self.retrievals_complete.get_lock():
            self.retrievals_complete.value = True
        logger.debug(f"Retrieval complete. Total: {self.retrievals.value}")

    def summary(self) -> str:
        return (
            f"retrievals={self.retrievals.value}"
            f"{' (not complete)' if not self.retrievals_complete.value else ''}, "
            f"success={self.success.value}, "
            f"duplicates={self.duplicated.value}, "
            f"errors={self.errors.value}"
        )
