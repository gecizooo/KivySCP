#!/usr/bin/env bash
# SCP // ENTITÁSARCHÍVUM – Kivy terminál indítása.
# Ha a .venv még nincs kész, megpróbálja létrehozni és telepíteni a Kivy-t.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x .venv/bin/python ]; then
  echo "[KivySCP] Virtuális környezet létrehozása…"
  python3 -m venv --system-site-packages .venv 2>/dev/null || python3 -m venv .venv
fi

if ! .venv/bin/python -c "import kivy" >/dev/null 2>&1; then
  echo "[KivySCP] A Kivy nem található a venvben, telepítés…"
  .venv/bin/python -m pip install --upgrade pip >/dev/null 2>&1 || true
  .venv/bin/python -m pip install -r requirements.txt
fi

if ! .venv/bin/python -c "import kivy" >/dev/null 2>&1; then
  echo "[KivySCP] A venvben nincs Kivy; próba a rendszer Pythonnal…" >&2
  if python3 -c "import kivy" >/dev/null 2>&1; then
    exec python3 app.py "$@"
  fi
  echo "[KivySCP] Nem sikerült elindítani. Telepítsd a Kivy-t: python3 -m pip install -r requirements.txt" >&2
  exit 1
fi

exec .venv/bin/python app.py "$@"
