#!/bin/sh
set -eu
project=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export PYTHONUTF8=1
exec "$project/.venv/bin/python" "$project/src/main.py" "$@"

