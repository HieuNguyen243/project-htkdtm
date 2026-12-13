"""Explicitly synthetic weekly snapshots and month-end available snapshots.

snapshot_at is a scenario date. collected_at/generated_at are the actual time
the simulation was produced. No historical crawl or market trend is asserted.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta, timezone
import csv
import hashlib
import json
from pathlib import Path
import random
from statistics import median
from zoneinfo import ZoneInfo

VERSION = "periodic-demo-v1"
NOTICE = "DỮ LIỆU MÔ PHỎNG: biến động do kịch bản tạo ra, không phải kết quả cào hay xu hướng thị trường thực."
DEFAULT_ROOT = Path(__file__).resolve().parents[3] / "data" / "periodic_demo"
VN_TZ = ZoneInfo("Asia/Bangkok")


def scenario_dates(start: date, end: date) -> list[date]:
    if end < start:
        raise ValueError("Ngày kết thúc phải từ ngày bắt đầu trở đi.")
    dates = [start]
    while dates[-1] + timedelta(days=7) <= end:
        dates.append(dates[-1] + timedelta(days=7))
    if dates[-1] != end:
        dates.append(end)
    return dates


def _dump_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def generate_demo(seed_path: Path, output: Path = DEFAULT_ROOT, end: date = date(2026, 12, 13), random_seed: int = 20261213) -> dict:
    seed_bytes = seed_path.read_bytes()
    seed_hash = hashlib.sha256(seed_bytes).hexdigest()
    with seed_path.open(encoding="utf-8-sig", newline="") as stream:
        seeds = sorted(csv.DictReader(stream), key=lambda row: row["listing_id"])
    if not seeds:
        raise ValueError("Cần tập dữ liệu nền có bản ghi.")
    start = max(datetime.fromisoformat(row["collected_at"].replace("Z", "+00:00")).astimezone(VN_TZ).date() for row in seeds)
    dates = scenario_dates(start, end)
    settings = {"generator_version": VERSION, "seed_sha256": seed_hash, "end_date": end.isoformat(), "random_seed": random_seed}
    manifest_path = output / "manifest.json"
    if manifest_path.exists():
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        if any(existing.get(key) != value for key, value in settings.items()):
            raise ValueError("Thư mục mô phỏng đã chứa kịch bản khác; hãy chọn --output mới.")
        for name, meta in existing["files"].items():
            if hashlib.sha256((output / name).read_bytes()).hexdigest() != meta["sha256"]:
                raise ValueError("Tệp mô phỏng đã thay đổi; không tự ghi đè.")
        return existing
    rng = random.Random(random_seed)
    generated_at = datetime.now(timezone.utc).isoformat()
    scenario = f"periodic_{start:%Y%m%d}_{end:%Y%m%d}"
    live = {}
    counter = 0

    def new_record(seed):
        nonlocal counter
        counter += 1
        row = dict(seed)
        row.update(listing_id=f"simulation:{counter:06}", source_record_key=f"simulation-{counter:06}",
                   public_code=f"SIM-{counter:06}", source_url="", raw_ref="simulation_only",
                   run_id=f"generated_{generated_at}", title="[MÔ PHỎNG] " + seed.get("title", "Tin phòng trọ")[:90],
                   description_clean="Bản ghi mô phỏng phục vụ minh họa cập nhật báo cáo định kỳ. Không phải tin thu thập mới.",
                   address_clean=f"[MÔ PHỎNG] {seed.get('ward', '')}, {seed['district']}",
                   posted_at="", posted_date="", expires_on="", collected_at=generated_at,
                   latitude="", longitude="", geo_confidence="area_only", listing_status="simulation_only",
                   record_status="accepted", is_representative="true", data_origin="synthetic",
                   simulation_scenario=scenario, simulation_notice=NOTICE, seed_listing_id=seed["listing_id"],
                   seed_collected_at=seed["collected_at"], generated_at=generated_at,
                   snapshot_at="", simulation_period_id="", simulation_period_partial="")
        return row

    for seed in seeds:
        row = new_record(seed)
        live[row["listing_id"]] = row
    weekly = []
    files = {}
    for index, stamp in enumerate(dates):
        departed = []
        added = 0
        if index:
            departed = rng.sample(sorted(live), max(1, round(len(live) * .045)))
            for listing_id in departed:
                del live[listing_id]
            added = max(1, round(len(seeds) * (.075 if index < len(dates) - 1 else .04)))
            for _ in range(added):
                row = new_record(rng.choice(seeds))
                live[row["listing_id"]] = row
            factors = {"Cầu Giấy": 1.012, "Đống Đa": 1.007, "Thanh Xuân": .996}
            for row in live.values():
                if row.get("rent_vnd_month"):
                    value = float(row["rent_vnd_month"]) * factors.get(row["district"], 1) * rng.uniform(.985, 1.015)
                    row["rent_vnd_month"] = str(max(100_000, round(value / 10_000) * 10_000))
                if rng.random() < .035:
                    fees = json.loads(row.get("fees_json") or "{}")
                    fees["service"] = {"amount": 100_000, "unit": "VND/month", "status": "known"}
                    row["fees_json"] = json.dumps(fees, ensure_ascii=False)
        period_id = f"week_{stamp:%Y%m%d}"
        partial = index > 0 and (stamp - dates[index - 1]).days < 7
        rows = []
        for row in sorted(live.values(), key=lambda item: item["listing_id"]):
            current = dict(row, snapshot_at=datetime.combine(stamp, datetime.min.time(), VN_TZ).isoformat(),
                           simulation_period_id=period_id, simulation_period_partial=str(partial).lower())
            current["content_hash"] = hashlib.sha256(json.dumps(current, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            rows.append(current)
        path = output / "collections" / period_id / "raw" / "simulation_rooms.csv"
        _dump_csv(path, rows)
        relative = path.relative_to(output).as_posix()
        files[relative] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "row_count": len(rows)}
        weekly.append({"id": period_id, "kind": "week", "snapshot_date": stamp.isoformat(),
                       "label": f"Mốc {stamp:%d/%m/%Y}" + (" · kỳ chưa đủ 7 ngày" if partial else ""),
                       "partial": partial, "count": len(rows), "added": added, "departed": len(departed), "file": relative})
    months = {}
    for period in weekly:
        months[period["snapshot_date"][:7]] = period
    monthly = [{"id": "month_" + month.replace("-", ""), "kind": "month", "snapshot_date": last["snapshot_date"],
                "label": f"Tháng {month[5:]}/{month[:4]} · snapshot cuối có sẵn {last['snapshot_date']}",
                "partial": True, "count": last["count"], "file": last["file"], "source_week": last["id"]}
               for month, last in months.items()]
    manifest = {**settings, "scenario_id": scenario, "data_origin": "synthetic", "notice": NOTICE,
                "generated_at": generated_at, "seed_count": len(seeds), "start_date": start.isoformat(),
                "assumptions": ["Mỗi mốc là snapshot đầy đủ của tập tin đang được quan sát trong kịch bản.",
                                "Tin rời khỏi snapshot không có nghĩa đã thuê thành công.",
                                "Tháng dùng snapshot cuối có sẵn, không cộng lặp quan sát giữa các tuần.",
                                "Các mức thay đổi giá và số tin là tham số minh họa, không phải ước lượng thị trường.",
                                "Chỉ minh họa tháng 11 từ 25/11 và tháng 12 đến 13/12; không so như hai tháng đầy đủ."],
                "periods": weekly + monthly, "files": files}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def load_demo(root: Path = DEFAULT_ROOT) -> dict:
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("data_origin") != "synthetic":
        raise ValueError("Kịch bản phải được đánh dấu synthetic.")
    observations = []
    for period in manifest["periods"]:
        if period["kind"] != "week":
            continue
        target = (root / period["file"]).resolve()
        if not target.is_relative_to(root.resolve()):
            raise ValueError("Đường dẫn snapshot không hợp lệ.")
        if hashlib.sha256(target.read_bytes()).hexdigest() != manifest["files"][period["file"]]["sha256"]:
            raise ValueError("Checksum snapshot mô phỏng không khớp.")
        with target.open(encoding="utf-8-sig", newline="") as stream:
            observations.extend(csv.DictReader(stream))
    return {"manifest": manifest, "observations": observations}


def period_rows(dataset: dict, period_id: str) -> list[dict]:
    period = next(p for p in dataset["manifest"]["periods"] if p["id"] == period_id)
    week_id = period.get("source_week", period["id"])
    return [row for row in dataset["observations"] if row["simulation_period_id"] == week_id]


def temporal_context(dataset: dict, period_id: str, filters: dict | None = None) -> dict:
    manifest = dataset["manifest"]
    current = next(p for p in manifest["periods"] if p["id"] == period_id)
    filters = filters or {}
    series = []
    for period in manifest["periods"]:
        if period["kind"] != current["kind"] or period["snapshot_date"] > current["snapshot_date"]:
            continue
        rows = [row for row in period_rows(dataset, period["id"]) if all(
            value == "Tất cả" or row.get(key) == value for key, value in filters.items())]
        prices = [float(row["rent_vnd_month"]) for row in rows if row.get("price_basis") == "room" and row.get("rent_vnd_month")]
        series.append({"period_id": period["id"], "snapshot_date": period["snapshot_date"], "partial": period["partial"],
                       "listing_count": len(rows), "valid_room_price_count": len(prices),
                       "median_room_rent_vnd": median(prices) if prices else None})
    series.sort(key=lambda point: point["snapshot_date"])
    comparison = {}
    if len(series) >= 2:
        before, after = series[-2:]
        old, new = before["median_room_rent_vnd"], after["median_room_rent_vnd"]
        comparison = {"previous_period_id": before["period_id"], "listing_count_delta": after["listing_count"] - before["listing_count"],
                      "median_rent_delta_vnd": new - old if new is not None and old is not None else None,
                      "median_rent_delta_pct": round((new - old) / old * 100, 2) if new is not None and old else None}
    return {"data_origin": "synthetic", "simulation_notice": NOTICE, "scenario_id": manifest["scenario_id"],
            "period_id": period_id, "period_kind": current["kind"], "snapshot_date": current["snapshot_date"],
            "period_label": current["label"], "partial_period": current["partial"], "time_series": series,
            "comparison": comparison, "assumptions": manifest["assumptions"]}


def temporal_query_context(rows: list[dict], period_id: str) -> dict:
    """Equivalent comparison from guest-authorized Superset query rows only."""
    groups = {}
    for row in rows:
        if row.get("data_origin") != "synthetic":
            raise ValueError("Mixed origin in simulation comparison")
        groups.setdefault(row["period_id"], []).append(row)
    series = []
    for key, observations in groups.items():
        values = [float(row["rent_vnd_month"]) for row in observations if row.get("price_basis") == "room" and row.get("rent_vnd_month")]
        first = observations[0]
        series.append({"period_id": key, "snapshot_date": str(first["snapshot_at"])[:10],
                       "partial": first.get("is_partial") in (True, "true", "True"),
                       "listing_count": len(observations), "valid_room_price_count": len(values),
                       "median_room_rent_vnd": median(values) if values else None})
    series.sort(key=lambda point: point["snapshot_date"])
    current = next((point for point in series if point["period_id"] == period_id), None)
    if current is None:
        raise ValueError("Current period is absent from the comparison query")
    comparison = {}
    if len(series) >= 2:
        before, after = series[-2:]
        old, new = before["median_room_rent_vnd"], after["median_room_rent_vnd"]
        comparison = {"previous_period_id": before["period_id"], "listing_count_delta": after["listing_count"] - before["listing_count"],
                      "median_rent_delta_vnd": new-old if new is not None and old is not None else None,
                      "median_rent_delta_pct": round((new-old)/old*100, 2) if new is not None and old else None}
    return {"data_origin": "synthetic", "simulation_notice": NOTICE, "period_id": period_id,
            "period_kind": period_id.split("_", 1)[0], "snapshot_date": current["snapshot_date"],
            "period_label": groups[period_id][0].get("period_label", period_id), "partial_period": current["partial"],
            "time_series": series, "comparison": comparison,
            "assumptions": ["So sánh các snapshot có dữ liệu trong phạm vi guest token và bộ lọc Superset.",
                            "Số liệu mô phỏng; kỳ tháng là snapshot cuối có sẵn, không phải tổng số tin của các tuần."]}
