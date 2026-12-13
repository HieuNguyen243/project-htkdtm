"""Collect verifiable December postings into a separate real batch, with audit logs."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import urllib.error
from zoneinfo import ZoneInfo

from base_scraper import PoliteHttpFetcher, atomic_write_csv
from config import DATA_DIR, DISTRICTS, USER_AGENT
import phongtro123
import muaban
import mixstay

VN = ZoneInfo("Asia/Bangkok")


def publication_status(value: str, start: datetime, cutoff: datetime) -> str:
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if not stamp.tzinfo:
            return "unknown_publication_date"
        return "accepted" if start <= stamp.astimezone(VN) <= cutoff else "outside_publication_window"
    except (ValueError, AttributeError):
        return "unknown_publication_date"


def collect_source(name: str, output: Path, start: datetime, cutoff: datetime, pages: int, delay: float):
    module = {"phongtro123": phongtro123, "muaban": muaban, "mixstay": mixstay}[name]
    incoming = output / "incoming"
    raw_dir = output / "raw"
    incoming.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(exist_ok=True)
    accepted, excluded, seen = {}, {}, set()
    counts = {"accepted": 0, "outside_publication_window": 0, "unknown_publication_date": 0, "parse_rejected": 0}
    report = {"source": name, "status": "running", "pages_scanned": 0, "details_fetched": 0,
              "started_at": datetime.now(timezone.utc).isoformat(), "counts": counts, "errors": []}
    events_path = incoming / f"{name}_events.jsonl"

    def save():
        for target, records in ((raw_dir / f"{name}_rooms.csv", accepted), (incoming / f"{name}_excluded.csv", excluded)):
            rows = list(records.values())
            if rows:
                fields = list(dict.fromkeys(field for row in rows for field in row))
                atomic_write_csv(target, fields, rows)
        (incoming / f"{name}_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    try:
        fetcher = PoliteHttpFetcher(module.BASE_URL, delay=delay, timeout=20, user_agent=USER_AGENT)
        for slug, district in DISTRICTS.items():
            old_pages = 0
            for page in range(1, 2 if name == "mixstay" else pages + 1):
                url = (f"{module.BASE_URL}/tinh-thanh/ha-noi/quan-{slug}?page={page}" if name == "phongtro123" else
                       muaban.district_url(slug, page) if name == "muaban" else f"{module.BASE_URL}/thue-phong-tro/{slug}")
                body = fetcher.get(url, max_bytes=3_000_000)
                report["pages_scanned"] += 1
                if name == "phongtro123":
                    candidates = [(link, None) for link in phongtro123.listing_links(body)]
                elif name == "muaban":
                    candidates = muaban.parse_listing_links(body, slug)
                else:
                    items, _ = mixstay.parse_listing_page(body, district)
                    candidates = [(item.url, item) for item in items]
                if not candidates:
                    break
                page_accepted = page_old = 0
                for detail_url, candidate in candidates:
                    if detail_url in seen:
                        continue
                    seen.add(detail_url)
                    event = {"url": detail_url, "fetched_at": datetime.now(timezone.utc).isoformat()}
                    try:
                        detail = fetcher.get(detail_url, max_bytes=3_000_000)
                        report["details_fetched"] += 1
                        collected = datetime.now(timezone.utc).isoformat()
                        row = (phongtro123.parse_listing(detail, detail_url, district, collected) if name == "phongtro123" else
                               muaban.parse_detail(detail, detail_url, candidate, district, collected) if name == "muaban" else
                               mixstay.parse_detail(detail, candidate, collected))
                        # Only a source's original publication field qualifies.
                        # MixStay currently exposes no publication date; do not use
                        # collection/update time as a replacement.
                        if name == "mixstay":
                            published = mixstay.product_data(detail).get("datePublished", "")
                            row["posted_at"] = published
                        result = publication_status(row.get("posted_at", ""), start, cutoff)
                        counts[result] += 1
                        row.update(collection_run_id=output.name, publication_evidence=("Ngày đăng" if name == "phongtro123" else
                                   "publish_at / created_at" if name == "muaban" else "Product.datePublished"),
                                   source_html_sha256=hashlib.sha256(detail).hexdigest())
                        event.update(posted_at=row.get("posted_at"), outcome=result, html_sha256=row["source_html_sha256"])
                        if result == "accepted":
                            accepted[row["listing_id"]] = row
                            page_accepted += 1
                        else:
                            row["exclusion_reason"] = result
                            excluded[row["listing_id"]] = row
                            page_old += result == "outside_publication_window"
                    except urllib.error.HTTPError as error:
                        event.update(outcome="http_error", status=error.code)
                        if error.code in (401, 403, 429):
                            raise
                        counts["parse_rejected"] += 1
                    except (ValueError, KeyError, TypeError) as error:
                        counts["parse_rejected"] += 1
                        event.update(outcome="parse_rejected", reason=str(error)[:250])
                    with events_path.open("a", encoding="utf-8") as events:
                        events.write(json.dumps(event, ensure_ascii=False) + "\n")
                    if report["details_fetched"] % 20 == 0:
                        save()
                        print(f"{name}: {report['details_fetched']} details, {len(accepted)} December records", flush=True)
                old_pages = old_pages + 1 if page_accepted == 0 and page_old >= 8 else 0
                save()
                print(f"{name}: {district} page {page}, accepted={len(accepted)}, excluded={len(excluded)}", flush=True)
                if old_pages >= 2:
                    break
        report["status"] = "completed"
    except Exception as error:
        report["status"] = "stopped"
        report["errors"].append({"type": type(error).__name__, "message": str(error)[:250]})
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["accepted_unique"] = len(accepted)
    save()
    print(f"{name}: {report['status']}, {len(accepted)} accepted", flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DATA_DIR / "batches/december_2026_02")
    parser.add_argument("--start-date", type=date.fromisoformat, default=date(2026, 12, 1))
    parser.add_argument("--through-date", type=date.fromisoformat, default=date(2026, 12, 13))
    parser.add_argument("--pages", type=int, default=8)
    parser.add_argument("--delay", type=float, default=1.2)
    args = parser.parse_args()
    if args.delay < 1 or args.pages < 1:
        parser.error("Use at least 1 second delay and one page")
    if (args.output / "manifest.json").exists():
        parser.error("This batch is already prepared. Choose a new output directory; published batches are immutable.")
    start = datetime.combine(args.start_date, datetime.min.time(), VN)
    cutoff = min(datetime.now(VN), datetime.combine(args.through_date + timedelta(days=1), datetime.min.time(), VN) - timedelta(microseconds=1))
    args.output.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(collect_source, name, args.output, start, cutoff, args.pages, args.delay)
                   for name in ("phongtro123", "muaban", "mixstay")]
        reports = [future.result() for future in futures]
    report = {"data_origin": "real", "publication_from": start.isoformat(), "publication_through": cutoff.isoformat(),
              "sources": reports, "accepted_unique": sum(source["accepted_unique"] for source in reports),
              "coverage_note": "Public pages scanned with configured pagination limits; not a census of every December posting."}
    (args.output / "crawl_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if report["accepted_unique"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
