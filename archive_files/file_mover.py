from functools import lru_cache
import logging
import os
import pwd
import shutil
import stat
import time

from .types import FileInfo

logger = logging.getLogger(__name__)


COPY_THROTTLE_DEACTIVATED = -1.0


@lru_cache(maxsize=128)
def _get_username(uid: int) -> str:
    try:
        return pwd.getpwuid(uid).pw_name
    except Exception:
        return str(uid)


class FileMover:
    def __init__(
        self,
        destination_root: str,
        dry_run: bool = True,
        create_user_dir: bool = False,
        follow_symlinks: bool = False,
        preserve_permissions: bool = False,
        preserve_metadata: bool = False,
        copy_instead_of_move: bool = True,
        simulation_throttle: float = COPY_THROTTLE_DEACTIVATED,
    ):
        self.destination_root = os.path.abspath(destination_root)
        self.dry_run = dry_run
        self.preserve_permissions = preserve_permissions
        self.preserve_metadata = preserve_metadata
        self.create_user_dir = create_user_dir
        self.copy_instead_of_move = copy_instead_of_move
        self.follow_symlinks = follow_symlinks
        self.simulation_throttle = simulation_throttle
        if self.simulation_throttle > 0:
            logger.debug(f"Simulation throttle set to {self.simulation_throttle} seconds")

    def ctor_args(self):
        return {
            "destination_root": self.destination_root,
            "dry_run": self.dry_run,
            "create_user_dir": self.create_user_dir,
            "follow_symlinks": self.follow_symlinks,
            "preserve_permissions": self.preserve_permissions,
            "preserve_metadata": self.preserve_metadata,
            "copy_instead_of_move": self.copy_instead_of_move,
            "simulation_throttle": self.simulation_throttle,
        }

    def process(self, file_info: FileInfo) -> None:
        src_path, uid, _ = file_info
        user = _get_username(uid)
        dst_path = self._resolve_destination_path(src_path, user)

        if not dst_path.startswith(self.destination_root):
            raise ValueError(f"Unsafe destination path: {dst_path}")

        # simulate copy
        if self.simulation_throttle > 0:
            time.sleep(self.simulation_throttle)

        if self.dry_run:
            self._perform_dry_run(dst_path, src_path)
        else:
            self._move_or_copy_path(src_path, dst_path)

    def _resolve_destination_path(self, src_path: str, user: str) -> str:
        try:
            rel_path = os.path.relpath(src_path, "/")
        except ValueError:
            rel_path = os.path.basename(src_path)

        if self.create_user_dir and user:
            dst_path = os.path.join(self.destination_root, user, rel_path)
        else:
            dst_path = os.path.join(self.destination_root, rel_path)

        return os.path.abspath(dst_path)

    def _perform_dry_run(self, dst_path: str, src_path: str) -> None:
        # NOTE we could sum up file size and return amount.
        # NOTE We could check if disk space is free in destination
        operation = "copy" if self.copy_instead_of_move else "move"
        logger.info(f"[DRY-RUN] Would {operation}: {src_path} → {dst_path}")

    def _move_or_copy_path(self, src_path: str, dst_path: str) -> None:
        try:
            if os.path.islink(src_path):
                if self.follow_symlinks:
                    self._move_or_copy_symlink(src_path, dst_path)
            elif os.path.isdir(src_path):
                self._move_or_copy_directory(src_path, dst_path)
            else:
                os.makedirs(os.path.dirname(dst_path), exist_ok=True)
                if self.copy_instead_of_move:
                    self._copy_file(src_path, dst_path)
                else:
                    self._move_file(src_path, dst_path)

        except Exception as e:
            operation = "copy" if self.copy_instead_of_move else "move"
            logger.error(f"Failed to {operation} {src_path} to {dst_path}: {e}")

    def _copy_file(self, src_path: str, dst_path: str) -> None:
        if self.preserve_metadata:
            shutil.copy2(src_path, dst_path, follow_symlinks=self.follow_symlinks)
        elif self.preserve_permissions:
            shutil.copy(src_path, dst_path, follow_symlinks=self.follow_symlinks)
            src_mode = os.lstat(src_path).st_mode
            os.chmod(dst_path, stat.S_IMODE(src_mode))
        else:
            shutil.copyfile(src_path, dst_path, follow_symlinks=self.follow_symlinks)
        logger.info(f"Copied: {src_path} → {dst_path}")

    def _move_file(self, src_path: str, dst_path: str) -> None:
        shutil.move(src_path, dst_path)
        logger.info(f"Moved: {src_path} → {dst_path}")

        if self.preserve_metadata or self.preserve_permissions:
            st = os.lstat(dst_path)
            if self.preserve_permissions:
                os.chmod(dst_path, stat.S_IMODE(st.st_mode))
            if self.preserve_metadata:
                shutil.copystat(src_path, dst_path, follow_symlinks=self.follow_symlinks)

    def _move_or_copy_directory(self, src_path: str, dst_path: str) -> None:
        if self.copy_instead_of_move:
            if os.path.exists(dst_path):
                shutil.rmtree(dst_path)
            shutil.copytree(
                src_path,
                dst_path,
                copy_function=shutil.copy2 if self.preserve_metadata else shutil.copy,
                symlinks=not self.follow_symlinks,
            )
            logger.info(f"Copied directory: {src_path} → {dst_path}")
        else:
            shutil.move(src_path, dst_path)
            logger.info(f"Moved directory: {src_path} → {dst_path}")

    def _move_or_copy_symlink(self, src_path: str, dst_path: str) -> None:
        if self.copy_instead_of_move:
            link_target = os.readlink(src_path)
            os.makedirs(os.path.dirname(dst_path), exist_ok=True)
            os.symlink(link_target, dst_path)
            logger.info(f"Copied symlink: {src_path} → {dst_path} (-> {link_target})")
        else:
            shutil.move(src_path, dst_path)
            logger.info(f"Moved symlink: {src_path} → {dst_path}")
