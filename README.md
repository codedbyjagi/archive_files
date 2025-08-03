<div align="center">

# 📦 Archive Files

**A secure, concurrent-safe CLI utility for archiving Linux group member files**

<!-- TODO activate me with Task: github workflow 
[![Build Status](https://github.com/username/archive-files/workflows/build/badge.svg)](https://github.com/username/archive-files/actions) -->
[![Python Version](https://img.shields.io/badge/python-3.10+-blue.svg)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

[Features](#-features) •
[Installation](#-installation) •
[Usage](#-usage) •
[Development](#-development) •
[Contributing](#-contributing)

</div>

---

## 🎯 Overview

Archive Files is a modular, secure, and testable Python-based CLI utility that moves files belonging to users in a specified Linux group to a central archive directory. Built with enterprise-grade features like concurrent execution safety, comprehensive logging, and permission-aware operations.

### Why Archive Files?

- 🔒 **Secure**: Respects file permissions and user boundaries
- 🚀 **Fast**: Concurrent file processing with multiprocessing
- 🛡️ **Safe**: Lock-based concurrency control prevents race conditions  
- 📊 **Observable**: Comprehensive logging and progress tracking
- 🧪 **Tested**: Extensive test coverage with Docker-based testing
- 📦 **Deployable**: Ready-to-use Debian packages

## ✨ Features

### Core Functionality
- ✅ Archive files from all users in a specified Linux group
- ✅ Preserve file ownership and permissions
- ✅ Concurrent-safe execution with file locking
- ✅ Dry-run mode for safe testing
- ✅ Progress tracking and detailed logging

### Advanced Features
- 🔄 **Deduplication**: Automatic file deduplication during archiving
- 🎯 **Smart Filtering**: Extensible file filtering system
- 📁 **Flexible Structure**: Optional user-specific directories in archive
- ⚡ **Performance**: Configurable throttling and demo modes
- 🐳 **Containerized**: Docker-based development and testing

## 🚀 Installation

<!-- TODO activate me with Task: github workflow 

### From Debian Package (Recommended)

```bash
# Download the latest release
wget https://github.com/username/archive-files/releases/latest/download/archive-files_0.1.0_all.deb

# Install the package
sudo dpkg -i archive-files_0.1.0_all.deb
``` -->

### From Source

```bash
# Clone the repository
git clone https://github.com/codedbyjagi/archive_files.git
cd archive-files

# Install with uv (recommended)
uv pip install -e "."

# Or with pip
pip install -e "."
```

### Using Docker

```bash
# Build and run in Docker
docker compose -f docker-compose.dev.yml up --build debain_build

# Install the package
sudo dpkg -i dist/archive-files_0.1.0_all.deb
```

## 📖 Usage

### Basic Usage

```bash
# Archive files from the 'developers' group
archive-files developers

# Dry run to see what would be archived
archive-files developers --dry-run

# Archive with custom destination
archive-files developers --dest /backup/archive

# Create separate directories for each user
archive-files developers --create-user-dir
```

### Advanced Options

```bash
# Archive with custom search paths
archive-files developers --search /home /opt/projects

# Archive with multiple mount points for parallel scanning
archive-files developers --search /home /mnt/data /opt/projects

# Exclude specific paths
archive-files developers --exclude /tmp /var/cache

# Enable verbose logging
archive-files developers --verbose

# Demo mode with throttling (for testing)
archive-files developers --demo --dry-run

# Use multiple write workers for RAID-0 or parallel drives
archive-files developers --write-workers 4 --dest /fast-storage/archive
```

### Search Path Optimization

Archive Files automatically optimizes scanning performance when multiple
search paths are provided. For best performance, specify separate mount
points as individual search paths:

```bash
# ✅ Optimal: Separate mount points enable parallel scanning
archive-files developers --search /home /mnt/storage /opt/projects

# ⚠️ Suboptimal: Single path means sequential scanning
archive-files developers --search /
```

**Why this matters:**

- Each search path runs in a separate scanner process
- Different mount points/devices can be scanned in parallel
- Reduces I/O bottlenecks on systems with multiple drives
- NFS mounts benefit significantly

**Examples:**

```bash
# Multiple drives/mount points
archive-files developers --search /home /mnt/data /opt/projects

# Network storage + local storage
archive-files developers --search /home /nfs/shared /mnt/backup
```

### Command Line Options

| Option | Short | Description |
|--------|-------|-------------|
| `--dry-run` | `-d` | Show what would be done without making changes |
| `--dest` | `-D` | Destination directory (default: `/tmp/archive_files`) |
| `--search` | `-s` | Paths to search for user files (default: `/`) |
| `--exclude` | `-e` | Paths to exclude from search |
| `--create-user-dir` | `-c` | Create a directory for each user in destination |
| `--write-workers` | `-w` | Number of parallel write workers for RAID-0/parallel drives (default: 1) |
| `--verbose` | `-v` | Enable verbose output for debugging |
| `--demo` | | Run in demo mode with throttling |

### Examples

```bash
# Basic archiving
sudo archive-files webdev

# Safe testing with dry-run
archive-files testgroup --dry-run --verbose

# Archive to specific location with user directories
archive-files developers --dest /backup/2024-01 --create-user-dir

# Archive only home directories, exclude system paths
archive-files users --search /home --exclude /home/service /home/admin

# Use multiple write workers for parallel drives (e.g., RAID-0)
archive-files developers --write-workers 4 --dest /raid-storage/archive
```

## 🏗️ Architecture

```
archive-files/
├── 📁 archive_files/           # Core package
│   ├── 🚀 app.py              # Main application entry point
│   ├── 🎮 cli.py              # Command-line interface
│   ├── ⚙️ engine.py           # Pipeline orchestration
│   ├── 🔍 scanner.py          # File discovery worker
│   ├── 📋 deduplicator.py     # Duplicate file detection
│   ├── 📦 file_mover.py       # File operations
│   ├── 🔒 lock_manager.py     # Concurrency control
│   └── 📊 progress.py         # Progress tracking
├── 🧪 tests/                  # Test suite
├── 🐳 Dockerfile.dev          # Development environment
├── 🐳 Dockerfile.debian_build # Debian build environment
└── 📦 debian/                 # Packaging configuration
```

## 🛠️ Development

### Prerequisites

- **Docker** (recommended for testing)
- **Python 3.10+**
- **UV** (for dependency management)

### Quick Start

```bash
# 1. Clone and setup
git clone https://github.com/codedbyjagi/archive_files.git
cd archive-files

# 2. Create environment file
printf "UID=%s\nGID=%s\n" "$(id -u)" "$(id -g)" > .env

# 3. Quick setup (recommended)
./bootstrap_dev.sh

# 4. Or manual setup
uv venv --python 3.10
uv pip install -e ".[dev]"
uv run pre-commit install
```

### Testing

```bash
# Run all tests in Docker (recommended)
docker compose -f docker-compose.dev.yml up --build dev

# Run specific tests
pytest tests/test_scanner.py -v

# Run with coverage
pytest --cov=archive_files tests/
```

### Building Packages

```bash
# Build Debian package
docker compose -f docker-compose.dev.yml up --build debian_build

# Package will be available in ./dist/
ls -la dist/*.deb
```

### Code Quality

```bash
# Run linting
uv run ruff check .

# Format code
uv run ruff format .

# Type checking
uv run mypy archive_files/

# Pre-commit hooks (runs automatically)
uv run pre-commit run --all-files
```

## 🔧 Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `AF_LOG_FILE` | `local_data/logs/app.log` | Log file path |
| `AF_LOCK_FILE` | `/tmp/archive_files.8afe68f1-f749-4e1f-8599-d53e2e569936.lock` | Lock file to prevent concurrent execution of the app |
| `ALLOW_USER_CREATION` | `0` | ⚠️ Set to `1` with care! When set acceptance test will create users and group in the system. (See test_acceptance.py) |

### Logging

Archive Files provides comprehensive logging:

- 🖥️ **Terminal UI**: Progress getting written to stdout
- 📝 **File Logging**: Detailed logs written to file
- 🔍 **Debug Mode**: Verbose logging with `--verbose`

## 🤝 Contributing

We welcome contributions!

### Development Process

1. **Fork** the repository
2. **Create** a feature branch (`git checkout -b feature/amazing-feature`)
3. **Commit** your changes (`git commit -m 'Add amazing feature'`)
4. **Push** to the branch (`git push origin feature/amazing-feature`)
5. **Open** a Pull Request

## 📋 Project Status

### Completed ✅
- [x] Core archiving functionality
- [x] Multiprocessing architecture
- [x] Comprehensive logging system
- [x] File locking and concurrency control
- [x] Scanner worker with filtering
- [x] Unit tests for core components
- [x] Docker-based development environment
- [x] Debian packaging support


### TODO 📋
- [ ] GitHub pipeline(automatic lint, test, deploy)
- [ ] Unit tests for file mover
- [ ] Unit tests for deduplicator
- [ ] Unit tests for LogManager
- [ ] Performance optimization
- [ ] Configuration file support
- [ ] Metrics and reporting
- [ ] Retry mechanisms

## 📄 License

This project is licensed under the MIT License.

## 🙏 Acknowledgments

- Built with [Python](https://python.org) and [UV](https://github.com/astral-sh/uv)
- Testing infrastructure powered by [Docker](https://docker.com)
- Code quality ensured by [Ruff](https://github.com/astral-sh/ruff) and [MyPy](https://mypy.readthedocs.io)

---

<div align="center">

**[⬆ Back to Top](#-archive-files)**

Made with ❤️ for python and uv

</div>
