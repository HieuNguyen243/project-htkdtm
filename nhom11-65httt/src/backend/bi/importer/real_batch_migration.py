"""Import original observations and clean snapshots, reconcile, then publish atomically."""
import argparse
from collections import Counter
import csv
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path

from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from ai.collection_batches import DEFAULT_ROOT, batch_directory, load_catalog
from .validator import FIELDS, load_batch, validate_row

PROJECT = Path(__file__).resolve().parents[4]
INVENTORY = DEFAULT_ROOT / "supabase_import_inventory.json"
EXPECTED = {
    "batch_202611_01_real": dict(raw=698, clean=672, room=650, person=22, excluded=0,
        median=3800000, p25=2800000, p75=4800000, m2=153333.33, m2n=649,
        budgets=[66,217,371,536], missing_area=1, missing_fees=340, suspected=66),
    "batch_202612_02_real": dict(raw=111, clean=110, room=106, person=4, excluded=205,
        median=3500000, p25=2800000, p75=4387500, m2=143428.57, m2n=106,
        budgets=[13,42,72,92], missing_area=0, missing_fees=67, suspected=10),
}
RAW_COLUMNS = """batch_id observation_key listing_id source_name source_url district
collected_at posted_at raw_data eligibility_status eligibility_basis exclusion_reason
publication_evidence source_html_sha256 source_artifact source_row_number payload_hash""".split()
SNAPSHOT_COLUMNS = ["listing_id", "batch_id"] + [f for f in FIELDS if f not in {
    "listing_id", "source_name", "source_record_key"}]
RUN_COLUMNS = """batch_id run_id source_name started_at finished_at status pages_visited
detail_urls_count eligible_count excluded_count error_details evidence_artifact""".split()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(value):
    return digest(canonical(value).encode("utf-8"))


def validate_inventory(inventory, path=INVENTORY):
    require(Path(path).is_file() and json.loads(Path(path).read_text(encoding="utf-8")) == inventory,
            "Source inventory checksum mismatch")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def timestamp(value, *, strict=False):
    if not value:
        return None
    try:
        result = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
        if result.tzinfo is not None:
            return result
    except ValueError:
        pass
    if strict:
        raise ValueError("A verified publication timestamp must include a timezone")
    return None


def read_csv_bytes(data):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    require(reader.fieldnames and len(set(reader.fieldnames)) == len(reader.fieldnames), "Ambiguous CSV headers")
    rows = list(reader)
    require(all(None not in row and all(isinstance(v, str) for v in row.values()) for row in rows), "Malformed CSV row")
    return rows


def prepare_packages(root=DEFAULT_ROOT):
    """Read an immutable in-memory package; preserve raw CSV strings verbatim."""
    root = Path(root)
    inventory = {"format": 1, "catalog_sha256": digest((root / "catalog.json").read_bytes()), "batches": {}}
    packages = []
    for catalog in sorted(load_catalog(root), key=lambda b: b["sequence"]):
        batch_id = catalog["id"]
        require(batch_id in EXPECTED, f"No approved reconciliation baseline for {batch_id}")
        expected = EXPECTED[batch_id]
        directory = batch_directory(root, catalog)
        manifest, csv_rows, checksum = load_batch(directory / "listings.csv", directory / "manifest.json")
        require(manifest["batch_id"] == batch_id and manifest["data_origin"] == "real", "Manifest identity mismatch")
        clean = [validate_row(row) for row in csv_rows]
        require(len({r["listing_id"] for r in clean}) == len(clean), "Duplicate clean listing ID")
        require(len(clean) == expected["clean"] == catalog["listing_count"], "Clean count mismatch")
        for column, key in [("source_name", "by_source"), ("district", "by_district"), ("price_basis", "by_price_basis")]:
            require(dict(Counter(r[column] for r in clean)) == manifest["counts"][key], f"Manifest {key} mismatch")

        names = set(manifest["raw_files"]) | set(manifest["files"]) | {"manifest.json"}
        names.update(p.relative_to(directory).as_posix() for p in (directory / "incoming").glob("*_excluded.csv"))
        names.update(p.relative_to(directory).as_posix() for p in (directory / "incoming").glob("*_report.json"))
        names.update(p.relative_to(directory).as_posix() for p in (directory / "incoming").glob("*_events.jsonl"))
        if (directory / "crawl_report.json").is_file():
            names.add("crawl_report.json")
        artifacts = {}
        content = {}
        for name in sorted(names):
            path = (directory / name).resolve()
            require(path.is_relative_to(directory.resolve()), "Artifact outside batch directory")
            content[name] = path.read_bytes()
            artifacts[name] = digest(content[name])
            info = manifest.get("raw_files", {}).get(name) or manifest.get("files", {}).get(name)
            if info:
                require(info["sha256"] == artifacts[name], f"Checksum mismatch: {batch_id}/{name}")
                if "row_count" in info:
                    require(len(read_csv_bytes(content[name])) == info["row_count"], f"Row count mismatch: {name}")
        inventory["batches"][batch_id] = artifacts
        raw_artifacts = {n:h for n,h in artifacts.items() if n.startswith(("raw/", "incoming/")) or n == "crawl_report.json"}
        window = catalog.get("publication_window")
        lower = timestamp(window["from"], strict=True) if window else None
        upper = timestamp(window["through"], strict=True) if window else None
        observations = []
        for name in sorted(n for n in names if n.startswith("raw/") or n.endswith("_excluded.csv")):
            for position, raw in enumerate(read_csv_bytes(content[name]), 1):
                status = raw.get("exclusion_reason", "").strip() if name.endswith("_excluded.csv") else "eligible"
                require(status in {"eligible", "outside_publication_window", "unknown_publication_date", "parse_rejected", "outside_scope"}, "Unknown eligibility status")
                posted = timestamp(raw.get("posted_at"), strict=bool(window and status in {"eligible", "outside_publication_window"}))
                if window and status == "eligible":
                    require(posted is not None and lower <= posted <= upper, "Eligible row outside publication window")
                    require(bool(raw.get("publication_evidence")) and len(raw.get("source_html_sha256", "")) == 64, "Missing publication evidence")
                if window and status == "outside_publication_window":
                    require(not lower <= posted <= upper, "Excluded row actually inside publication window")
                if status == "eligible":
                    require(raw.get("district", "").strip() in manifest["scope"]["districts"], "Raw district outside scope")
                source = raw.get("source_name", "").strip()
                require(bool(source), "Missing raw source_name")
                observations.append(dict(
                    batch_id=batch_id, observation_key=fingerprint([batch_id, name, position]),
                    listing_id=raw.get("listing_id") or None, source_name=source,
                    source_url=raw.get("source_url") or None, district=raw.get("district", "").strip() or None,
                    collected_at=timestamp(raw.get("collected_at")), posted_at=posted, raw_data=raw,
                    eligibility_status=status, eligibility_basis="verified_publication" if window else "legacy_collection",
                    exclusion_reason=raw.get("exclusion_reason") or None,
                    publication_evidence=raw.get("publication_evidence") or None,
                    source_html_sha256=raw.get("source_html_sha256") or None,
                    source_artifact=name, source_row_number=position, payload_hash=fingerprint(raw),
                ))
        require(sum(o["eligibility_status"] == "eligible" for o in observations) == expected["raw"] == catalog["raw_count"], "In-scope raw count mismatch")
        require(sum(o["eligibility_status"] != "eligible" for o in observations) == expected["excluded"], "Excluded raw count mismatch")

        runs = []
        for name in sorted(n for n in names if n.startswith("incoming/") and n.endswith("_report.json")):
            report = json.loads(content[name])
            source = report["source"]
            event_name = f"incoming/{source}_events.jsonl"
            events = [json.loads(line) for line in content[event_name].decode("utf-8-sig").splitlines() if line.strip()]
            counts = dict(Counter(event["outcome"] for event in events))
            require(all(counts.get(k, 0) == v for k,v in report["counts"].items()), f"Crawler event counts mismatch: {source}")
            require(len(events) == report["details_fetched"], "Crawler detail count mismatch")
            ids = {o["raw_data"].get("collection_run_id") for o in observations if o["source_name"] == source}
            ids.discard(None)
            ids.discard("")
            require(len(ids) == 1, f"Ambiguous crawler run identity: {source}")
            runs.append(dict(batch_id=batch_id, run_id=next(iter(ids)), source_name=source,
                started_at=timestamp(report["started_at"], strict=True), finished_at=timestamp(report["finished_at"], strict=True),
                status="succeeded" if report["status"] == "completed" else "partial",
                pages_visited=report["pages_scanned"], detail_urls_count=report["details_fetched"],
                eligible_count=report["accepted_unique"], excluded_count=sum(v for k,v in report["counts"].items() if k != "accepted"),
                error_details={"report":report, "events":events, "artifact_sha256":{name:artifacts[name], event_name:artifacts[event_name]},
                               "note":"Parse-rejected events are preserved here; raw_excluded_count counts only imported excluded CSV observations."},
                evidence_artifact=event_name))
        if runs:
            aggregate = json.loads(content["crawl_report.json"])
            require(aggregate["sources"] == [json.loads(content[f"incoming/{s['source']}_report.json"]) for s in aggregate["sources"]], "Aggregate crawler report differs from source reports")
            require(aggregate["accepted_unique"] == expected["raw"], "Crawler aggregate mismatch")
        packages.append(dict(catalog=catalog, manifest=manifest, checksum=checksum, csv_rows=csv_rows,
            clean=clean, observations=observations, runs=runs, raw_checksum=fingerprint(raw_artifacts),
            publication_from=lower, publication_through=upper,
            collection_started_at=min((r["started_at"] for r in runs), default=None),
            collection_finished_at=max((r["finished_at"] for r in runs), default=None)))
    require({p["catalog"]["id"] for p in packages} == set(EXPECTED), "Both approved real batches are required")
    return packages, inventory


def insert_rows(cur, table, columns, rows, conflict):
    if not rows:
        return
    query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) ON CONFLICT ({}) DO NOTHING").format(
        sql.Identifier(*table.split(".")), sql.SQL(",").join(map(sql.Identifier, columns)),
        sql.SQL(",").join(sql.Placeholder() for _ in columns), sql.SQL(",").join(map(sql.Identifier, conflict)))
    cur.executemany(query, [tuple(Jsonb(row[c]) if isinstance(row[c], (dict,list)) else row[c] for c in columns) for row in rows])


def exact_rows(cur, table, columns, expected, key, batch_id):
    cur.execute(sql.SQL("SELECT {} FROM {} WHERE batch_id=%s").format(
        sql.SQL(",").join(map(sql.Identifier, columns)), sql.Identifier(*table.split("."))), (batch_id,))
    actual = {row[key]:row for row in cur.fetchall()}
    require(len(actual) == len(expected), f"Stored row count differs: {table}/{batch_id}")
    for row in expected:
        require(actual.get(row[key]) == {c:row[c] for c in columns}, f"Stored payload conflict: {table}/{batch_id}/{row[key]}")


def reconcile_storage(cur, package):
    batch_id = package["catalog"]["id"]
    exact_rows(cur, "raw.source_observation", RAW_COLUMNS, package["observations"], "observation_key", batch_id)
    snapshots = [dict(row, batch_id=batch_id) for row in package["clean"]]
    exact_rows(cur, "core.listing_snapshot", SNAPSHOT_COLUMNS, snapshots, "listing_id", batch_id)
    staging = [dict(batch_id=batch_id, row_number=i, raw_data=row, validation_status="valid") for i,row in enumerate(package["csv_rows"],1)]
    exact_rows(cur, "raw.staging_listing", ["batch_id","row_number","raw_data","validation_status"], staging, "row_number", batch_id)
    exact_rows(cur, "audit.crawl_source_run", RUN_COLUMNS, package["runs"], "source_name", batch_id)
    cur.execute("""SELECT s.listing_id,l.source_name,l.source_record_key FROM core.listing_snapshot s
        JOIN core.listing l ON l.listing_id=s.listing_id WHERE s.batch_id=%s""", (batch_id,))
    identities = {r["listing_id"]:(r["source_name"],r["source_record_key"]) for r in cur.fetchall()}
    require(identities == {r["listing_id"]:(r["source_name"],r["source_record_key"]) for r in package["clean"]},
            "Core listing source identity mismatch")
    cur.execute("SELECT COUNT(*) AS n FROM audit.import_issue WHERE batch_id=%s AND severity='error'", (batch_id,))
    require(cur.fetchone()["n"] == 0, "Batch has import errors")


def reconcile_views(cur, package):
    batch_id = package["catalog"]["id"]
    e = EXPECTED[batch_id]
    result = {}
    for view, count in [("vw_listing_by_batch",e["clean"]), ("vw_batch_market_price",e["clean"]),
                        ("vw_batch_affordability",e["clean"]), ("vw_batch_listing_quality",e["clean"]),
                        ("vw_raw_observation",e["raw"]), ("vw_import_batch_quality",1)]:
        cur.execute(sql.SQL("SELECT COUNT(*) AS n FROM analytics.{} WHERE batch_id=%s").format(sql.Identifier(view)), (batch_id,))
        require(cur.fetchone()["n"] == count, f"Published view count mismatch: {view}/{batch_id}")
    cur.execute("""SELECT COUNT(DISTINCT listing_id) AS sample_size, SUM(valid_price) AS valid_price_count,
        PERCENTILE_CONT(.5) WITHIN GROUP (ORDER BY rent_vnd_month) AS median,
        PERCENTILE_CONT(.25) WITHIN GROUP (ORDER BY rent_vnd_month) AS p25,
        PERCENTILE_CONT(.75) WITHIN GROUP (ORDER BY rent_vnd_month) AS p75,
        PERCENTILE_CONT(.5) WITHIN GROUP (ORDER BY rent_per_m2) AS m2,
        SUM(valid_rent_per_m2) AS m2n FROM analytics.vw_batch_market_price
        WHERE batch_id=%s AND data_origin='real' AND price_basis='room'""", (batch_id,))
    price = cur.fetchone()
    require(price["sample_size"] == price["valid_price_count"] == e["room"], "Room sample mismatch")
    for key in ["median","p25","p75","m2","m2n"]:
        require(price[key] is not None and abs(float(price[key])-e[key]) < .011, f"Price metric mismatch: {batch_id}/{key}")
    cur.execute("""SELECT SUM(affordable_2m) AS b2,SUM(affordable_3m) AS b3,
        SUM(affordable_4m) AS b4,SUM(affordable_5m) AS b5,
        1.0*SUM(affordable_3m)/NULLIF(SUM(valid_price),0) AS budget_rate_3
        FROM analytics.vw_batch_affordability WHERE batch_id=%s AND data_origin='real' AND price_basis='room'""", (batch_id,))
    budget = cur.fetchone()
    require([budget[f"b{n}"] for n in [2,3,4,5]] == e["budgets"], "Budget count mismatch")
    require(abs(float(budget["budget_rate_3"])-e["budgets"][1]/e["room"]) < 1e-12, "Budget denominator mismatch")
    cur.execute("""SELECT COUNT(*) AS sample_size,SUM(missing_price) AS missing_price,
        SUM(missing_area) AS missing_area,SUM(missing_address) AS missing_address,
        SUM(missing_district) AS missing_district,SUM(missing_fee_info) AS missing_fees,
        SUM(suspected_duplicate) AS suspected FROM analytics.vw_batch_listing_quality
        WHERE batch_id=%s AND data_origin='real'""", (batch_id,))
    quality = cur.fetchone()
    require(quality["sample_size"] == e["clean"], "Quality sample mismatch")
    for key in ["missing_area","missing_fees","suspected"]:
        require(quality[key] == e[key], f"Quality metric mismatch: {key}")
    require(all(quality[k] == 0 for k in ["missing_price","missing_address","missing_district"]), "Unexpected missing data")
    cur.execute("SELECT * FROM analytics.vw_import_batch_quality WHERE batch_id=%s", (batch_id,))
    audit = cur.fetchone()
    require(audit["total_rows"] == audit["accepted_rows"] == e["clean"] and audit["rejected_rows"] == audit["error_count"] == 0, "Audit count mismatch")
    require(audit["acceptance_rate"] == 100 and audit["acceptance_ratio"] == 1, "Acceptance rate scale mismatch")
    cur.execute("""SELECT price_basis,COUNT(*) AS n FROM analytics.vw_listing_by_batch
        WHERE batch_id=%s GROUP BY price_basis""", (batch_id,))
    price_bases = {r["price_basis"]:r["n"] for r in cur.fetchall()}
    require(price_bases == {"room":e["room"],"person":e["person"]}, "Price basis count mismatch")
    cur.execute("""SELECT source_name,eligible_count,excluded_count,
        error_details->'report'->'counts' AS crawler_counts FROM audit.crawl_source_run
        WHERE batch_id=%s ORDER BY source_name""", (batch_id,))
    source_runs = cur.fetchall()
    result.update(batch_id=batch_id, raw_in_scope=e["raw"], raw_excluded=e["excluded"],
                  clean=e["clean"], room=e["room"], person=e["person"],
                  market=price, budget=budget, quality=quality,
                  import_total=audit["total_rows"], import_accepted=audit["accepted_rows"],
                  import_rejected=audit["rejected_rows"], import_errors=audit["error_count"],
                  published_at=audit["published_at"], checksum=package["checksum"], raw_checksum=package["raw_checksum"],
                  crawler_source_runs=source_runs)
    return result


def migrate(packages, *, publish=False, verify_only=False):
    from .connection import get_connection
    results = []
    with get_connection() as conn:
        # Both batches and their publication markers commit together.
        with conn.transaction():
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute("SELECT pg_advisory_xact_lock(hashtext('observatory:initial-real-batches'))")
                for package in packages:
                    c, m = package["catalog"], package["manifest"]
                    batch_id = c["id"]
                    cur.execute("SELECT * FROM audit.ingest_batch WHERE batch_id=%s FOR UPDATE", (batch_id,))
                    existing = cur.fetchone()
                    metadata = dict(batch_no=c["sequence"], label=c["label"],
                        publication_from=package["publication_from"], publication_through=package["publication_through"],
                        collection_started_at=package["collection_started_at"], collection_finished_at=package["collection_finished_at"],
                        raw_in_scope_count=EXPECTED[batch_id]["raw"], raw_excluded_count=EXPECTED[batch_id]["excluded"],
                        coverage_note=c["coverage_note"], raw_checksum=package["raw_checksum"])
                    if existing:
                        require(existing["checksum"] == package["checksum"], "BATCH_CONFLICT: clean checksum")
                        require(existing["raw_checksum"] in (None,package["raw_checksum"]), "BATCH_CONFLICT: raw checksum")
                        require(existing["data_origin"] == "real" and existing["dataset_version"] == m["dataset_version"], "Batch identity conflict")
                        require(existing["schema_version"] == m["schema_version"] and existing["export_mode"] == m["export_mode"], "Batch schema/export conflict")
                        require(existing["import_status"] == "succeeded", "Existing unfinished/failed batch requires explicit recovery")
                    if verify_only or existing and existing["published_at"] is not None:
                        require(existing is not None and existing["published_at"] is not None, "Verify requires a published batch")
                        require(existing["raw_checksum"] == package["raw_checksum"], "Published raw checksum missing")
                        require(all(existing[k] == v for k,v in metadata.items()), "Published batch metadata conflict")
                        reconcile_storage(cur, package)
                        results.append(dict(reconcile_views(cur, package), operation="verified_existing"))
                        continue
                    if existing:
                        require(all(existing[k] is None or existing[k] == v for k,v in metadata.items()), "Existing batch metadata conflict")
                    cur.execute("""INSERT INTO audit.ingest_batch
                        (batch_id,schema_version,dataset_version,export_mode,data_origin,checksum,import_status,total_rows)
                        VALUES (%s,%s,%s,%s,'real',%s,'processing',%s) ON CONFLICT (batch_id) DO NOTHING""",
                        (batch_id,m["schema_version"],m["dataset_version"],m["export_mode"],package["checksum"],len(package["clean"])))
                    cur.execute(sql.SQL("UPDATE audit.ingest_batch SET {} WHERE batch_id=%s AND published_at IS NULL").format(
                        sql.SQL(",").join(sql.SQL("{}=%s").format(sql.Identifier(k)) for k in metadata)), (*metadata.values(),batch_id))
                    insert_rows(cur,"raw.source_observation",RAW_COLUMNS,package["observations"],["batch_id","observation_key"])
                    insert_rows(cur,"audit.crawl_source_run",RUN_COLUMNS,package["runs"],["batch_id","source_name","run_id"])
                    staging = [dict(batch_id=batch_id,row_number=i,raw_data=row,validation_status="valid") for i,row in enumerate(package["csv_rows"],1)]
                    insert_rows(cur,"raw.staging_listing",["batch_id","row_number","raw_data","validation_status"],staging,["batch_id","row_number"])
                    cur.executemany("""INSERT INTO core.listing(listing_id,source_name,source_record_key,first_seen_at)
                        VALUES (%s,%s,%s,%s) ON CONFLICT (listing_id) DO UPDATE
                        SET first_seen_at=LEAST(core.listing.first_seen_at,EXCLUDED.first_seen_at)""",
                        [(r["listing_id"],r["source_name"],r["source_record_key"],r["collected_at"]) for r in package["clean"]])
                    insert_rows(cur,"core.listing_snapshot",SNAPSHOT_COLUMNS,
                        [dict(r,batch_id=batch_id) for r in package["clean"]],["listing_id","batch_id"])
                    reconcile_storage(cur,package)
                    cur.execute("""UPDATE audit.ingest_batch SET import_status='succeeded',
                        total_rows=%s,accepted_rows=%s,rejected_rows=0,imported_at=COALESCE(imported_at,now())
                        WHERE batch_id=%s""", (len(package["clean"]),len(package["clean"]),batch_id))
                    if publish:
                        cur.execute("UPDATE audit.ingest_batch SET published_at=now() WHERE batch_id=%s AND published_at IS NULL", (batch_id,))
                        results.append(dict(reconcile_views(cur,package),operation="imported_and_published"))
                    else:
                        results.append(dict(batch_id=batch_id,operation="imported_unpublished",clean=len(package["clean"]),raw=len(package["observations"])))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--validate-only",action="store_true")
    mode.add_argument("--freeze-inventory",action="store_true",help="Record hashes of original CSVs, exclusions and crawler logs locally")
    mode.add_argument("--verify-only",action="store_true")
    parser.add_argument("--publish",action="store_true",help="Publish only after full raw/core/view reconciliation inside the transaction")
    parser.add_argument("--report",type=Path)
    args = parser.parse_args()
    packages, inventory = prepare_packages()
    if args.freeze_inventory:
        require(not INVENTORY.exists(), "Inventory already exists; do not silently replace provenance")
        INVENTORY.write_text(json.dumps(inventory,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        print("SOURCE INVENTORY FROZEN")
        return
    validate_inventory(inventory)
    for p in packages:
        print(f"Validated {p['catalog']['id']}: clean={len(p['clean'])}, observations={len(p['observations'])}, source_runs={len(p['runs'])}",flush=True)
    if args.validate_only:
        return
    results = migrate(packages,publish=args.publish,verify_only=args.verify_only)
    report = {"status":"PASS","batches":results}
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=True,default=str,indent=2),flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Driver exceptions may contain source-row detail; keep stdout to a safe summary.
        print(json.dumps({"status":"FAILED","error_type":type(exc).__name__,"message":str(exc).splitlines()[0]},ensure_ascii=True),flush=True)
        raise SystemExit(1)
