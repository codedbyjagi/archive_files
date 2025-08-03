import multiprocessing as mp

from archive_files.cli import DEMO_THROTTLE, argparse
from archive_files.progress import ProgressTracker


class MPTerminalUI:
    def __init__(self, lockfile: str):
        self.lockfile = lockfile
        self._print_lock = mp.Lock()

    def display(self, message: str, update_last_line: bool = False):
        """Display a notification message in the terminal."""
        with self._print_lock:
            if update_last_line:
                print("\033[1A\033[K", end="", flush=True)
            print(message)


class AppUi(MPTerminalUI):
    def __init__(
        self,
        logfile_path: str,
        lockfile: str,
        progress: ProgressTracker,
    ):
        super().__init__(lockfile)
        self.progress = progress
        self.logfile_path = logfile_path

    def display_starting_message(self, args: argparse.Namespace):
        self.display(
            f"Starting archiving for group: {args.group}\n"
            f"  Mode: {'DRY RUN' if args.dry_run else 'LIVE'}\n"
            f"  Demo-Throttle: {DEMO_THROTTLE} secs 🦥\n"
            if args.demo
            else "" f"  Search Paths: {args.search}\n" f"  Destination: {args.dest}\n"
        )

    def display_completion_message(self):
        complete_message = f"💫 Archiving completed. {self.progress.success.value} files archived"
        if self.progress.errors.value > 0:
            complete_message += (
                f"\nFailures: {self.progress.errors.value} (check log at {self.logfile_path})"
            )
        self.display(complete_message)

    def update_progress(self):
        self.display(self.progress.summary(), update_last_line=True)
