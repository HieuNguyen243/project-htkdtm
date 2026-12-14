"""Superset embedding metadata, guest token boundaries and independent AI filters."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from unittest.mock import MagicMock, patch

import pytest

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from providers.market_report import REPORT_SECTIONS, ReportError, build_report_context
from providers.batch_provider import BatchProvider
from providers.superset_sync import SupersetSyncClient, SyncError
from database_fixtures import superset_dashboard_responses


@pytest.fixture
def bundle():
    return {"slug": "phongtro-market", "dashboard_id": 1, "embedded_id": "uuid", "anchor_id": 10,
            "dataset_id": 9, "guest_token": "SCOPED-GUEST-TOKEN", "unfiltered_charts": [],
            "columns": ["listing_id", "district", "room_type", "source_name", "price_basis", "rent_vnd_month", "area_m2", "collected_at"],
            "anchor_form": {"time_range": "No filter", "adhoc_filters": [
                {"expressionType": "SIMPLE", "clause": "WHERE", "subject": "data_origin", "operator": "IN", "comparator": ["real"]},
                {"expressionType": "SIMPLE", "clause": "WHERE", "subject": "price_basis", "operator": "IN", "comparator": ["room"]}]},
            "native_filters": [{"id": "NATIVE_FILTER-region", "name": "Khu vực", "filterType": "filter_select",
                                "targets": [{"datasetId": 9, "column": {"name": "district"}}],
                                "scope": {"rootPath": ["ROOT_ID"], "excluded": []}, "defaultDataMask": {}}]}

@pytest.fixture
def mask():
    return {"NATIVE_FILTER-region": {"extraFormData": {"filters": [{"col": "district", "op": "IN", "val": ["Cầu Giấy", "Đống Đa"]}]},
                                     "filterState": {"label": "Display text"}}, "nativeFiltersChanged": True}

@pytest.fixture
def record():
    return {"listing_id": "server-record", "district": "Cầu Giấy", "source_name": "superset-only", "price_basis": "room",
            "room_type": "room", "rent_vnd_month": 7_000_000, "area_m2": 35, "collected_at": 1795903200000}

def test_prepare_uses_real_dashboard_metadata_and_caches_scoped_token(bundle):
    client = SupersetSyncClient("http://localhost:8089")
    responses = superset_dashboard_responses()
    responses["/security/guest_token/"] = {"token": "SCOPED-GUEST-TOKEN"}
    responses["/dataset/9"]["result"]["columns"].append({"column_name": "private_description"})
    with patch.object(client, "authenticate"), patch.object(client, "_request", side_effect=lambda method, path, **kwargs: responses[path]) as request:
        prepared = client.prepare("phongtro-market", "batch_2")
        assert prepared["dataset_id"] == 9
        assert prepared["anchor_id"] == 109
        assert "private_description" not in prepared["columns"]
        assert prepared["guest_token"] == "SCOPED-GUEST-TOKEN"
        token_args = request.call_args.kwargs["json"]
        assert token_args["resources"] == [{"type": "dashboard", "id": "dashboard-uuid"}]
        calls = request.call_count
        assert client.prepare("phongtro-market", "batch_2") is prepared
        assert request.call_count == calls
        client.refresh("phongtro-market", "batch_2")
        client.prepare("phongtro-market", "batch_2")
        assert request.call_count > calls

def test_component_sends_only_guest_token_and_public_embed_config(bundle):
    from components.superset_bridge import render_superset_bridge
    with patch("components.superset_bridge._component") as component:
        render_superset_bridge("http://localhost:8089", bundle, "1")
    args = component.call_args.kwargs
    assert args["guest_token"] == "SCOPED-GUEST-TOKEN"
    assert "anchor_form" not in args
    assert "password" not in args
    assert "access_token" not in args


@pytest.mark.parametrize("case", ["missing_section", "missing_audit", "missing_anchor", "wrong_view", "person_price", "fixed_batch"])
def test_incomplete_or_wrong_scope_dashboard_cannot_issue_guest_token(case):
    responses = superset_dashboard_responses()
    charts = responses["/dashboard/phongtro-market/charts"]["result"]
    if case == "missing_section":
        charts.pop(1)
    elif case == "missing_audit":
        charts.pop(3)
    elif case == "wrong_view":
        responses["/dataset/12"]["result"]["table_name"] = "unscoped_audit"
    else:
        index = 2 if case == "missing_anchor" else 1
        form = json.loads(charts[index]["params"])
        if case == "missing_anchor":
            form["metric"]["sqlExpression"] = "SUM(missing_price)"
        elif case == "person_price":
            form["adhoc_filters"][1]["comparator"] = ["person"]
        else:
            form["adhoc_filters"].append({"expressionType": "SIMPLE", "clause": "WHERE", "subject": "batch_id",
                                           "operator": "IN", "comparator": ["batch_1"]})
        charts[index]["params"] = json.dumps(form)
    client = SupersetSyncClient("http://localhost:8089")
    with patch.object(client, "authenticate"), \
         patch.object(client, "_request", side_effect=lambda method, path, **kwargs: responses[path]) as request:
        with pytest.raises(SyncError):
            client.prepare("phongtro-market", "batch_2")
    assert not client._bundles
    assert all(call.args[1] != "/security/guest_token/" for call in request.call_args_list)


@pytest.mark.parametrize("missing", ["batch_id", "district"])
def test_missing_dataset_columns_prevent_guest_token_creation(bundle, missing):
    client = SupersetSyncClient("http://localhost:8089")
    columns = set(bundle["columns"]) | {"batch_id"}
    columns.remove(missing)
    responses = superset_dashboard_responses()
    responses["/dataset/9"]["result"]["columns"] = [{"column_name": c} for c in columns]
    with patch.object(client, "authenticate"), \
         patch.object(client, "_request", side_effect=lambda method, path, **kwargs: responses[path]) as request:
        with pytest.raises(SyncError):
            client.prepare("phongtro-market", "batch_2")
    assert all(call.args[1] != "/security/guest_token/" for call in request.call_args_list)

def test_embed_setup_error_keeps_manual_view_available(record):
    from streamlit.testing.v1 import AppTest
    provider = BatchProvider.from_records([record])
    client = MagicMock()
    client.prepare.side_effect = SyncError("Chưa bật Embed")
    with patch("providers.batch_provider.BatchProvider", return_value=provider), \
         patch("ui.bi_view.superset_available", return_value=True), \
         patch("ui.bi_view.sync_configured", return_value=True), \
         patch("ui.bi_view.SupersetSyncClient", return_value=client), \
         patch("ui.bi_view.components.iframe") as iframe:
        app = AppTest.from_file(str(FRONTEND / "app.py")).run(timeout=20)
        assert not app.exception
        assert any("Chưa bật Embed" in x.value for x in app.warning)
        assert app.selectbox(key="report_district")
        assert iframe.call_count == 0

def test_filter_events_never_trigger_ai_queries(bundle, mask, record):
    from streamlit.testing.v1 import AppTest
    provider = BatchProvider.from_records([record])
    client = MagicMock()
    client.prepare.return_value = bundle
    event = {"type": "filters_changed", "slug": "phongtro-market", "instance": "1", "revision": 1, "data_mask": mask}
    generated = {"summary": "Nhận định đúng dữ liệu Superset", **{k: ["Số liệu đối chiếu."] for k in REPORT_SECTIONS}}
    with patch("providers.batch_provider.BatchProvider", return_value=provider), \
         patch("ui.bi_view.superset_available", return_value=True), \
         patch("ui.bi_view.sync_configured", return_value=True), \
         patch("ui.bi_view.SupersetSyncClient", return_value=client), \
         patch("ui.bi_view.render_superset_bridge", return_value=None) as bridge, \
         patch("ui.bi_view.generate_market_commentary", return_value=generated) as generate:
        app = AppTest.from_file(str(FRONTEND / "app.py")).run(timeout=20)
        assert not app.exception
        app.text_input(key="global_gemini_key").set_value("TEST-KEY").run()
        assert app.selectbox(key="report_district")
        generate.assert_not_called()
        bridge.return_value = event
        app.run()
        assert not app.exception
        generate.assert_not_called()
        assert app.selectbox(key="report_district")
        app.button(key="generate_market_report").click().run()
        assert generate.call_count == 1
        bridge.return_value = {**event, "revision": 2, "data_mask": {}}
        app.run()
        assert generate.call_count == 1
        assert app.selectbox(key="report_district")

def test_generation_requires_click_and_failure_does_not_retry_on_rerender(bundle, mask, record):
    from streamlit.testing.v1 import AppTest
    provider = BatchProvider.from_records([record])
    client = MagicMock()
    client.prepare.return_value = bundle
    event = {"type": "filters_changed", "slug": "phongtro-market", "instance": "1", "data_mask": mask}
    with patch("providers.batch_provider.BatchProvider", return_value=provider), \
         patch("ui.bi_view.superset_available", return_value=True), \
         patch("ui.bi_view.sync_configured", return_value=True), \
         patch("ui.bi_view.SupersetSyncClient", return_value=client), \
         patch("ui.bi_view.render_superset_bridge", return_value=event), \
         patch("ui.bi_view.generate_market_commentary", side_effect=ReportError("Hết hạn mức thử nghiệm")) as generate:
        app = AppTest.from_file(str(FRONTEND / "app.py")).run(timeout=20)
        assert not app.exception
        generate.assert_not_called()
        app.text_input(key="global_gemini_key").set_value("TEST-KEY").run()
        generate.assert_not_called()
        app.button(key="generate_market_report").click().run()
        assert generate.call_count == 1
        assert any("Hết hạn mức" in x.value for x in app.error)
        app.run()
        assert generate.call_count == 1
        app.button(key="generate_market_report").click().run()
        assert generate.call_count == 2
