"""Original observations, combined filters, pagination and future raw snapshots."""
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))

from providers.collection_history import export_csv, export_json, filter_observations, history_signature, load_collection_history


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(name for row in rows for name in row))
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def source_data(tmp_path):
    common = {"title": "Phòng trọ tại Cầu Giấy", "price_raw": "3 triệu/tháng", "rent_vnd_month": "3000000",
              "area_m2": "020", "description_clean": "Nội dung nguyên gốc\nDòng thứ hai", "source_url": "https://example.test/tin"}
    rows = [
        {**common, "listing_id": "001", "source_name": "phongtro123", "district": "Cầu Giấy", "collected_at": "2026-11-25T10:00:00Z"},
        {**common, "listing_id": "001", "source_name": "phongtro123", "district": "Cầu Giấy", "collected_at": "2026-11-25T11:00:00Z"},
        {**common, "listing_id": "002", "source_name": "phongtro123", "district": "Đống Đa", "collected_at": "2026-11-25T10:00:00Z"},
    ]
    write_csv(tmp_path / "phongtro123_rooms.csv", rows)
    write_csv(tmp_path / "mixstay_rooms.csv", [{**common, "listing_id": "mix:1", "source_name": "mixstay", "district": "Cầu Giấy", "collected_at": "2026-11-25T18:00:00+07:00"}])
    write_csv(tmp_path / "thuephongtro_rooms_historical.csv", [{**common, "listing_id": "history:1", "source_name": "thuephongtro", "district": "Thanh Xuân", "listing_status": "expired", "collected_at": "2026-11-25T09:00:00Z"}])
    return tmp_path, rows


def test_raw_values_multiple_observations_and_offset_equivalence(source_data):
    root, _ = source_data
    history = load_collection_history(root)
    assert len(history.records) == 5
    assert len(history.batches) == 3
    assert not history.issues
    repeated = [r for r in history.records if r.values["listing_id"] == "001"]
    assert len(repeated) == 2 and repeated[0].batch_id != repeated[1].batch_id
    assert repeated[0].values["area_m2"] == "020"
    assert repeated[0].values["price_raw"] == "3 triệu/tháng"
    assert "\n" in repeated[0].values["description_clean"]
    same_instant = [r for r in history.records if r.collected_at.startswith("2026-11-25T11:00")]
    assert len({r.batch_id for r in same_instant}) == 1


def test_three_filters_apply_together_and_do_not_modify_sources(source_data):
    root, _ = source_data
    original = (root / "phongtro123_rooms.csv").read_bytes()
    history = load_collection_history(root)
    batch = next(b.id for b in history.batches if "18:00:00" in b.label)
    result = filter_observations(history.records, batch, ["phongtro123"], ["Cầu Giấy"], "phong 001")
    assert len(result) == 1
    assert result[0].values["listing_id"] == "001"
    assert filter_observations(history.records, batch, ["phongtro123"], ["Thanh Xuân"]) == []
    assert (root / "phongtro123_rooms.csv").read_bytes() == original


def test_identical_snapshot_copies_are_collapsed_but_source_duplicates_stay(tmp_path):
    row = {"listing_id": "same", "source_name": "test", "district": "Cầu Giấy", "collected_at": "2026-11-25T10:00:00Z"}
    write_csv(tmp_path / "test_rooms.csv", [row, row])
    archive = tmp_path / "releases/v1/raw/test_rooms.csv"
    write_csv(archive, [row, row])
    history = load_collection_history(tmp_path)
    assert len(history.records) == 2
    assert history.copied_records == 2
    assert len({r.key for r in history.records}) == 2
    assert all(r.artifact == "releases/v1/raw/test_rooms.csv" for r in history.records)


def test_unknown_dates_are_not_invented_and_explicit_run_ids_take_priority(tmp_path):
    write_csv(tmp_path / "test_rooms.csv", [
        {"listing_id": "one", "run_id": "collect-A", "collected_at": "2026-11-25T10:00:00Z"},
        {"listing_id": "two", "run_id": "collect-A", "collected_at": "2026-11-25T11:00:00Z"},
        {"listing_id": "three", "collected_at": "not-a-date"},
        {"listing_id": "four", "collected_at": "2026-11-25T12:00:00"},
    ])
    history = load_collection_history(tmp_path)
    run = next(b for b in history.batches if b.kind == "run")
    assert run.id == "run:collect-A" and run.count == 2
    unknown = next(b for b in history.batches if b.kind == "unknown")
    assert unknown.count == 2 and unknown.collected_from == ""


def test_normalized_files_are_not_substituted_for_originals(tmp_path):
    write_csv(tmp_path / "listings.csv", [{"listing_id": "clean-only"}])
    write_csv(tmp_path / "listings_all.csv", [{"listing_id": "normalized-only"}])
    write_csv(tmp_path / "test_rooms_rejected.csv", [{"source_url": "https://example.test"}])
    assert load_collection_history(tmp_path).records == []


def test_bad_files_are_reported_without_hiding_readable_sources(source_data):
    root, _ = source_data
    (root / "broken_rooms.csv").write_bytes(b"\xff\xfe\x00")
    (root / "ambiguous_rooms.csv").write_text("listing_id,listing_id\none,two\n", encoding="utf-8")
    history = load_collection_history(root)
    assert len(history.records) == 5
    assert len(history.issues) == 2


def test_exports_match_filtered_rows_and_preserve_json_originals(source_data):
    root, _ = source_data
    history = load_collection_history(root)
    selected = filter_observations(history.records, sources=["mixstay"])
    selected[0].values["title"] = "=HYPERLINK(\"https://example.test\")"
    exported = list(csv.DictReader(io.StringIO(export_csv(selected).decode("utf-8-sig"))))
    assert len(exported) == 1
    assert exported[0]["area_m2"] == "020"
    assert exported[0]["title"].startswith("'=")
    exact = json.loads(export_json(selected))[0]
    assert exact["raw"]["title"].startswith("=")
    assert exact["source_file"] == selected[0].artifact
    assert exact["csv_row"] == selected[0].csv_row


def test_new_and_removed_snapshots_invalidate_catalog_signature(source_data):
    root, rows = source_data
    before = history_signature(root)
    write_csv(root / "releases/v1/raw/phongtro123_rooms.csv", rows)
    after = history_signature(root)
    assert before != after


def history_app(root):
    from pathlib import Path
    from ui.data_explorer_view import render_data_explorer_view
    render_data_explorer_view(Path(root))


def test_filter_ui_cascades_and_reset_restores_all_records(source_data):
    from streamlit.testing.v1 import AppTest
    root, _ = source_data
    history = load_collection_history(root)
    app = AppTest.from_function(history_app, args=(str(root),)).run(timeout=20)
    assert not app.exception
    assert app.metric[0].value == "5"
    batch = next(b.id for b in history.batches if "18:00:00" in b.label)
    app.selectbox(key="history_batch").select(batch).run()
    app.multiselect(key="history_sources").set_value(["phongtro123"]).run()
    app.multiselect(key="history_districts").set_value(["Cầu Giấy"]).run()
    assert app.metric[0].value == "1"
    assert app.dataframe[0].value.iloc[0]["listing_id"] == "001"
    historical = next(b.id for b in history.batches if "16:00:00" in b.label)
    app.selectbox(key="history_batch").select(historical).run()
    assert not app.exception
    assert app.multiselect(key="history_sources").value == []
    assert app.multiselect(key="history_districts").value == []
    assert app.dataframe[0].value.iloc[0]["listing_id"] == "history:1"
    app.text_input(key="history_search").set_value("no-such-record").run()
    assert app.metric[0].value == "0"
    assert app.info
    app.button(key="history_reset").click().run()
    assert not app.exception
    assert app.metric[0].value == "5"


def test_pagination_keeps_filters_and_resets_on_scope_change(tmp_path):
    from streamlit.testing.v1 import AppTest
    write_csv(tmp_path / "test_rooms.csv", [{"listing_id": f"{i:03}", "source_name": "test", "district": "Cầu Giấy",
                                            "collected_at": "2026-11-25T10:00:00Z"} for i in range(60)])
    app = AppTest.from_function(history_app, args=(str(tmp_path),)).run(timeout=20)
    assert not app.exception
    first_keys = set(app.dataframe[0].value["listing_id"])
    app.button(key="history_next").click().run()
    assert app.number_input(key="history_page").value == 2
    assert first_keys.isdisjoint(set(app.dataframe[0].value["listing_id"]))
    app.text_input(key="history_search").set_value("001").run()
    assert not app.exception
    assert app.number_input(key="history_page").value == 1
    assert app.dataframe[0].value.iloc[0]["listing_id"] == "001"


def test_selected_row_opens_original_fields_and_provenance(source_data):
    from streamlit.testing.v1 import AppTest
    root, _ = source_data
    with patch("ui.data_explorer_view.st.dataframe", return_value=SimpleNamespace(selection=SimpleNamespace(rows=[0]))):
        app = AppTest.from_function(history_app, args=(str(root),)).run(timeout=20)
    assert not app.exception
    assert any(heading.value == "Chi tiết bản ghi gốc" for heading in app.subheader)
    raw = json.loads(app.json[0].value)
    assert raw["listing_id"] == "001"
    assert raw["area_m2"] == "020"
    assert any("phongtro123_rooms.csv" in caption.value for caption in app.caption)


def test_pipeline_snapshots_preserve_input_bytes_and_do_not_overwrite_history(source_data):
    root, rows = source_data
    pipeline = FRONTEND.parent / "backend/bot/pipeline.py"
    command = [sys.executable, "-X", "utf8", str(pipeline), "--skip-scrape", "--snapshot", "--data-dir", str(root)]
    first_bytes = (root / "phongtro123_rooms.csv").read_bytes()
    first = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert first.returncode == 0, first.stdout + first.stderr
    version1 = json.loads((root / "manifest.json").read_text(encoding="utf-8"))["dataset_version"]
    old_archive = root / "releases" / version1 / "raw/phongtro123_rooms.csv"
    assert old_archive.read_bytes() == first_bytes
    newer = {**rows[0], "collected_at": "2026-11-26T11:00:00Z", "rent_vnd_month": "2900000"}
    write_csv(root / "phongtro123_rooms.csv", [newer])
    second = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert second.returncode == 0, second.stdout + second.stderr
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["dataset_version"] != version1
    assert old_archive.read_bytes() == first_bytes
    assert manifest["raw_files"]["raw/phongtro123_rooms.csv"]["sha256"] == hashlib.sha256((root / "phongtro123_rooms.csv").read_bytes()).hexdigest()
    history = load_collection_history(root)
    assert len(history.records) == 6
    assert len(history.batches) == 4
    assert all("2026-11" in b.collected_from for b in history.batches)
