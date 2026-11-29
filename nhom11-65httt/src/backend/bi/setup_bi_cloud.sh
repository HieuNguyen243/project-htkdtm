#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")"

echo "========================================"
echo " PHONGTRO BI - CLOUD SETUP"
echo "========================================"

echo "[1/8] Checking Docker..."
docker info > /dev/null
docker compose -p phongtro-bi version

echo "[2/8] Checking configuration..."

if [ ! -f .env ]; then
    cp .env.example .env
    echo "Please configure Superset credentials in .env"
    exit 1
fi

if [ ! -f .env.reader ]; then
    cp .env.reader.example .env.reader
    echo "Please configure BI_DB_PASSWORD in .env.reader"
    exit 1
fi

echo "[3/8] Preparing Python environment..."

if [ ! -d .venv ]; then
    python -m venv .venv
fi

if [ -f .venv/Scripts/python.exe ]; then
    PYTHON=".venv/Scripts/python.exe"
else
    PYTHON=".venv/bin/python"
fi

"$PYTHON" -m pip install -r requirements.txt
"$PYTHON" -m pip install requests

echo "[4/8] Checking Supabase connection..."

"$PYTHON" - <<'PY'
from cloud_database import fetch_mart

for name in [
    "mart_listings",
    "mart_market_summary",
    "mart_affordability",
    "mart_data_quality",
    "mart_affordability_by_district",
    "mart_data_quality_by_source"
]:
    rows = fetch_mart(name)
    print(name, ":", len(rows))

print("[OK] Supabase connection")
PY

echo "[5/8] Starting Superset..."

docker compose -p phongtro-bi \
    -f docker-compose.cloud.yml \
    config --quiet

docker compose -p phongtro-bi \
    -f docker-compose.cloud.yml \
    up -d --build

echo "[6/8] Initializing Superset..."

docker exec phongtro_superset_app superset db upgrade

docker exec phongtro_superset_app superset init

"$PYTHON" - <<'ADMINPY'
import json
import subprocess
from pathlib import Path
from dotenv import dotenv_values

cfg = dotenv_values(".env")

username = cfg.get("SUPERSET_USER") or "admin"
password = cfg.get("SUPERSET_PASSWORD")

if not password:
    raise RuntimeError("Missing SUPERSET_PASSWORD in .env")

subprocess.run(
    [
        "docker", "cp",
        "superset/init_admin.py",
        "phongtro_superset_app:/tmp/init_admin.py"
    ],
    check=True
)

subprocess.run(
    [
        "docker", "exec", "-i",
        "phongtro_superset_app",
        "python", "/tmp/init_admin.py"
    ],
    input=json.dumps({
        "username": username,
        "password": password
    }),
    text=True,
    check=True
)

print("[OK] Superset admin initialized")
ADMINPY

echo "Waiting for Superset API..."

"$PYTHON" - <<'HEALTHPY'
import time
import requests

for attempt in range(60):
    try:
        r = requests.get(
            "http://localhost:8089/health",
            timeout=5
        )
        if r.status_code == 200:
            print("[OK] Superset is ready")
            break
    except requests.RequestException:
        pass

    time.sleep(3)
else:
    raise RuntimeError("Superset startup timeout")
HEALTHPY

echo "[7/8] Deploying dashboards..."

"$PYTHON" - <<'PY'
import os
import subprocess
import sys
from dotenv import dotenv_values

cfg = dotenv_values(".env")
env = os.environ.copy()

env["SUPERSET_PASSWORD"] = cfg["SUPERSET_PASSWORD"]

subprocess.run(
    [
        sys.executable,
        "superset/build_dashboards.py",
        "--url", "http://localhost:8089",
        "--user", cfg.get("SUPERSET_USER") or "admin",
        "--mode", "cloud",
        "--bootstrap"
    ],
    env=env,
    check=True
)
PY

echo "[8/8] Checking services..."

docker compose -p phongtro-bi -f docker-compose.cloud.yml ps

echo "========================================"
echo " PHONGTRO BI CLOUD SETUP COMPLETED"
echo "========================================"
echo "Superset: http://localhost:8089"
echo "D1: /superset/dashboard/phongtro-market/"
echo "D2: /superset/dashboard/phongtro-affordability/"
echo "D3: /superset/dashboard/phongtro-quality/"
