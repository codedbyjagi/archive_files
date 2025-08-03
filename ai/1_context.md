
# 📦 Project Concept: Archive Files by Group

## 🧾 Description

A modular, secure, and testable Python-based CLI utility that moves files belonging to users in a specified Linux group to a central archive directory. The tool is designed for robust and concurrent-safe operation, supporting non-root and sudo execution modes. It also includes containerized testing, Debian packaging support, and extensibility for future enhancements.

---

## 🎯 Goals

- Archive all top-level files from each member of a specified Linux group
- Move these files to a structured archive folder under `/var/archive_files/<username>/`
- Handle concurrent invocations safely
- Preserve file ownership where applicable
- Package the utility as a Debian-compatible package
- Run tests and builds entirely in isolated containers
- Provide clear logging and dry-run previewing
- Prepare for future extensibility via clean module boundaries

---

## ✅ Must-Have Features (MVP Scope)

| Feature | Description |
|--------|-------------|
| **Original Task Coverage** | Move files of all users in a given group to a target directory, log results, and ensure robustness |
| **Docker-based test environment** | Prevents host pollution, enables reproducible and secure tests |
| **Non-root & sudo support** | Adjusts behavior based on whether run as root, via `sudo`, or as a normal user; safe handling of permissions |
| **Preserve file ownership** | Ownership must be preserved (where possible), even across user boundaries |
| **Dry-run mode** | CLI flag that shows actions without actually modifying files |
| **Debian package build support** | Build `.deb` via container using `fpm` or `dpkg-buildpackage` |
| **File locking / concurrency control** | Protects against race conditions or multiple overlapping runs (e.g., via PID or lock file) |
| **Test simulation of users/groups** | Internal test utilities simulate users, home dirs, and files for safe, rootless testing |
| **Extensibility for file filters** | Architecture must support flexible file filtering using functional pipelines or predicate callbacks |
| **Unit & integration testing** | Automated test coverage for engine, file logic, permissions, dry-run, etc. |

---

## 🌟 Nice-to-Have Features (Future Development)

| Feature | Description |
|--------|-------------|
| **Core in Rust** | File scanners might be implemented in RustLang |
| **Configuration file support** | Load config from `.toml` or `.yaml` (e.g., archive dir, exclusions) |
| **JSON logging format** | Optional structured logs for integration with log aggregation systems |
| **Verbose CLI mode** | Optional verbose mode for live, detailed output |
| **Symbolic link handling** | Configurable behavior: skip, follow, or move symlinks safely |
| **Retry & error fallback** | Retry failed file moves with exponential backoff or move to a "quarantine" folder |
| **Metrics & reporting** | Print summary to stdout/log: files moved, skipped, failed, bytes transferred |
| **Scheduling support** | Compatible with `cron` or `systemd timer`; optionally include a `--interval` loop mode |

---

## 🧱 Proposed Project Structure

```bash
archive_files/
├── archive_files/
│   ├── __init__.py
│   ├── cli.py              # CLI entry via typer or argparse
│   ├── engine.py           # Coordinates the entire operation
│   ├── file_retrieval.py   # Get group members and file paths
│   ├── file_mover.py       # Async move logic with dry-run and retry
│   ├── filters.py          # Filter predicates for file selection
│   ├── permissions.py      # Handles sudo/root/user checks
│   ├── locking.py          # PID/lock file implementation
│   └── logging_config.py   # Logging setup (plain or JSON)
├── tests/
│   ├── test_file_retrieval.py
│   ├── test_file_mover.py
│   ├── test_engine.py
│   ├── integration/
│   │   └── test_full_run.py
├── pyproject.toml
├── uv.lock
├── Dockerfile.dev          # Dev/test environment
├── Dockerfile.build        # Build .deb package in clean container
├── debian/
│   ├── control
│   ├── rules
│   └── postinst
└── README.md
```

---

## 🧪 Testing Strategy

### Test Modes
| Type           | Purpose |
|----------------|---------|
| **Unit tests** | Validate internal logic: CLI parsing, filters, file collection, etc. |
| **Integration tests** | Simulate full runs inside Docker with fake users/files |
| **Permission test cases** | Check dry-run, permission errors, and root/sudo logic |
| **Regression tests** | Protect against repeated file move or file loss under concurrent runs |

### Testing Environment
- Based on `Dockerfile.dev`
- Adds mock users/groups
- Avoids touching host system
- Can run both as root and `USER testuser`
- Mount host code directory for dev/test iteration

---

## 📦 Packaging Strategy

### Structure inside `.deb`
| Path                     | Purpose |
|--------------------------|---------|
| `/usr/bin/archive-files` | CLI command |
| `/usr/lib/archive_files/` | Python modules (imported by CLI) |
| `/var/log/archive_files.log` | Persistent log output |
| `/var/archive_files/<user>/` | Archived user files |

### Build
- Run via `Dockerfile.build`
- Uses `fpm` or `dpkg-buildpackage`
- GitHub CI can run this as a job

---

## ⚙️ Toolchain & Tech Stack

| Tool       | Role |
|------------|------|
| `Python >= 3.10` | Core language |
| `uv`       | Dependency management |
| `typer`    | CLI framework |
| `pytest`   | Testing framework |
| `mypy`     | Type checking |
| `ruff`     | Linter |
| `Docker`   | Isolated testing and build environments |
| `GitHub Actions` | CI/CD pipeline |
| `fpm` or `dpkg-buildpackage` | Build `.deb` packages |

---

## 🔄 Execution Logic (Simplified)

```python
def main(group: str, dry_run: bool, filters: list[Callable]):
    users = get_users_in_group(group)
    for user in users:
        files = list_user_files(user)
        filtered = apply_filters(filters, files)
        move_files(filtered, user, dry_run=dry_run)
```

---

## 📌 Functional Design Patterns

- **Functional filtering**: `filters.py` will provide composable predicates like:
  ```python
  def by_extension(ext): return lambda p: p.suffix == ext
  def older_than(days): return lambda p: p.stat().st_mtime < time_threshold
  ```

- **Pluggable filter pipeline**:
  ```python
  def apply_filters(filters, files):
      return [f for f in files if all(pred(f) for pred in filters)]
  ```
