# Archive Files

A modular, secure, and testable Python-based CLI utility that moves files belonging to users in a specified Linux group to a central archive directory.

## Development

### Prerequisites

- Docker (for test environment)
  - `.env` file containing your current user uid, gid
    ```bash
    printf "UID=%s\nGID=%s\n" "$(id -u)" "$(id -g)" > .env
    ```

### When running on host

- Python 3.10+
- UV (optional, for dependency management)

### Setting up Development Environment

```bash
# create venv
uv venv --python 3.10

# Install development dependencies
uv pip install -e ".[dev]"

# Install pre-commit hooks
uv run pre-commit install
```

or simply

```bash
./bootstrap_dev.sh
```

### Running Tests

```bash
docker compose -f docker-compose.dev.yml up --build 
```

### Deploy as Debian package

```bash
docker compose -f docker-compose.dev.yml up --build debian_build
```

The deb package will be build to `./dist`

## License

This project is licensed under the MIT License.

You are free to use, view, and run this code for the purposes of evaluation, discussion, or demonstration.
