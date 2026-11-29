import csv
import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[4]

SOURCE = ROOT / "data/releases/v20261129_1139"

BATCH_ID = "v20261129_1139_bi_fix01"

TARGET = ROOT / "data/releases" / BATCH_ID

source_csv = SOURCE / "listings.csv"
source_manifest = SOURCE / "manifest.json"

manifest = json.loads(
    source_manifest.read_text(encoding="utf-8-sig")
)

original_sha = hashlib.sha256(
    source_csv.read_bytes()
).hexdigest()

assert original_sha == manifest["files"]["listings.csv"]["sha256"], \
    "Source checksum mismatch"

with source_csv.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    reader = csv.DictReader(f)
    fields = reader.fieldnames
    rows = list(reader)

corrections = []

for row in rows:
    if (
        row["listing_id"] == "phongtro123:711751"
        and row["area_m2"].strip() == "0"
    ):
        corrections.append({
            "listing_id": row["listing_id"],
            "field": "area_m2",
            "old_value": 0,
            "new_value": None,
            "reason": "Zero area treated as missing information"
        })

        row["area_m2"] = ""

assert len(corrections) == 1, \
    "Expected exactly one correction"

assert len(rows) == 672, \
    "Unexpected row count"

TARGET.mkdir(parents=True, exist_ok=False)

output_csv = TARGET / "listings.csv"

with output_csv.open(
    "w",
    encoding="utf-8",
    newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=fields
    )
    writer.writeheader()
    writer.writerows(rows)

checksum = hashlib.sha256(
    output_csv.read_bytes()
).hexdigest()

manifest["parent_batch_id"] = manifest["batch_id"]
manifest["batch_id"] = BATCH_ID
manifest["dataset_version"] = BATCH_ID

manifest["released_at"] = datetime.now(
    timezone.utc
).isoformat()

manifest["files"] = {
    "listings.csv": {
        "sha256": checksum,
        "row_count": len(rows)
    }
}

manifest["bi_corrections"] = corrections

manifest["counts"]["published_listings"] = len(rows)

(TARGET / "manifest.json").write_text(
    json.dumps(
        manifest,
        ensure_ascii=False,
        indent=2
    ),
    encoding="utf-8"
)

print("PREPARE REAL BATCH SUCCESS")
print("Batch:", BATCH_ID)
print("Total rows:", len(rows))
print("Corrected rows:", len(corrections))
print("SHA256:", checksum)
print("Output:", TARGET)
