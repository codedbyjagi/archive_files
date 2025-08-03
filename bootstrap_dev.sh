#!/usr/bin/env bash

# Bootstrap development environment
# This script sets up a Python virtual environment with development dependencies

set -euo pipefail

# Configuration
readonly PYTHON_VERSION="3.10"
readonly VENV_NAME=".venv"

# Colors for output
readonly RED='\033[0;31m'
readonly GREEN='\033[0;32m'
readonly YELLOW='\033[1;33m'
readonly NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1" >&2
}

# Check if uv is installed
check_uv_installed() {
    if ! command -v uv &> /dev/null; then
        log_error "uv is not installed. Please install it first:"
        log_error "curl -LsSf https://astral.sh/uv/install.sh | sh"
        exit 1
    fi
}

# Create virtual environment
create_venv() {
    log_info "Creating virtual environment with Python ${PYTHON_VERSION}..."
    if uv venv --python "${PYTHON_VERSION}"; then
        log_info "Virtual environment created successfully"
    else
        log_error "Failed to create virtual environment"
        exit 1
    fi
}

# Install dependencies
install_dependencies() {
    log_info "Installing development dependencies..."
    if uv pip install ".[dev]"; then
        log_info "Dependencies installed successfully"
    else
        log_error "Failed to install dependencies"
        exit 1
    fi
}

# Install pre-commit hooks
install_pre_commit() {
    log_info "Installing pre-commit hooks..."
    if uv run pre-commit install; then
        log_info "Pre-commit hooks installed successfully"
    else
        log_error "Failed to install pre-commit hooks"
        exit 1
    fi
}

# Main function
main() {
    log_info "Starting development environment bootstrap..."
    
    check_uv_installed
    create_venv
    install_dependencies
    install_pre_commit
    
    log_info "Development environment setup complete!"
    log_info "To activate the virtual environment, run: source ${VENV_NAME}/bin/activate"
}

# Run main function
main "$@" 