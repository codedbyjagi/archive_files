"""Provide functionality to archive files."""

import logging
import sys

from archive_files.cli import parse_args

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("/var/log/archive_files.log", mode="a", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)

logger = logging.getLogger("archive_files")


def main():
    """Run the archive files command."""
    args = parse_args()

    logger.info(f"Starting archiving for group: {args.group} (dry-run: {args.dry_run})")
    print(f"Archive files for group: {args.group}")
    print(f"Dry run mode: {'enabled' if args.dry_run else 'disabled'}")

    # Placeholder for the actual implementation
    # This will be replaced with actual file archiving logic
    print("Hello from archive-files!")

    return 0


if __name__ == "__main__":
    sys.exit(main())
