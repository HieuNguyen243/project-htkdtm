"""Validate and idempotently import every ready real batch using existing BI credentials."""
from pathlib import Path
import argparse
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src/backend"))
from ai.collection_batches import DEFAULT_ROOT, load_catalog, load_batch_records, batch_directory
from bi.importer.validator import load_batch, validate_row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-only", action="store_true", help="Check all artifacts without a database connection")
    args = parser.parse_args()
    batches = list(reversed(load_catalog()))
    # Validate every artifact before opening a database connection.
    for batch in batches:
        directory = batch_directory(DEFAULT_ROOT, batch)
        load_batch_records(batch)
        _, rows, _ = load_batch(directory / "listings.csv", directory / "manifest.json")
        for row in rows:
            validate_row(row)
        print(f"Validated {batch['id']}: {len(rows)} normalized records")
    if args.validate_only:
        return
    from bi.importer.import_data import import_batch
    for batch in batches:
        directory = batch_directory(DEFAULT_ROOT, batch)
        import_batch(directory / "listings.csv", directory / "manifest.json", batch["id"])


if __name__ == "__main__":
    main()
