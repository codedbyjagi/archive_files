from enum import Enum, auto
import os
from pathlib import Path
from typing import Callable

import pytest

from archive_files.file_mover import FileMover
from archive_files.types import FileInfo


class SourceFileCreation(Enum):
    file = auto()
    directory = auto()
    symlink = auto()


@pytest.fixture
def file_info_factory(tmp_path):
    def _create(kind=SourceFileCreation.file) -> FileInfo:
        base = tmp_path / "src"
        base.mkdir(exist_ok=True)

        if kind == SourceFileCreation.file:
            path = base / "example.txt"
            path.write_text("test content")
        elif kind == SourceFileCreation.directory:
            path = base / "mydir"
            path.mkdir()
            (path / "nested.txt").write_text("nested content")
        elif kind == SourceFileCreation.symlink:
            target = base / "target.txt"
            target.write_text("symlink target")
            path = base / "link"
            path.symlink_to(target)
        else:
            raise ValueError(f"Unsupported kind: {kind}")

        stat_info = os.lstat(path)
        return (str(path), stat_info.st_uid, stat_info.st_gid)

    return _create


def build_test_case_process_file_types(
    id: str,
    kind: SourceFileCreation,
    copy: bool,
    preserve_meta: bool,
    preserve_permission: bool,
    follow_symlinks: bool,
    dry_run: bool,
    expected_check: Callable[[Path], bool],
):
    return pytest.param(
        kind,
        copy,
        preserve_meta,
        preserve_permission,
        follow_symlinks,
        dry_run,
        expected_check,
        id=id,
    )


@pytest.mark.parametrize(
    "kind, copy, preserve_meta, preserve_permission, follow_symlinks, dry_run, expected_check",
    [
        build_test_case_process_file_types(
            id="dry-run",
            kind=SourceFileCreation.file,
            copy=False,
            preserve_meta=False,
            preserve_permission=False,
            follow_symlinks=False,
            dry_run=True,
            expected_check=lambda p: not p.exists(),
        ),
        build_test_case_process_file_types(
            id="move-file",
            kind=SourceFileCreation.file,
            copy=False,
            preserve_meta=False,
            preserve_permission=False,
            follow_symlinks=False,
            dry_run=False,
            expected_check=lambda p: p.is_file(),
        ),
        build_test_case_process_file_types(
            id="copy-file",
            kind=SourceFileCreation.file,
            copy=True,
            preserve_meta=False,
            preserve_permission=False,
            follow_symlinks=False,
            dry_run=False,
            expected_check=lambda p: p.is_file(),
        ),
        build_test_case_process_file_types(
            id="copy-metadata",
            kind=SourceFileCreation.file,
            copy=True,
            preserve_meta=True,
            preserve_permission=False,
            follow_symlinks=False,
            dry_run=False,
            expected_check=lambda p: p.is_file(),
        ),
        build_test_case_process_file_types(
            id="copy-permissions",
            kind=SourceFileCreation.file,
            copy=True,
            preserve_meta=False,
            preserve_permission=True,
            follow_symlinks=False,
            dry_run=False,
            expected_check=lambda p: p.is_file(),
        ),
        build_test_case_process_file_types(
            id="copy-dir",
            kind=SourceFileCreation.directory,
            copy=True,
            preserve_meta=False,
            preserve_permission=False,
            follow_symlinks=False,
            dry_run=False,
            expected_check=lambda p: (p / "nested.txt").exists(),
        ),
        build_test_case_process_file_types(
            id="follow-symlink",
            kind=SourceFileCreation.symlink,
            copy=True,
            preserve_meta=False,
            preserve_permission=False,
            follow_symlinks=True,
            dry_run=False,
            expected_check=lambda p: p.is_symlink(),
        ),
        build_test_case_process_file_types(
            id="dont-follow-symlink",
            kind=SourceFileCreation.symlink,
            copy=True,
            preserve_meta=False,
            preserve_permission=False,
            follow_symlinks=False,
            dry_run=False,
            expected_check=lambda p: not p.exists(),
        ),
    ],
)
def test_process_file_types(
    file_info_factory,
    tmp_path,
    kind: SourceFileCreation,
    copy: bool,
    preserve_meta: bool,
    preserve_permission: bool,
    follow_symlinks: bool,
    dry_run: bool,
    expected_check: Callable[[Path], bool],
):
    file_info = file_info_factory(kind)
    dest_root = tmp_path / "dest"
    mover = FileMover(
        destination_root=str(dest_root),
        copy_instead_of_move=copy,
        preserve_metadata=preserve_meta,
        preserve_permissions=preserve_permission,
        follow_symlinks=follow_symlinks,
        dry_run=dry_run,
    )

    mover.process(file_info)

    src_path = Path(file_info[0])
    rel_path = os.path.relpath(src_path, "/")
    expected_path = dest_root / rel_path

    if dry_run:
        assert not expected_path.exists()
    else:
        assert expected_check(expected_path)

    # TODO extent test setup (create files from different user) and check it here
    # TODO check preserve meta data (e.g. time of creation)
