"""Emit validated real-batch fixtures for an isolated SQL test database only."""
from datetime import date, datetime
from decimal import Decimal
import importlib.util
import json
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT / "src/backend"))
from ai.collection_batches import load_catalog, batch_directory, DEFAULT_ROOT, load_batch_records
from bi.importer.validator import load_batch, validate_row


def json_value(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(type(value).__name__)


def main():
    batches = []
    for batch in reversed(load_catalog()):
        load_batch_records(batch)  # Verify manifest and original-file checksums.
        directory = batch_directory(DEFAULT_ROOT, batch)
        manifest, rows, checksum = load_batch(directory / "listings.csv", directory / "manifest.json")
        batches.append({"catalog": batch, "manifest": manifest, "checksum": checksum,
                        "rows": [validate_row(row) for row in rows]})
    builder_path = PROJECT / "src/backend/bi/superset/build_dashboards.py"
    spec = importlib.util.spec_from_file_location("dashboard_fixture", builder_path)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    charts = builder.D1 + builder.D2 + builder.D3
    print(json.dumps({"batches": batches, "charts": charts}, default=json_value, ensure_ascii=True))


if __name__ == "__main__":
    main()
