#!/usr/bin/env sh
set -eu

uv run ruff check .
uv run ruff format --check .
uv run mypy src tests
uv run pytest
