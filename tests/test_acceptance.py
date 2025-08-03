from dataclasses import dataclass
import os
from pathlib import Path
import subprocess
from typing import Dict, List

import pytest

from archive_files.app import get_lockfile_path


@dataclass
class UserFiles:
    in_home: Path
    somewhere: Path


@dataclass
class Environment:
    users: List[str]
    group: str
    files_by_user: Dict[str, UserFiles]


# This is a safety measure to prevent accidental user creation on host system.
SAFETY_VAR_NAME = "ALLOW_USER_CREATION"
SKIP_FIXTURE = os.environ.get(SAFETY_VAR_NAME) != "1"


@pytest.fixture(scope="function")
def cli_test_env(request: pytest.FixtureRequest) -> Environment:
    if os.environ.get(SAFETY_VAR_NAME) != "1":
        pytest.skip(f"Skipping user/group setup: {SAFETY_VAR_NAME} not set")

    users = ["testuser1", "testuser2"]
    group = "testgroup"
    files_by_user: Dict[str, UserFiles] = {}

    # Delete lockfile if exists
    subprocess.run(["rm", "-f", get_lockfile_path()], check=True)

    # Create group
    subprocess.run(["sudo", "groupadd", "--force", group], check=True)

    for user in users:
        files_to_create = UserFiles(
            in_home=Path(f"/home/{user}/homefile.txt"), somewhere=Path(f"/tmp/{user}_tmpfile.txt")
        )
        subprocess.run(
            ["sudo", "useradd", "--create-home", "--shell", "/bin/bash", "-G", group, user],
            check=False,
        )

        subprocess.run(["sudo", "touch", str(files_to_create.in_home)], check=True)
        subprocess.run(["sudo", "touch", str(files_to_create.somewhere)], check=True)
        subprocess.run(
            ["sudo", "chown", f"{user}:{group}", str(files_to_create.in_home)], check=True
        )
        subprocess.run(
            ["sudo", "chown", f"{user}:{group}", str(files_to_create.somewhere)], check=True
        )

        files_by_user[user] = files_to_create

    result = Environment(users=users, group=group, files_by_user=files_by_user)

    def cleanup():
        for user_files in files_by_user.values():
            subprocess.run(["sudo", "rm", "-f", str(user_files.in_home)], check=False)
            subprocess.run(["sudo", "rm", "-f", str(user_files.somewhere)], check=False)
        for user in users:
            subprocess.run(["sudo", "userdel", "--remove", user], check=False)
        subprocess.run(["sudo", "groupdel", group], check=False)

    request.addfinalizer(cleanup)
    return result


@pytest.mark.parametrize(
    "folder_per_user",
    [pytest.param(True, id="folder_per_user"), pytest.param(False, id="no_folder_per_user")],
)
def test_cli_file_movement(cli_test_env: Environment, folder_per_user: bool):
    command = ["uv", "run", "python", "-m", "archive_files.app"]
    dest_dir = "local_data/dest"
    cli_args = [cli_test_env.group, "--dest", dest_dir]
    if folder_per_user:
        cli_args.append("--create-user-dir")
    result = subprocess.run(
        command + cli_args,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    assert result.returncode == 0, f"stderr: {result.stderr}"

    # Verify the created file structure
    for user, user_files in cli_test_env.files_by_user.items():
        if folder_per_user:
            dest_user_root = Path(dest_dir) / user
            # Check user directory exists
            assert dest_user_root.exists(), f"User directory {dest_user_root} not found"
        else:
            dest_user_root = Path(dest_dir)

        # Check home directory structure for the in_home file
        expected_home_path = dest_user_root / user_files.in_home
        assert expected_home_path.exists(), f"Home file not found at {expected_home_path}"

        # Check the somewhere file
        expected_somewhere_path = dest_user_root / user_files.somewhere
        assert (
            expected_somewhere_path.exists()
        ), f"Somewhere file not found at {expected_somewhere_path}"
