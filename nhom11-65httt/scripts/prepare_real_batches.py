"""Preserve November; validate a completed real December crawl and publish its catalog entry."""
import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src/backend"))
from ai.collection_batches import sha256
from bi.importer.validator import load_batch, validate_row

ROOT = PROJECT / "data/batches"


def finalize(directory, batch_id, raw_count, metadata):
    path = directory / "listings.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields, rows = reader.fieldnames, list(reader)
    corrections = []
    for row in rows:
        if row.get("area_m2") and float(row["area_m2"]) <= 0:
            corrections.append({"listing_id": row["listing_id"], "field": "area_m2", "original": row["area_m2"], "normalized": None})
            row["area_m2"] = ""
            flags = json.loads(row["quality_flags_json"] or "[]")
            row["quality_flags_json"] = json.dumps(sorted(set(flags + ["MISSING_AREA"])))
        validate_row(row)
    if not rows:
        raise ValueError("Cannot publish an empty batch")
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    manifest_path = directory / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest.update(batch_id=batch_id, dataset_version=batch_id, data_origin="real", collection=metadata,
                    normalization_corrections=corrections)
    manifest["counts"]["raw_input"] = raw_count
    manifest["files"]["listings.csv"] = {"sha256": sha256(path), "row_count": len(rows)}
    manifest["raw_files"] = {"raw/" + p.name: {"sha256": sha256(p)} for p in sorted((directory / "raw").glob("*.csv"))}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    load_batch(path, manifest_path)
    return len(rows)


def prepare(include_december=False):
    ROOT.mkdir(parents=True, exist_ok=True)
    catalog_path = ROOT / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.exists() else {"version": 1, "batches": []}
    entries = {b["id"]: b for b in catalog["batches"]}
    specs = [(1, "november_2026_01", "batch_202611_01_real", "Đợt 1 · Tháng 11/2026")]
    if include_december:
        specs.append((2, "december_2026_02", "batch_202612_02_real", "Đợt 2 · Tháng 12/2026"))
    for sequence, name, batch_id, label in specs:
        if batch_id in entries:
            continue  # Registered batches are immutable.
        directory = ROOT / name
        (directory / "raw").mkdir(parents=True, exist_ok=True)
        if sequence == 1:
            for source in sorted((PROJECT / "data").glob("*_rooms*.csv")):
                if source.name.endswith(("_rooms.csv", "_rooms_historical.csv")):
                    shutil.copy2(source, directory / "raw" / source.name)
            for filename in ("listings.csv", "listings_all.csv", "records_to_review.csv", "manifest.json"):
                shutil.copy2(PROJECT / "data" / filename, directory / filename)
            window = None
            coverage = "Bộ dữ liệu cũ thu thập tháng 11; không bảo đảm mọi tin có ngày đăng tháng 11. Không suy ra nhu cầu hoặc tổng cung toàn thị trường."
            raw_count = sum(sum(1 for _ in csv.DictReader(p.open(encoding="utf-8-sig", newline=""))) for p in (directory / "raw").glob("*.csv"))
        else:
            report = json.loads((directory / "crawl_report.json").read_text(encoding="utf-8"))
            if report.get("data_origin") != "real" or not report.get("sources"):
                raise ValueError("Missing completed real crawl report")
            window = {"from": report["publication_from"], "through": report["publication_through"]}
            raw_count = 0
            for path in (directory / "raw").glob("*_rooms.csv"):
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    for row in csv.DictReader(stream):
                        posted = datetime.fromisoformat(row["posted_at"].replace("Z", "+00:00"))
                        if posted.tzinfo is None or not row.get("publication_evidence"):
                            raise ValueError("Unverified publication date")
                        local_day = posted.astimezone(ZoneInfo("Asia/Bangkok")).date().isoformat()
                        if not "2026-12-01" <= local_day <= "2026-12-13" or not datetime.fromisoformat(window["from"]) <= posted <= datetime.fromisoformat(window["through"]):
                            raise ValueError("Publication outside December window")
                        raw_count += 1
            if not raw_count:
                raise ValueError("No verified December listings")
            subprocess.run([sys.executable, str(PROJECT / "src/backend/bot/pipeline.py"), "--skip-scrape", "--data-dir", str(directory / "raw"), "--output", str(directory / "listings.csv")], check=True)
            coverage = "Tin có ngày đăng xác thực từ 01–13/12/2026 trong các trang đã quét; có giới hạn phân trang, không phải toàn bộ thị trường. MixStay không cung cấp ngày đăng xác thực nên được lưu riêng."
        metadata = {"publication_window": window, "coverage_note": coverage}
        count = finalize(directory, batch_id, raw_count, metadata)
        entries[batch_id] = {"id": batch_id, "directory": name, "sequence": sequence, "label": label,
                             "status": "ready", "data_origin": "real", "raw_count": raw_count, "listing_count": count, **metadata}
        catalog["batches"] = sorted(entries.values(), key=lambda b: b["sequence"])
        temporary = catalog_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(catalog_path)
        print(f"Ready {batch_id}: {raw_count} raw, {count} normalized")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-december", action="store_true")
    prepare(parser.parse_args().include_december)
