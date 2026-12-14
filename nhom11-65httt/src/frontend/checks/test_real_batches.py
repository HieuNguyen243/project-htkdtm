"""Real batch integrity and isolation through UI, reporting and retrieval."""
import csv
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import shutil
import subprocess
import sys
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

import pytest

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from ai.collection_batches import DEFAULT_ROOT, load_catalog, load_batch_records, batch_directory, batch_context
from providers.batch_provider import BatchProvider
from providers.collection_history import load_collection_history
from providers.market_report import REPORT_SECTIONS
from providers.superset_sync import SupersetSyncClient, SyncError
from database_fixtures import superset_dashboard_responses


def test_ready_real_batches_and_preserved_originals():
    batches = load_catalog()
    assert [b["sequence"] for b in batches] == [2, 1]
    assert [len(load_batch_records(b)) for b in batches] == [110, 672]
    for batch in batches:
        directory = batch_directory(DEFAULT_ROOT, batch)
        history = load_collection_history(directory / "raw")
        assert len(history.records) == batch["raw_count"]
        assert all(row["batch_id"] == batch["id"] and row["data_origin"] == "real" for row in load_batch_records(batch))
    november = batch_directory(DEFAULT_ROOT, batches[1])
    for archived in (november / "raw").glob("*.csv"):
        assert archived.read_bytes() == (DEFAULT_ROOT.parent / archived.name).read_bytes()


def test_december_publication_cohort_and_quarantine():
    batch = load_catalog()[0]
    directory = batch_directory(DEFAULT_ROOT, batch)
    start = datetime.fromisoformat(batch["publication_window"]["from"])
    cutoff = datetime.fromisoformat(batch["publication_window"]["through"])
    rows = []
    for path in (directory / "raw").glob("*.csv"):
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows += list(csv.DictReader(stream))
    assert len(rows) == 111
    for row in rows:
        posted = datetime.fromisoformat(row["posted_at"])
        assert start <= posted <= cutoff
        assert posted.astimezone(ZoneInfo("Asia/Bangkok")).strftime("%Y-%m") == "2026-12"
        assert row["publication_evidence"] and len(row["source_html_sha256"]) == 64
    with (directory / "incoming/mixstay_excluded.csv").open(encoding="utf-8-sig", newline="") as stream:
        excluded = list(csv.DictReader(stream))
    assert len(excluded) == 56
    assert all(row["exclusion_reason"] == "unknown_publication_date" for row in excluded)
    assert not any(r["source_name"] == "mixstay" for r in rows)


def test_corrupted_or_untrusted_batch_cannot_load(tmp_path):
    batch = load_catalog()[0]
    copied = tmp_path / batch["directory"]
    shutil.copytree(batch_directory(DEFAULT_ROOT, batch), copied)
    with (copied / "listings.csv").open("a", encoding="utf-8") as stream:
        stream.write("tampered\n")
    with pytest.raises(ValueError, match="checksum"):
        load_batch_records(batch, tmp_path)
    with pytest.raises(ValueError, match="directory"):
        batch_directory(tmp_path, {"directory": "../outside"})
    (tmp_path / "catalog.json").write_text(json.dumps({"batches": [dict(batch, status="processing")]}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_catalog(tmp_path)


def test_all_normalized_rows_pass_database_contract():
    from bi.importer.validator import load_batch, validate_row
    for batch in load_catalog():
        directory = batch_directory(DEFAULT_ROOT, batch)
        _, rows, _ = load_batch(directory / "listings.csv", directory / "manifest.json")
        assert len(rows) == batch["listing_count"]
        for row in rows:
            validate_row(row)


def test_collector_handles_timezone_boundaries_and_unknown_dates():
    bot = FRONTEND.parent / "backend/bot"
    code = '''from collect_month_batch import publication_status, VN
from datetime import datetime
start=datetime(2026,12,1,tzinfo=VN)
end=datetime(2026,12,13,16,tzinfo=VN)
assert publication_status('2026-11-30T17:00:00Z',start,end)=='accepted'
assert publication_status('2026-11-30T16:59:59Z',start,end)=='outside_publication_window'
assert publication_status('2026-12-13T09:00:01Z',start,end)=='outside_publication_window'
for value in ('',None,'bad','2026-12-12T10:00:00'):
 assert publication_status(value,start,end)=='unknown_publication_date'
'''
    result = subprocess.run([sys.executable, "-c", code], cwd=bot, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr


def test_guest_token_cache_refresh_and_rls_are_isolated_by_batch():
    client = SupersetSyncClient("http://localhost:8089")
    responses = superset_dashboard_responses()
    tokens = []
    def request(method, path, **kwargs):
        if path == "/security/guest_token/":
            tokens.append(kwargs["json"])
            return {"token": "token-" + str(len(tokens))}
        return deepcopy(responses[path])
    with patch.object(client, "authenticate"), patch.object(client, "_request", side_effect=request):
        first = client.prepare("phongtro-market", "batch_1")
        second = client.prepare("phongtro-market", "batch_2")
        assert first["guest_token"] != second["guest_token"]
        assert "batch_id = 'batch_1'" in tokens[0]["rls"][0]["clause"]
        assert "batch_id = 'batch_2'" in tokens[1]["rls"][0]["clause"]
        assert client.prepare("phongtro-market", "batch_1") is first
        client.refresh("phongtro-market", "batch_1")
        client.prepare("phongtro-market", "batch_1")
        assert client.prepare("phongtro-market", "batch_2") is second
        assert len(tokens) == 3
        with pytest.raises(SyncError):
            client.prepare("phongtro-market", "invalid' OR TRUE")








def test_sidebar_defaults_latest_and_switches_raw_ai_chat_and_embed():
    from streamlit.testing.v1 import AppTest
    newest, oldest = load_catalog()
    generated = {"summary": "Nhận định kiểm thử", **{key: ["Đối chiếu dữ liệu."] for key in REPORT_SECTIONS}}
    with patch("ui.bi_view.superset_available", return_value=False), \
         patch("ui.bi_view.generate_market_commentary", return_value=generated) as generate, \
         patch("providers.csv_chat_service.CsvChatService.ask_rag_assistant", return_value={"answer": "Đã kiểm tra.", "engine": "local"}) as chat:
        app = AppTest.from_file(str(FRONTEND / "app.py")).run(timeout=20)
        assert not app.exception
        assert app.selectbox(key="selected_batch_id").value == newest["id"]
        assert app.metric[0].value == "111"
        instance = app.session_state["superset_instance_counter"]
        app.text_input(key="global_gemini_key").set_value("TEST-KEY").run()
        generate.assert_not_called()
        app.chat_input[0].set_value("Có bao nhiêu tin?").run()
        assert chat.call_args.kwargs["ui_context"]["batch_id"] == newest["id"]
        app.selectbox(key="selected_batch_id").select(oldest["id"]).run()
        assert not app.exception
        assert app.metric[0].value == "698"
        assert app.session_state["superset_instance_counter"] > instance
        assert any(message.get("content") == "Đã kiểm tra." for message in app.session_state["rag_messages"])
        generate.assert_not_called()
        app.button(key="generate_market_report").click().run()
        assert generate.call_args.args[0]["batch_id"] == oldest["id"]
        assert generate.call_args.args[0]["sample_size"] == 672
        app.selectbox(key="selected_batch_id").select(newest["id"]).run()
        assert not app.exception
        assert app.metric[0].value == "111"
        assert generate.call_count == 1
        app.button(key="generate_market_report").click().run()
        assert generate.call_args.args[0]["batch_id"] == newest["id"]
        assert generate.call_args.args[0]["sample_size"] == 110
        app.run()
        assert generate.call_count == 2
