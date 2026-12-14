#!/usr/bin/env bash

set -Eeuo pipefail

cd "$(dirname "$0")"

PYTHON=".venv/Scripts/python.exe"

if [ ! -f "$PYTHON" ]; then
    echo "Please run: bash setup.sh"
    exit 1
fi

if [ ! -f "src/frontend/.env" ]; then
    echo "Missing frontend configuration"
    exit 1
fi

echo "========================================"
echo " PHONG TRO BI - START APPLICATION"
echo "========================================"

"$PYTHON" - <<'PY'
import os
import sys
import subprocess
from pathlib import Path
from dotenv import load_dotenv

root = Path.cwd()
frontend = root / "src" / "frontend"

load_dotenv(
    frontend / ".env",
    override=False
)

print("Frontend:", frontend)

if os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_ANON_KEY"):
    print("Supabase configuration: READY")
else:
    print("Supabase configuration: MISSING")
    print("Local CSV fallback may be used")

print(
    "Superset:",
    os.getenv(
        "SUPERSET_URL",
        "http://localhost:8089"
    )
)

raise SystemExit(
    subprocess.call(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            "app.py",
            "--server.port",
            "8501"
        ],
        cwd=frontend
    )
)
PY
