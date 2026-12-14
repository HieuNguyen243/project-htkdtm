#!/usr/bin/env bash

set -Eeuo pipefail

cd "$(dirname "$0")"

echo "========================================"
echo " PHONG TRO BI - PROJECT SETUP"
echo "========================================"

echo "[1/5] Checking Python 3.12..."

if ! py -3.12 --version; then
    echo "ERROR: Please install Python 3.12"
    exit 1
fi

echo "[2/5] Creating virtual environment..."

if [ ! -d ".venv" ]; then
    py -3.12 -m venv .venv
fi

PYTHON=".venv/Scripts/python.exe"

echo "[3/5] Installing dependencies..."

"$PYTHON" -m pip install --upgrade pip

"$PYTHON" -m pip install \
    -r src/frontend/requirements.txt \
    -r src/backend/ai/requirements.txt \
    -r src/backend/bi/requirements.txt \
    -r src/backend/bi/superset/requirements.txt

echo "[4/5] Preparing configuration..."

if [ ! -f "src/frontend/.env" ]; then
    cp src/frontend/.env.example src/frontend/.env
fi

if [ ! -f "src/backend/bi/.env.reader" ]; then
    cp src/backend/bi/.env.reader.example src/backend/bi/.env.reader
fi

echo "[5/5] Checking dependencies..."

"$PYTHON" -m pip check

echo ""
echo "========================================"
echo " PROJECT SETUP SUCCESS"
echo "========================================"
echo ""
echo "Configure: src/frontend/.env"
echo "Configure BI_DB_PASSWORD privately in: src/backend/bi/.env.reader"
echo "Run app: bash run_app.sh"
