#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")"

INSTANCE_MODE=""
LEGACY_VIEWS=0

while (($#)); do
    case "$1" in
        --fresh)
            INSTANCE_MODE="fresh"
            ;;
        --reuse-existing)
            INSTANCE_MODE="existing"
            ;;
        --legacy-views)
            LEGACY_VIEWS=1
            ;;
        *)
            echo "Usage: bash setup_bi_cloud.sh --fresh [--legacy-views]"
            echo "   or: bash setup_bi_cloud.sh --reuse-existing"
            exit 2
            ;;
    esac
    shift
done

if [[ -z "$INSTANCE_MODE" ]]; then
    echo "Choose an instance explicitly to avoid accidentally reusing Superset metadata."
    echo "Use --fresh to create a separate instance, or --reuse-existing to use the old one."
    exit 2
fi

if [[ "$LEGACY_VIEWS" -eq 1 && "$INSTANCE_MODE" != "fresh" ]]; then
    echo "--legacy-views can only be used with --fresh."
    exit 2
fi

if [[ "$INSTANCE_MODE" == "fresh" ]]; then
    COMPOSE_PROJECT="phongtro-bi-fresh"
    COMPOSE_FILE="docker-compose.cloud.fresh.yml"
    SUPERSET_CONTAINER="phongtro_superset_fresh_app"
    SUPERSET_URL="http://localhost:8091"
    if [[ "$LEGACY_VIEWS" -eq 1 ]]; then
        DATASET_MODE="legacy"
    else
        DATASET_MODE="batch"
    fi
else
    COMPOSE_PROJECT="phongtro-bi"
    COMPOSE_FILE="docker-compose.cloud.yml"
    SUPERSET_CONTAINER="phongtro_superset_app"
    SUPERSET_URL="http://localhost:8089"
    DATASET_MODE="legacy"
    echo "[WARNING] This mode reuses the existing Superset metadata volume."
fi

export COMPOSE_PROJECT COMPOSE_FILE SUPERSET_CONTAINER SUPERSET_URL DATASET_MODE

compose() {
    docker compose --env-file .env -p "$COMPOSE_PROJECT" -f "$COMPOSE_FILE" "$@"
}

echo "========================================"
echo " PHONGTRO BI - CLOUD SETUP ($INSTANCE_MODE)"
echo "========================================"

echo "[1/8] Checking Docker..."
docker info > /dev/null
docker compose version

echo "[2/8] Checking configuration..."

if [ ! -f .env ]; then
    cp .env.example .env
    echo "Configure Superset credentials in .env, then rerun this script."
    exit 1
fi

if [ ! -f .env.reader ]; then
    cp .env.reader.example .env.reader
    echo "Configure BI_DB_PASSWORD in .env.reader, then rerun this script."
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

"$PYTHON" - <<'CONFIGPY'
from dotenv import dotenv_values

cfg = dotenv_values(".env")
required = ("SUPERSET_DB_PASSWORD", "SUPERSET_PASSWORD", "SUPERSET_SECRET_KEY")
placeholders = {"", "change_me", "changeme", "your_secret_key"}
missing = [
    key for key in required
    if not cfg.get(key) or cfg[key].strip().lower() in placeholders
]
if missing:
    raise RuntimeError(
        "Configure non-placeholder values in .env for: " + ", ".join(missing)
    )
CONFIGPY

echo "[4/8] Checking Supabase connection and required views..."

DATASET_MODE="$DATASET_MODE" "$PYTHON" - <<'CHECKPY'
import os
from cloud_database import fetch_mart

if os.environ["DATASET_MODE"] == "batch":
    names = (
        "vw_batch_market_price",
        "vw_batch_affordability",
        "vw_batch_listing_quality",
        "vw_import_batch_quality",
    )
elif os.environ["DATASET_MODE"] == "legacy":
    names = (
        "vw_market_price",
        "vw_affordability",
        "vw_listing_quality",
        "vw_import_batch_quality",
    )
else:
    names = (
        "mart_listings",
        "mart_market_summary",
        "mart_affordability",
        "mart_data_quality",
        "mart_affordability_by_district",
        "mart_data_quality_by_source",
    )

batch_ids = set()
for name in names:
    rows = fetch_mart(name)
    if not rows:
        raise RuntimeError(f"{name} returned no rows; refusing to build empty dashboards")
    print(name, ":", len(rows))
    batch_ids.update(
        str(row["batch_id"])
        for row in rows
        if row.get("batch_id") is not None
    )

if batch_ids:
    print("Published batches visible to this reader:", len(batch_ids))
    if os.environ["DATASET_MODE"] == "legacy":
        print("[NOTICE] Legacy-view mode; batch history is not enabled.")

print("[OK] Supabase connection and dashboard sources")
CHECKPY

echo "[5/8] Starting the selected Superset instance..."

compose config --quiet
compose up -d --build

echo "[6/8] Initializing Superset..."

compose exec -T superset_bi superset db upgrade
compose exec -T superset_bi superset init

"$PYTHON" - <<'ADMINPY'
import json
import os
import subprocess
from dotenv import dotenv_values

cfg = dotenv_values(".env")
username = cfg.get("SUPERSET_USER") or "admin"
password = cfg.get("SUPERSET_PASSWORD")
container = os.environ["SUPERSET_CONTAINER"]

if not password:
    raise RuntimeError("Missing SUPERSET_PASSWORD in .env")

subprocess.run(
    ["docker", "cp", "superset/init_admin.py", f"{container}:/tmp/init_admin.py"],
    check=True,
)
subprocess.run(
    [
        "docker", "exec", "-i", container,
        "python", "/tmp/init_admin.py",
    ],
    input=json.dumps({"username": username, "password": password}),
    text=True,
    check=True,
)
print("[OK] Superset admin initialized")
ADMINPY

echo "Waiting for Superset API..."

"$PYTHON" - <<'HEALTHPY'
import os
import time
import requests

url = os.environ["SUPERSET_URL"] + "/health"
for attempt in range(60):
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            print("[OK] Superset is ready")
            break
    except requests.RequestException:
        pass
    time.sleep(3)
else:
    raise RuntimeError("Superset startup timeout")
HEALTHPY

echo "[7/8] Deploying dashboards..."

"$PYTHON" - <<'DASHBOARDPY'
import os
import subprocess
import sys
from dotenv import dotenv_values

cfg = dotenv_values(".env")
env = os.environ.copy()
env["SUPERSET_PASSWORD"] = cfg["SUPERSET_PASSWORD"]
command = [
    sys.executable,
    "superset/build_dashboards.py",
    "--url", os.environ["SUPERSET_URL"],
    "--user", cfg.get("SUPERSET_USER") or "admin",
    "--mode", "cloud",
    "--bootstrap",
]
if os.environ["DATASET_MODE"] == "batch":
    command.append("--batch-history")
subprocess.run(command, env=env, check=True)
DASHBOARDPY

echo "[8/8] Checking services..."
compose ps

echo "========================================"
echo " PHONGTRO BI CLOUD SETUP COMPLETED"
echo "========================================"
echo "Superset: $SUPERSET_URL"
echo "D1: $SUPERSET_URL/superset/dashboard/phongtro-market/"
echo "D2: $SUPERSET_URL/superset/dashboard/phongtro-affordability/"
echo "D3: $SUPERSET_URL/superset/dashboard/phongtro-quality/"
if [[ "$INSTANCE_MODE" == "fresh" ]]; then
    echo "Metadata volume: phongtro_superset_fresh_metadata"
    echo "Old instance and metadata volume were not modified."
fi
