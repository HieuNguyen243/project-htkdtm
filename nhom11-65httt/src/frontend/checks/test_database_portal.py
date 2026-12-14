"""Portal DB mode, batch changes, export boundaries and outages without Superset."""
import io,json
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

FRONTEND=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(FRONTEND));sys.path.insert(0,str(FRONTEND.parent/"backend"))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bi.batch_repository import DatabaseUnavailable,BatchUnavailable
from database_fixtures import MemoryRepository
from providers.batch_provider import BatchProvider


@pytest.fixture
def repository(): return MemoryRepository()


@pytest.fixture
def portal(repository,monkeypatch):
    import config
    monkeypatch.setenv("PORTAL_DATA_SOURCE","database")
    monkeypatch.setattr(config,"DEFAULT_GEMINI_API_KEY","")
    with patch("bi.batch_repository.DatabaseBatchRepository",return_value=repository), \
         patch("ui.bi_view.superset_available",return_value=False), \
         patch("ui.bi_view.generate_market_commentary") as generate:
        yield repository,generate


def app():
    from streamlit.testing.v1 import AppTest
    return AppTest.from_file(str(FRONTEND/"app.py")).run(timeout=25)


def test_provider_cannot_fallback_or_cross_batch(repository):
    batch=repository.batches[0]
    with patch("providers.batch_provider.load_batch_records",side_effect=AssertionError("CSV read")):
        provider=BatchProvider(batch,repository=repository)
        assert len(provider.get_listings_list())==110
        assert provider.get_status_summary()["is_supabase"] is True
        with patch.object(repository,"get_listings",side_effect=DatabaseUnavailable("Database offline")):
            with pytest.raises(DatabaseUnavailable): BatchProvider(batch,repository=repository)
        with patch.object(repository,"get_listings",return_value=repository.listings["batch_202611_01_real"]):
            with pytest.raises(BatchUnavailable): BatchProvider(batch,repository=repository)


def test_database_app_runs_with_dataset_files_denied_and_exports_all_rows(portal):
    repository,_=portal
    original=Path.open
    data_root=FRONTEND.parents[1]/"data"
    def denied(path,*args,**kwargs):
        if path.resolve().is_relative_to(data_root.resolve()):
            raise PermissionError("Dataset files are unavailable")
        return original(path,*args,**kwargs)
    with patch.object(Path,"open",denied):
        ui=app()
        assert not ui.exception
        assert ui.selectbox(key="selected_batch_id").value=="batch_202612_02_real"
        assert ui.metric[0].value=="111"
        assert len(ui.dataframe[0].value)==25
        first=set(ui.dataframe[0].value["listing_id"])
        ui.button(key="history_next").click().run(timeout=25)
        assert ui.number_input(key="history_page").value==2
        assert first.isdisjoint(set(ui.dataframe[0].value["listing_id"]))
        ui.button(key="history_prepare_export").click().run(timeout=25)
        export=ui.session_state["history_export_payload"]
        assert export["count"]==111 and len(json.loads(export["json"]))==111
        assert all(r["collection_batch"]=="batch_202612_02_real" for r in json.loads(export["json"]))


def test_batch_switch_clears_raw_filters_and_keeps_chat(portal):
    ui=app()
    assert not ui.exception
    counter=ui.session_state["superset_instance_counter"]
    ui.multiselect(key="history_sources").set_value(["muaban"]).run(timeout=25)
    assert ui.metric[0].value=="94"
    assert any("110 tin trong phạm vi" in m.value for m in ui.markdown)
    ui.session_state["rag_messages"]=[{"role":"assistant","content":"old-scope","engine":"test"}]
    ui.selectbox(key="selected_batch_id").select("batch_202611_01_real").run(timeout=25)
    assert not ui.exception and ui.metric[0].value=="698"
    assert ui.multiselect(key="history_sources").value==[]
    assert ui.session_state["superset_instance_counter"]>counter
    assert ui.session_state["rag_messages"][0]["content"] == "old-scope"
    assert "history_export_payload" not in ui.session_state
    ui.selectbox(key="selected_batch_id").select("batch_202612_02_real").run(timeout=25)
    assert not ui.exception and ui.metric[0].value=="111"


def test_outage_has_error_and_retry_without_zero_counts_or_csv(portal):
    repository,_=portal
    with patch.object(repository,"list_available_batches",side_effect=DatabaseUnavailable("Không kết nối được cơ sở dữ liệu.")), \
         patch("providers.batch_provider.load_batch_records",side_effect=AssertionError("Unexpected CSV fallback")):
        ui=app()
        assert not ui.exception and ui.error
        assert len(ui.metric)==0
        assert ui.button(key="database_retry")


def test_outage_after_loading_never_displays_previous_batch_as_current(portal):
    repository,_=portal
    ui=app()
    assert not ui.exception and ui.metric[0].value=="111"
    with patch.object(repository,"get_listings",side_effect=DatabaseUnavailable("Không kết nối được cơ sở dữ liệu.")):
        ui.run(timeout=25)
        assert not ui.exception and ui.error and len(ui.metric)==0 and len(ui.dataframe)==0
        assert ui.button(key="database_batch_retry")
    ui.button(key="database_batch_retry").click().run(timeout=25)
    assert not ui.exception and ui.metric[0].value=="111"


def test_raw_empty_scope_is_distinct_from_an_outage_and_version_change_clears_exports(portal):
    repository,_=portal
    ui=app()
    ui.text_input(key="history_search").set_value("does-not-exist-zzzz").run(timeout=25)
    assert not ui.exception and ui.metric[0].value=="0" and not ui.error
    ui.button(key="history_reset").click().run(timeout=25)
    ui.button(key="history_prepare_export").click().run(timeout=25)
    assert "history_export_payload" in ui.session_state
    counter=ui.session_state["superset_instance_counter"]
    repository.batches[0]["cache_token"] += ":updated"
    ui.run(timeout=25)
    assert not ui.exception and "history_export_payload" not in ui.session_state
    assert ui.session_state["superset_instance_counter"]>counter


def test_removed_publication_does_not_silently_switch_to_another_batch(portal):
    repository,_=portal
    ui=app()
    ui.selectbox(key="selected_batch_id").select("batch_202611_01_real").run(timeout=25)
    assert ui.metric[0].value=="698"
    repository.batches=repository.batches[:1]
    ui.run(timeout=25)
    assert not ui.exception and ui.warning and len(ui.metric)==0
    assert ui.selectbox(key="selected_batch_id").value is None
    ui.selectbox(key="selected_batch_id").select("batch_202612_02_real").run(timeout=25)
    assert not ui.exception and ui.metric[0].value=="111"


def test_unified_report_has_no_topic_selector_and_includes_person_prices(portal,monkeypatch):
    import config
    monkeypatch.setattr(config,"DEFAULT_GEMINI_API_KEY","SERVER_KEY_DO_NOT_SEND")
    ui=app()
    assert not ui.exception and ui.text_input(key="global_gemini_key").value==""
    assert len(ui.segmented_control) == 0
    assert not any("KHÔNG GIAN PHÂN TÍCH" in text.value for text in ui.markdown)
    assert not ui.exception and ui.selectbox(key="report_basis").value=="Tất cả"
    assert any("110 tin trong phạm vi" in m.value for m in ui.markdown)
