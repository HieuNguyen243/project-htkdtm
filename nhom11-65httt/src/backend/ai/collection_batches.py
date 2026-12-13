"""Validated, immutable real collection batches shared by the portal and importer."""
import csv
import hashlib
import json
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parents[3] / "data" / "batches"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def batch_directory(root, batch):
    root = Path(root).resolve()
    directory = (root / batch["directory"]).resolve()
    if directory == root or not directory.is_relative_to(root):
        raise ValueError("Invalid batch directory")
    return directory


def load_catalog(root=DEFAULT_ROOT):
    root = Path(root)
    catalog = json.loads((root / "catalog.json").read_text(encoding="utf-8"))
    batches = [b for b in catalog["batches"] if b.get("status") == "ready" and b.get("data_origin") == "real"]
    if not batches or len({b["id"] for b in batches}) != len(batches):
        raise ValueError("No valid real batches")
    return sorted(batches, key=lambda b: b["sequence"], reverse=True)


def load_batch_records(batch, root=DEFAULT_ROOT):
    directory = batch_directory(root, batch)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest["batch_id"] != batch["id"] or manifest["data_origin"] != "real":
        raise ValueError("Batch manifest mismatch")
    path = directory / "listings.csv"
    if sha256(path) != manifest["files"]["listings.csv"]["sha256"]:
        raise ValueError("Batch checksum mismatch")
    for name, info in manifest.get("raw_files", {}).items():
        raw_path = (directory / name).resolve()
        if not raw_path.is_relative_to(directory) or sha256(raw_path) != info["sha256"]:
            raise ValueError("Raw batch checksum mismatch")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if not rows or len(rows) != manifest["files"]["listings.csv"]["row_count"]:
        raise ValueError("Empty or incomplete batch")
    return [dict(row, batch_id=batch["id"], data_origin="real", dataset_version=manifest["dataset_version"]) for row in rows]


def batch_context(batch):
    return {"data_origin": "real", "batch_id": batch["id"], "batch_label": batch["label"],
            "publication_window": batch.get("publication_window"), "coverage_note": batch["coverage_note"]}
