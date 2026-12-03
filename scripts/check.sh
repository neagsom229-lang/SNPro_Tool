#!/usr/bin/env bash
set -e

echo "Running Ruff linter..."
python -m ruff check .

echo "Running Pytest test suite..."
python -m pytest

echo "All checks passed successfully!"
