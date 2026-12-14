"""Opt-in, read-only integration checks against published Supabase batches."""
import os
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

FRONTEND=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(FRONTEND));sys.path.insert(0,str(FRONTEND.parent/"backend"))
from bi.batch_repository import DatabaseBatchRepository,BatchUnavailable
from providers.batch_provider import BatchProvider
from providers.market_report import build_report_context

pytestmark=pytest.mark.skipif(os.getenv("RUN_SUPABASE_INTEGRATION")!="1",reason="Requires explicit live read-only integration run")


@pytest.fixture(scope="module")
def repository(): return DatabaseBatchRepository()


def test_published_batches_and_provider_counts(repository):
    batches=repository.list_available_batches()
    assert [b["id"] for b in batches[:2]]==["batch_202612_02_real","batch_202611_01_real"]
    for batch,clean,raw in [(batches[0],110,111),(batches[1],672,698)]:
        provider=BatchProvider(batch,repository=repository)
        assert provider.get_status_summary()["is_supabase"] is True
        assert len(provider.get_listings_list())==clean
        assert repository.count_raw(batch["id"])==raw
        assert all(r["batch_id"]==batch["id"] for r in provider.get_listings_list())


def test_pagination_filters_and_complete_export(repository):
    batch="batch_202612_02_real"
    first=repository.get_raw_page(batch,limit=25)
    second=repository.get_raw_page(batch,cursor=first["next_cursor"],limit=25)
    assert len(first["rows"])==len(second["rows"])==25
    assert {r["observation_id"] for r in first["rows"]}.isdisjoint({r["observation_id"] for r in second["rows"]})
    filters={"sources":["muaban"],"districts":["Cầu Giấy","Thanh Xuân"]}
    summary=repository.get_raw_summary(batch,filters)
    exported=repository.export_raw(batch,filters)
    assert len(exported)==summary["count"]>25
    assert all(r["source_name"]=="muaban" and r["district"] in filters["districts"] and r["batch_id"]==batch for r in exported)
    exact=first["rows"][0]["raw_data"]["listing_id"]
    assert repository.count_raw(batch,{"query":exact})>=1


def test_unpublished_and_cross_batch_detail_are_blocked(repository):
    with pytest.raises(BatchUnavailable): repository.get_listings("unpublished_test_batch")
    old=repository.get_raw_page("batch_202611_01_real",limit=1)["rows"][0]
    with pytest.raises(BatchUnavailable): repository.get_raw_detail("batch_202612_02_real",old["observation_id"])


def test_ai_context_is_grounded_in_database_batch(repository):
    rows=repository.get_listings("batch_202612_02_real")
    room=[r for r in rows if r["price_basis"]=="room"]
    context=build_report_context(room,"Giá thuê",{"price_basis":"room"},"Supabase")
    assert context["sample_size"]==106
    assert context["overall_prices"][0]["median_rent_vnd"]==3500000


def test_live_ui_works_with_all_local_dataset_files_denied(repository,monkeypatch):
    from streamlit.testing.v1 import AppTest
    import config
    monkeypatch.setenv("PORTAL_DATA_SOURCE","database")
    monkeypatch.setattr(config,"DEFAULT_GEMINI_API_KEY","")
    original=Path.open
    data_root=FRONTEND.parents[1]/"data"
    def deny(path,*args,**kwargs):
        if path.resolve().is_relative_to(data_root.resolve()): raise PermissionError("Local dataset access denied")
        return original(path,*args,**kwargs)
    with patch.object(Path,"open",deny),patch("ui.bi_view.superset_available",return_value=False):
        ui=AppTest.from_file(str(FRONTEND/"app.py")).run(timeout=40)
        assert not ui.exception and ui.metric[0].value=="111"
        assert ui.selectbox(key="selected_batch_id").value=="batch_202612_02_real"
        ui.selectbox(key="selected_batch_id").select("batch_202611_01_real").run(timeout=40)
        assert not ui.exception and ui.metric[0].value=="698"
