"""Read-only history of original source CSV observations, before ETL filtering.

Old exports lack collection IDs, so they are grouped by their actual collection
timestamp (not the ETL/release date). Identical copies in multiple snapshots are
collapsed while repeated observations and duplicates within an original file stay.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import unicodedata
from zoneinfo import ZoneInfo

from config import PROJECT_DATA_DIR

LOCAL_TZ = ZoneInfo("Asia/Bangkok")
UNKNOWN = "Chưa rõ"


@dataclass
class RawObservation:
    key: str
    batch_id: str
    source: str
    district: str
    collected_at: str
    artifact: str
    csv_row: int
    values: dict[str, str]


@dataclass
class CollectionBatch:
    id: str
    label: str
    kind: str
    count: int
    sources: list[str]
    collected_from: str
    collected_to: str


@dataclass
class CollectionHistory:
    records: list[RawObservation]
    batches: list[CollectionBatch]
    files: list[str]
    issues: list[str]
    copied_records: int = 0


def discover_source_files(data_dir: Path = PROJECT_DATA_DIR) -> list[Path]:
    root = Path(data_dir).resolve()
    # Archived originals take precedence over mutable current copies.
    files = list(root.glob("releases/*/raw/*_rooms*.csv")) + list(root.glob("collections/*/raw/*_rooms*.csv"))
    files += list(root.glob("*_rooms.csv")) + list(root.glob("*_rooms_historical.csv"))
    return sorted(set(p for p in files if p.resolve().is_relative_to(root) and
                      (p.name.endswith("_rooms.csv") or p.name.endswith("_rooms_historical.csv"))),
                  key=lambda p: (p.parent == root, p.as_posix()))


def history_signature(data_dir: Path = PROJECT_DATA_DIR) -> tuple:
    signature = []
    for path in discover_source_files(data_dir):
        try:
            stat = path.stat()
            signature.append((str(path), stat.st_mtime_ns, stat.st_size))
        except OSError:
            continue
    return tuple(signature)


def _timestamp(value: str) -> datetime | None:
    try:
        stamp = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        # Existing collectors use ISO offsets. A timestamp with no timezone is
        # ambiguous: do not silently assign it to a different known batch.
        return stamp.astimezone(timezone.utc) if stamp.tzinfo else None
    except (ValueError, AttributeError):
        return None


def _batch_identity(row: dict, artifact: str) -> tuple[str, str]:
    if row.get("data_origin") == "synthetic" and row.get("simulation_period_id"):
        return "simulation:" + row["simulation_period_id"], "simulation"
    run = row.get("collection_run_id") or row.get("run_id")
    if run and run.strip():
        return "run:" + run.strip(), "run"
    stamp = _timestamp(row.get("collected_at", ""))
    if stamp:
        return "time:" + stamp.isoformat(), "timestamp"
    # This is an explicit unknown group, never a fabricated collection date.
    return "unknown:" + artifact, "unknown"


def load_collection_history(data_dir: Path = PROJECT_DATA_DIR) -> CollectionHistory:
    root = Path(data_dir).resolve()
    records, files, issues = [], [], []
    kinds = {}
    seen_copies = Counter()
    copied_records = 0
    for path in discover_source_files(root):
        artifact = path.relative_to(root).as_posix()
        try:
            with path.open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream, strict=True)
                fields = reader.fieldnames
                if not fields or len(fields) != len(set(fields)) or "listing_id" not in fields:
                    raise ValueError("Missing listing ID or ambiguous columns")
                raw_rows = list(reader)
            files.append(artifact)
            occurrences = Counter()
            malformed = 0
            for position, original in enumerate(raw_rows, start=2):
                if None in original:
                    malformed += 1
                    continue
                row = {name: value if value is not None else "" for name, value in original.items()}
                fingerprint = hashlib.sha256((path.name + json.dumps(row, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()
                occurrences[fingerprint] += 1
                if occurrences[fingerprint] <= seen_copies[fingerprint]:
                    copied_records += 1
                    continue
                batch_id, kind = _batch_identity(row, artifact)
                kinds[batch_id] = kind
                stamp = _timestamp(row.get("collected_at", ""))
                source = row.get("source_name", "").strip() or path.name.split("_rooms", 1)[0]
                key = hashlib.sha256(f"{artifact}:{position}:{fingerprint}".encode()).hexdigest()[:24]
                records.append(RawObservation(key, batch_id, source, row.get("district", "").strip() or UNKNOWN,
                                              stamp.isoformat() if stamp else row.get("collected_at", ""),
                                              artifact, position, row))
            for fingerprint, count in occurrences.items():
                seen_copies[fingerprint] = max(seen_copies[fingerprint], count)
            if malformed:
                issues.append(f"{artifact}: bỏ qua {malformed} dòng có số cột không khớp tiêu đề.")
        except (OSError, UnicodeError, csv.Error, ValueError):
            issues.append(f"Không đọc được tệp nguồn {artifact}; kiểm tra mã hóa UTF-8 và cấu trúc CSV.")
    groups = defaultdict(list)
    for record in records:
        groups[record.batch_id].append(record)
    batches = []
    for batch_id, members in groups.items():
        dates = sorted(stamp for r in members if (stamp := _timestamp(
            r.values.get("snapshot_at", "") if kinds[batch_id] == "simulation" else r.collected_at)))
        start, end = (dates[0].isoformat(), dates[-1].isoformat()) if dates else ("", "")
        kind = kinds[batch_id]
        if kind == "simulation":
            label = "[MÔ PHỎNG] " + (dates[0].astimezone(LOCAL_TZ).strftime("%d/%m/%Y") if dates else batch_id)
        elif kind == "run":
            label = batch_id.removeprefix("run:")
        elif dates:
            label = dates[0].astimezone(LOCAL_TZ).strftime("%d/%m/%Y · %H:%M:%S")
        else:
            label = f"Chưa rõ đợt · {Path(members[0].artifact).name}"
        sources = sorted({r.source for r in members})
        batches.append(CollectionBatch(batch_id, f"{label} · {len(members):,} bản ghi", kind,
                                       len(members), sources, start, end))
    batches.sort(key=lambda b: (b.collected_to, b.id), reverse=True)
    records.sort(key=lambda r: (r.collected_at, r.source, r.key), reverse=True)
    return CollectionHistory(records, batches, files, issues, copied_records)


def filter_observations(records: list[RawObservation], batch_id: str | None = None,
                        sources: list[str] | None = None, districts: list[str] | None = None,
                        query: str = "") -> list[RawObservation]:
    def normalize(value):
        text = unicodedata.normalize("NFD", value.lower().replace("đ", "d"))
        return "".join(c for c in text if unicodedata.category(c) != "Mn")
    terms = normalize(query.strip()).split()
    return [r for r in records if (not batch_id or r.batch_id == batch_id)
            and (not sources or r.source in sources) and (not districts or r.district in districts)
            and (not terms or all(term in normalize(" ".join(r.values.values())) for term in terms))]


def export_json(records: list[RawObservation]) -> str:
    return json.dumps([{"collection_batch": r.batch_id, "source_file": r.artifact,
                        "csv_row": r.csv_row, "raw": r.values} for r in records], ensure_ascii=False, indent=2)


def export_csv(records: list[RawObservation]) -> bytes:
    """Union source schemas; neutralize spreadsheet formulas in the CSV copy."""
    fields = list(dict.fromkeys(name for r in records for name in r.values))
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for record in records:
        safe = {name: ("'" + value if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")) else value)
                for name, value in record.values.items()}
        writer.writerow(safe)
    return output.getvalue().encode("utf-8-sig")
