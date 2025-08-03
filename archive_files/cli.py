"""Command-line interface for archive_files."""

import argparse


def parse_args(args=None):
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

    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose output")

    return parser.parse_args(args)
