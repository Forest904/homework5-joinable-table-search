#!/usr/bin/env bash
# Run from any directory; install only into a dedicated, ignored environment.
set -euo pipefail
repo_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"
python_bin="${CODEX_PYTHON:-python3.12}"
"$python_bin" -c 'import sys; assert sys.version_info[:2] == (3, 12), "Python 3.12 required"'
"$python_bin" -m venv .venv-codex
.venv-codex/bin/python -m pip install -r requirements-codex.txt
.venv-codex/bin/python -m pip check
.venv-codex/bin/python -m pytest -m 'not integration' --tb=short
