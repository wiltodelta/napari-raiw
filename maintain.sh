#!/usr/bin/env bash
# Deterministic two-tier quality gate for napari-raiw.
# Modes:
#   ./maintain.sh            fast commit gate (ruff + offscreen pytest)
#   ./maintain.sh --release  full release gate (or GATE_RELEASE=1): adds dist build + twine check --strict

set -euo pipefail
cd "$(dirname "$0")"

MODE="commit"
for arg in "$@"; do
  case "$arg" in
    --release) MODE="release" ;;
    *) echo "usage: $0 [--release]" >&2; exit 2 ;;
  esac
done
if [ "${GATE_RELEASE:-0}" = "1" ]; then
  MODE="release"
fi

command -v uv >/dev/null 2>&1 ||
  { echo "error: uv is not installed (https://docs.astral.sh/uv/)" >&2; exit 1; }

uvx ruff check src tests
uvx ruff format --check src tests

PYTHONDONTWRITEBYTECODE=1 QT_QPA_PLATFORM=offscreen \
  uv run --no-project --python 3.12 --with . --with PyQt6 --with pytest \
  python -B -m pytest -v --durations=10

if [ "$MODE" = "release" ]; then
  tmp_dir="$(mktemp -d "${TMPDIR:-/tmp}/napari-raiw-dist.XXXXXX")"
  trap 'rm -rf "$tmp_dir"' EXIT
  cp -R LICENSE README.md pyproject.toml src tests "$tmp_dir/"
  uv build "$tmp_dir" --out-dir "$tmp_dir/dist"
  uvx twine check --strict "$tmp_dir/dist"/*
fi
