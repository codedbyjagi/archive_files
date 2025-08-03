"""Unit tests for scanner_worker function."""

from multiprocessing.synchronize import Event as SyncEvent
import os
from typing import Any, Dict, List, Tuple
from unittest.mock import MagicMock, patch

import pytest

from archive_files.app import configure_logging
from archive_files.filters.group import FileFilterFactory
from archive_files.progress import ProgressTracker
from archive_files.scanner import ScannerWorkerArgs, scanner_worker
from archive_files.types import FileInfo


class MockFileFilterFactory(FileFilterFactory):
    """Mock file filter factory for testing."""

    def __init__(
        self,
        files_by_filter: List[FileInfo] | None = None,
        excludes_by_filter: List[str] | None = None,
    ):
        self.files_by_filter = files_by_filter or []
        self.excludes_by_filter = excludes_by_filter or []
        self.filter_return_value = True

    def create_filter(self):
        """Return a mock filter function."""
        return lambda file_info: self.filter_return_value

    def logical_pass(self) -> Tuple[List[FileInfo], List[str]]:
        """Return predefined files and excludes."""
        return self.files_by_filter, self.excludes_by_filter


@pytest.fixture
def mock_progress() -> MagicMock:
    """Create a mock progress tracker."""
    progress = MagicMock(spec=ProgressTracker)
    progress.increment_file_listed = MagicMock()
    progress.mark_retrievals_complete = MagicMock()
    return progress


@pytest.fixture
def mock_queue() -> MagicMock:
    """Create a mock queue."""
    mock_q = MagicMock()
    mock_q.put = MagicMock()
    return mock_q


@pytest.fixture
def mock_shutdown_event() -> MagicMock:
    """Create a mock shutdown event."""
    event = MagicMock(spec=SyncEvent)
    event.is_set.return_value = False
    return event


@pytest.mark.parametrize(
    "test_case",
    [
        pytest.param(
            {
                "name": "basic_file_discovery",
                "path": "/test/path",
                "exclude_paths": ["/proc", "/sys"],
                "files_by_filter": [],
                "excludes_by_filter": [],
                "walk_data": [
                    ("/test/path", [], ["file1.txt", "file2.txt"]),
                    ("/test/path/subdir", [], ["file3.txt"]),
                ],
                "stat_results": {
                    "/test/path/file1.txt": (100, 200, 300),  # (uid, gid, other_data)
                    "/test/path/file2.txt": (101, 201, 301),
                    "/test/path/subdir/file3.txt": (102, 202, 302),
                },
                "expected_queue_calls": 3,
                "expected_progress_calls": 3,
            },
            id="basic_file_discovery",
        ),
        pytest.param(
            {
                "name": "excluded_directory",
                "path": "/test/path",
                "exclude_paths": ["/test/path/excluded"],
                "files_by_filter": [],
                "excludes_by_filter": [],
                "walk_data": [
                    ("/test/path", [], ["file1.txt"]),
                    ("/test/path/excluded", [], ["file2.txt"]),  # Should be excluded
                ],
                "stat_results": {
                    "/test/path/file1.txt": (100, 200, 300),
                    "/test/path/excluded/file2.txt": (101, 201, 301),
                },
                "expected_queue_calls": 1,  # Only file1.txt should be processed
                "expected_progress_calls": 1,
            },
            id="excluded_directory",
        ),
        pytest.param(
            {
                "name": "filter_provided_files",
                "path": "/test/path",
                "exclude_paths": [],
                "files_by_filter": [("/filter/file1.txt", 300, 400)],
                "excludes_by_filter": ["/filter/excluded"],
                "walk_data": [
                    ("/test/path", [], ["file1.txt"]),
                ],
                "stat_results": {
                    "/test/path/file1.txt": (100, 200, 300),
                },
                "expected_queue_calls": 2,  # One from filter + one from walk
                "expected_progress_calls": 1,  # Only walk files count toward progress
            },
            id="filter_provided_files",
        ),
        pytest.param(
            {
                "name": "file_stat_error",
                "path": "/test/path",
                "exclude_paths": [],
                "files_by_filter": [],
                "excludes_by_filter": [],
                "walk_data": [
                    ("/test/path", [], ["file1.txt", "file2.txt"]),
                ],
                "stat_results": {
                    "/test/path/file1.txt": (100, 200, 300),
                    "/test/path/file2.txt": "OSError",  # Will raise OSError
                },
                "expected_queue_calls": 1,  # Only file1.txt succeeds
                "expected_progress_calls": 1,
            },
            id="file_stat_error",
        ),
        pytest.param(
            {
                "name": "empty_directory",
                "path": "/test/path",
                "exclude_paths": [],
                "files_by_filter": [],
                "excludes_by_filter": [],
                "walk_data": [
                    ("/test/path", [], []),  # No files
                ],
                "stat_results": {},
                "expected_queue_calls": 0,
                "expected_progress_calls": 0,
            },
            id="empty_directory",
        ),
        pytest.param(
            {
                "name": "multiple_exclude_paths",
                "path": "/test/path",
                "exclude_paths": ["/test/path/exclude1", "/test/path/exclude2"],
                "files_by_filter": [],
                "excludes_by_filter": [],
                "walk_data": [
                    ("/test/path", [], ["file1.txt"]),
                    ("/test/path/exclude1", [], ["file2.txt"]),
                    ("/test/path/exclude2", [], ["file3.txt"]),
                    ("/test/path/include", [], ["file4.txt"]),
                ],
                "stat_results": {
                    "/test/path/file1.txt": (100, 200, 300),
                    "/test/path/exclude1/file2.txt": (101, 201, 301),
                    "/test/path/exclude2/file3.txt": (102, 202, 302),
                    "/test/path/include/file4.txt": (103, 203, 303),
                },
                "expected_queue_calls": 2,  # file1.txt and file4.txt
                "expected_progress_calls": 2,
            },
            id="multiple_exclude_paths",
        ),
    ],
)
def test_scanner_worker_file_discovery(
    test_case: Dict[str, Any],
    mock_progress: MagicMock,
    mock_queue: MagicMock,
    mock_shutdown_event: MagicMock,
) -> None:
    """Test scanner_worker file discovery with various scenarios."""

    # avoid launching loggging subprocess in tests. Enable if test fails to see logs
    DEBUGING = False
    log_manager_hook = configure_logging
    if not DEBUGING:
        log_manager_hook = MagicMock()

    with log_manager_hook(log_file_path="local_data/logs/app.log", verbose=True) as logging_manager:
        filter_factory = MockFileFilterFactory(
            files_by_filter=test_case["files_by_filter"],
            excludes_by_filter=test_case["excludes_by_filter"],
        )

        args = ScannerWorkerArgs(
            shutdown_event=mock_shutdown_event,
            path=test_case["path"],
            exclude_paths=test_case["exclude_paths"],
            queue=mock_queue,
            filter_factory=filter_factory,
            progress=mock_progress,
            follow_symlinks=False,
            log_queue=logging_manager.log_queue,
        )

        original_os_stat = os.stat

        def mock_stat(path: str, follow_symlinks: bool = True):
            """Mock os.stat function."""
            stat_result = test_case["stat_results"].get(path)
            # do not mock stat if file is not defined in test case to avoid side effects
            if stat_result is None:
                return original_os_stat(path, follow_symlinks=follow_symlinks)
            if stat_result == "OSError":
                raise OSError(f"Mocked error for {path}")

            # Create a mock stat result
            mock_stat_result = MagicMock()
            mock_stat_result.st_uid = stat_result[0]
            mock_stat_result.st_gid = stat_result[1]
            return mock_stat_result

        with (
            patch("os.walk") as mock_walk,
            patch("os.stat", side_effect=mock_stat),
            # patch("os.path.abspath", side_effect=lambda x: x),
        ):
            mock_walk.return_value = test_case["walk_data"]

            scanner_worker(args)

            # Verify queue calls
            assert mock_queue.put.call_count == test_case["expected_queue_calls"]

            # Verify progress calls
            assert (
                mock_progress.increment_file_listed.call_count
                == test_case["expected_progress_calls"]
            )
            mock_progress.mark_retrievals_complete.assert_called_once()
