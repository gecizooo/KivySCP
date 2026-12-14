#!/usr/bin/env bash
# SCP // ENTITÁSARCHÍVUM – Kivy terminál indítása a projekt venvjével.
set -euo pipefail
cd "$(dirname "$0")"

if [ -x .venv/bin/python ]; then
  exec .venv/bin/python app.py "$@"
fi

exec python3 app.py "$@"
