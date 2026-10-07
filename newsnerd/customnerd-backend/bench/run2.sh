#!/bin/bash
# Usage: run2.sh PORT TAG [PAR]. Frozen set, resumable session IDs, timeout exit=2.
exec /tmp/nn/venv/bin/python "$(dirname "$0")/runner.py" "$@"
