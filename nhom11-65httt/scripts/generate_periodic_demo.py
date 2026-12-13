"""Generate a labelled simulation; never crawl or overwrite real source exports."""
import argparse
from datetime import date
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src/backend"))
from ai.periodic_data import DEFAULT_ROOT, generate_demo


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed-file", type=Path, default=PROJECT / "data/listings.csv")
    parser.add_argument("--output", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--end-date", type=date.fromisoformat, default=date(2026, 12, 13))
    args = parser.parse_args()
    manifest = generate_demo(args.seed_file, args.output, args.end_date)
    print(manifest["notice"])
    for period in manifest["periods"]:
        print(period["id"], period["count"], period["label"])


if __name__ == "__main__":
    main()
