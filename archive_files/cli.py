"""Command-line interface for archive_files."""

import argparse

DEMO_THROTTLE = 0.001  # seconds, used in demo mode
DEFAULT_EXCLUDE_PATHS = ["/proc", "/sys", "/dev"]


def parse_args(args=None) -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Archive files belonging to users in a specified Linux group."
    )

    parser.add_argument("group", help="Linux group whose users' files will be archived")

    parser.add_argument(
        "--dry-run",
        "-d",
        action="store_true",
        help="Show what would be done without making changes",
    )
    parser.add_argument(
        "--dest",
        "-D",
        default="/tmp/archive_files",
        help="Destination directory for archived files (default: /tmp/archive_files)",
    )
    parser.add_argument(
        "--search",
        "-s",
        nargs="+",
        default=["/"],
        help="Paths to search for user files (default: /)",
    )
    parser.add_argument(
        "--exclude",
        "-e",
        nargs="+",
        default=DEFAULT_EXCLUDE_PATHS,
        help=f"Paths to exclude from the search (default: {', '.join(DEFAULT_EXCLUDE_PATHS)})",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help=f"Run in demo mode with a copy throttle of {DEMO_THROTTLE} seconds per file",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose output for debugging",
    )
    parser.add_argument(
        "--create-user-dir",
        "-c",
        action="store_true",
        help="Create a directory for each user in the destination",
    )
    parser.add_argument(
        "--write-workers",
        "-w",
        type=int,
        default=1,
        help=(
            "Number of parallel write workers for improved performance with "
            "RAID-0 or parallel drives (default: 1)"
        ),
    )

    return parser.parse_args(args)
