from abc import ABC, abstractmethod
import grp
import pwd
from typing import Callable, Iterable, Tuple

from archive_files.types import FileInfo

ScannerFilterFunction = Callable[[FileInfo], bool]
ExcludePaths = Iterable[str]


class FileFilterFactory(ABC):
    """
    Abstract base class for filter factories that create filter functions
    for file filtering operations.
    """

    @abstractmethod
    def create_filter(self) -> ScannerFilterFunction:
        """
        Creates a filter function that determines whether a file should be included.

        Returns:
            A callable that takes (path, uid, gid) and returns True if the file
            should be included, False otherwise.
        """
        pass

    def logical_pass(self) -> Tuple[Iterable[FileInfo], ExcludePaths]:
        """
        Overload when FilterFactory can pass files or folders by logic.
        (So scanner does not need to find files. Please return in second argument
        folders/files to exclude, so scanner can skip them.)
        """
        return [], []


class UserGroupFilterFactory(FileFilterFactory):
    """
    Factory class to create filter functions for checking if a file's UID
    belongs to a specific group. This class is designed to be passed to
    multiprocessing functions safely.
    """

    def __init__(self, group_name: str):
        self.group_name = group_name

    def create_filter(self) -> ScannerFilterFunction:
        """
        Creates a new filter function that checks if a file's UID belongs
        to the specified group. This method is called within each worker process.
        """
        try:
            group = grp.getgrnam(self.group_name)
        except KeyError as exc:
            raise ValueError(f"Group not found: {self.group_name}") from exc

        # Include both primary and supplementary members
        group_gid = group.gr_gid
        group_members = set(group.gr_mem)

        valid_uids = set()

        for user in pwd.getpwall():
            if user.pw_name in group_members or user.pw_gid == group_gid:
                valid_uids.add(user.pw_uid)

        # Create the filter function
        def filter_fn(file_info: FileInfo) -> bool:
            _, uid, _ = file_info
            return uid in valid_uids

        return filter_fn

    def logical_pass(self) -> Tuple[Iterable[FileInfo], ExcludePaths]:
        """
        We know that for given user all files in his home directory are not
        required to be scanned.
        """
        try:
            group = grp.getgrnam(self.group_name)
        except KeyError as exc:
            raise ValueError(f"Group not found: {self.group_name}") from exc

        # Include both primary and supplementary members
        group_gid = group.gr_gid
        group_members = set(group.gr_mem)

        file_infos = []
        exclude_paths = []

        for user in pwd.getpwall():
            if user.pw_name in group_members or user.pw_gid == group_gid:
                home_path = user.pw_dir
                file_info = (home_path, user.pw_uid, user.pw_gid)
                file_infos.append(file_info)
                exclude_paths.append(home_path)

        return file_infos, exclude_paths
