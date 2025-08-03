import json
import multiprocessing as mp
import os
import tempfile
import time
from typing import Any, Generator

import pytest

from archive_files.lock_manager import LockError, LockManager


@pytest.fixture
def temp_lockfile() -> Generator[str, None, None]:
    """Create a temporary lockfile path that gets cleaned up automatically."""
    with tempfile.NamedTemporaryFile(delete=False) as tmp:
        lockfile_path = tmp.name

    # Remove the file so tests can create it
    os.unlink(lockfile_path)

    yield lockfile_path

    # Cleanup
    if os.path.exists(lockfile_path):
        os.unlink(lockfile_path)


def test_context_manager_usage(temp_lockfile: str) -> None:
    """Test lock manager works correctly as a context manager."""
    group_name = "testgroup"
    lock_manager = LockManager(temp_lockfile, group_name)

    assert not os.path.exists(temp_lockfile)

    with lock_manager:
        # Inside context, lock should exist
        assert os.path.exists(temp_lockfile)
        with open(temp_lockfile, "r") as f:
            lock_data = json.load(f)
            assert lock_data["pid"] == os.getpid()
            assert lock_data["group"] == group_name

    # After context, lock should be gone
    assert not os.path.exists(temp_lockfile)


def _worker_acquire_lock(
    lockfile_path: str, group: str, result_queue: Any, ready_event: Any
) -> None:
    """Worker function that tries to acquire a lock."""
    try:
        lock_manager = LockManager(lockfile_path, group)
        # Signal that this process is ready
        ready_event.set()
        with lock_manager:
            # Hold the lock for a short time
            time.sleep(0.1)
            result_queue.put(("success", os.getpid()))
    except LockError as e:
        result_queue.put(("lock_error", e.pid, str(e)))
    except Exception as e:
        result_queue.put(("error", str(e)))


def test_lockmanager_in_two_processes(temp_lockfile: str) -> None:
    """Test that a second process trying to acquire the same lock raises LockError."""
    group_name = "testgroup"

    # Create a queue to collect results from processes
    result_queue: Any = mp.Queue()
    ready_event1 = mp.Event()
    ready_event2 = mp.Event()

    # Start first process
    process1 = mp.Process(
        target=_worker_acquire_lock, args=(temp_lockfile, group_name, result_queue, ready_event1)
    )
    process1.start()

    # Wait for first process to be ready
    ready_event1.wait(timeout=1.0)

    # Start second process (should fail to acquire lock)
    process2 = mp.Process(
        target=_worker_acquire_lock,
        args=(temp_lockfile, "anothergroup", result_queue, ready_event2),
    )
    process2.start()

    # Wait for both processes to complete
    process1.join(timeout=2.0)
    process2.join(timeout=2.0)

    # Collect results
    results = []
    while not result_queue.empty():
        results.append(result_queue.get())

    # Clean up processes
    if process1.is_alive():
        process1.terminate()
    if process2.is_alive():
        process2.terminate()

    # Verify results
    assert len(results) == 2, f"Expected 2 results, got {len(results)}: {results}"

    # One should succeed, one should fail with LockError
    success_results = [r for r in results if r[0] == "success"]
    lock_error_results = [r for r in results if r[0] == "lock_error"]

    assert (
        len(success_results) == 1
    ), f"Expected 1 success, got {len(success_results)}: {success_results}"
    assert (
        len(lock_error_results) == 1
    ), f"Expected 1 lock_error, got {len(lock_error_results)}: {lock_error_results}"

    # Verify lock error details
    lock_error = lock_error_results[0]
    assert (
        "already exists" in lock_error[2]
    ), f"Lock error message should contain 'already exists': {lock_error[2]}"
