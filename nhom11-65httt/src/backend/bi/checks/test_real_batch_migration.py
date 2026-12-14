"""Original-data preservation and provenance checks before any database writes."""
from pathlib import Path
import shutil
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from bi.importer.real_batch_migration import (
    DEFAULT_ROOT, INVENTORY, fingerprint, prepare_packages, read_csv_bytes,
    timestamp, validate_inventory,
)


@pytest.fixture(scope="module")
def prepared():
    return prepare_packages()


def test_all_input_counts_and_inventory_match(prepared):
    packages, inventory = prepared
    validate_inventory(inventory)
    assert [len(p["clean"]) for p in packages] == [672,110]
    assert [len(p["observations"]) for p in packages] == [698,316]
    assert [len(p["runs"]) for p in packages] == [0,3]
    assert packages[0]["collection_started_at"] is None
    assert packages[0]["publication_from"] is None


def test_exclusions_and_parse_events_never_become_eligible(prepared):
    packages, _ = prepared
    december = packages[1]
    eligible = [o for o in december["observations"] if o["eligibility_status"] == "eligible"]
    rejected = [o for o in december["observations"] if o["eligibility_status"] != "eligible"]
    assert len(eligible) == 111 and len(rejected) == 205
    assert sum(o["eligibility_status"] == "unknown_publication_date" for o in rejected) == 56
    assert sum(o["eligibility_status"] == "outside_publication_window" for o in rejected) == 149
    assert sum(r["error_details"]["report"]["counts"]["parse_rejected"] for r in december["runs"]) == 136
    assert all(december["publication_from"] <= o["posted_at"] <= december["publication_through"] for o in eligible)
    assert sum(len(r["error_details"]["events"]) for r in december["runs"]) == 452


def test_raw_values_and_repeated_observations_are_preserved(prepared):
    packages, _ = prepared
    for p in packages:
        for row in p["observations"]:
            assert all(isinstance(v,str) for v in row["raw_data"].values())
            assert row["payload_hash"] == fingerprint(row["raw_data"])
    raw = read_csv_bytes(b'listing_id,phone,price_raw,empty\na,00123," 3 trieu ",\n')
    assert raw == [{"listing_id":"a","phone":"00123","price_raw":" 3 trieu ","empty":""}]
    assert fingerprint(["batch","file.csv",1]) != fingerprint(["batch","file.csv",2])


def test_ambiguous_dates_are_not_fabricated():
    assert timestamp("2026-12-01T12:00:00") is None
    assert timestamp("") is None
    with pytest.raises(ValueError,match="timezone"):
        timestamp("2026-12-01T12:00:00",strict=True)


def test_malformed_csv_is_rejected():
    with pytest.raises(ValueError,match="Malformed"):
        read_csv_bytes(b'a,b\n1,2,3\n')


def test_unmanifested_exclusion_changes_fail_frozen_inventory(tmp_path):
    copied = tmp_path / "batches"
    shutil.copytree(DEFAULT_ROOT,copied,ignore=shutil.ignore_patterns("evidence"))
    path = copied / "december_2026_02/incoming/mixstay_excluded.csv"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("MixStay", "Mixstay", 1) if "MixStay" in text else text+"\n",encoding="utf-8")
    _, changed = prepare_packages(copied)
    with pytest.raises(ValueError,match="inventory checksum"):
        validate_inventory(changed,copied / INVENTORY.name)
