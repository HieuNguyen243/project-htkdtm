"""Superset filter semantics, permission boundaries and automatic AI transitions."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from unittest.mock import MagicMock, patch

import pytest

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))

from providers.market_report import REPORT_SECTIONS, ReportError, build_report_context
from providers.supabase_provider import SupabaseProvider
from providers.superset_sync import MAX_ROWS, SupersetSyncClient, SyncError, effective_mask, event_signature, query_for_mask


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


def test_query_preserves_dashboard_base_filters_and_multiple_values(bundle, mask):
    payload, labels = query_for_mask(bundle, mask, bundle["columns"])
    assert payload["datasource"] == {"id": 9, "type": "table"}
    filters = payload["queries"][0]["filters"]
    assert filters[0] == {"col": "data_origin", "op": "IN", "val": ["real"]}
    assert filters[1] == {"col": "price_basis", "op": "IN", "val": ["room"]}
    assert filters[2]["val"] == ["Cầu Giấy", "Đống Đa"]
    assert labels["Khu vực"] == [filters[2]]


def test_clear_keeps_only_dashboard_default_predicates(bundle):
    payload, labels = query_for_mask(bundle, {}, bundle["columns"])
    assert len(payload["queries"][0]["filters"]) == 2
    assert labels == {}


def test_inverse_selection_is_preserved_and_labelled_as_exclusion(bundle, mask):
    from ui.bi_view import _superset_scope_text
    mask["NATIVE_FILTER-region"]["extraFormData"]["filters"][0]["op"] = "NOT IN"
    payload, labels = query_for_mask(bundle, mask, bundle["columns"])
    assert payload["queries"][0]["filters"][-1]["op"] == "NOT IN"
    assert "không gồm Cầu Giấy, Đống Đa" in _superset_scope_text(labels)[0]


def test_ui_labels_do_not_change_applied_scope_signature(mask):
    changed = deepcopy(mask)
    changed["NATIVE_FILTER-region"]["filterState"]["label"] = "Other display label"
    changed["nativeFiltersChanged"] = False
    assert event_signature(mask) == event_signature(changed)
    assert effective_mask({}) == {}


def test_prepare_uses_real_dashboard_metadata_and_caches_scoped_token(bundle):
    client = SupersetSyncClient("http://localhost:8089")
    form = deepcopy(bundle["anchor_form"])
    form.update(datasource="9__table", viz_type="big_number_total",
                metric={"sqlExpression": "COUNT(DISTINCT listing_id)"})
    responses = {
        "/dashboard/phongtro-market": {"result": {"id": 1, "json_metadata": json.dumps({"native_filter_configuration": bundle["native_filters"]})}},
        "/dashboard/phongtro-market/embedded": {"result": {"uuid": "uuid"}},
        "/dashboard/phongtro-market/charts": {"result": [{"id": 10, "params": json.dumps(form)}]},
        "/dataset/9": {"result": {"table_name": "vw_market_price", "schema": "analytics",
                                     "columns": [{"column_name": c} for c in bundle["columns"]] + [{"column_name": "private_description"}]}},
        "/security/guest_token/": {"token": "SCOPED-GUEST-TOKEN"},
    }
    with patch.object(client, "authenticate"), patch.object(client, "_request", side_effect=lambda method, path, **kwargs: responses[path]) as request:
        prepared = client.prepare("phongtro-market")
        assert prepared["dataset_id"] == 9
        assert prepared["anchor_id"] == 10
        assert "private_description" not in prepared["columns"]
        assert prepared["guest_token"] == "SCOPED-GUEST-TOKEN"
        token_args = request.call_args.kwargs["json"]
        assert token_args["resources"] == [{"type": "dashboard", "id": "uuid"}]
        calls = request.call_count
        assert client.prepare("phongtro-market") is prepared
        assert request.call_count == calls
        client.refresh("phongtro-market")
        client.prepare("phongtro-market")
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


@pytest.mark.parametrize("mutation", ["sql", "unknown", "scope", "cross_filter", "wrong_column", "invalid_value"])
def test_unsupported_filter_semantics_stop_instead_of_falling_back(bundle, mask, mutation):
    if mutation == "sql":
        mask["NATIVE_FILTER-region"]["extraFormData"]["where"] = "1=1"
    elif mutation == "unknown":
        bundle["native_filters"][0]["filterType"] = "filter_range"
    elif mutation == "scope":
        bundle["native_filters"][0]["scope"]["excluded"] = [10]
    elif mutation == "cross_filter":
        mask["77"] = mask.pop("NATIVE_FILTER-region")
    elif mutation == "wrong_column":
        mask["NATIVE_FILTER-region"]["extraFormData"]["filters"][0]["col"] = "secret"
    else:
        mask["NATIVE_FILTER-region"]["extraFormData"]["filters"][0]["val"] = {"malformed": True}
    with pytest.raises(SyncError):
        query_for_mask(bundle, mask, bundle["columns"])


def test_filtered_records_use_guest_identity_not_service_account(bundle, mask, record):
    client = SupersetSyncClient("http://localhost:8089")
    client.session.headers["Authorization"] = "Bearer SERVICE-SECRET"
    guest = MagicMock()
    guest.headers = {}
    guest.get.return_value.status_code = 200
    guest.get.return_value.json.return_value = {"result": "GUEST-CSRF"}
    guest.post.return_value.status_code = 200
    guest.post.return_value.json.return_value = {"result": [{"data": [record]}]}
    with patch("providers.superset_sync.requests.Session", return_value=guest):
        context = client.filtered_context(bundle, mask, "Report")
    assert guest.headers == {"X-GuestToken": "SCOPED-GUEST-TOKEN", "X-CSRFToken": "GUEST-CSRF"}
    assert "SERVICE-SECRET" not in json.dumps(guest.post.call_args.kwargs)
    assert context["sample_size"] == 1
    assert context["overall_prices"][0]["median_rent_vnd"] == 7_000_000
    assert context["quality"]["missing_fees_count"] is None
    assert context["quality"]["missing_posted_date_count"] is None
    assert context["collection_period"]["from"] is not None
    assert context["scope_origin"] == "superset"
    assert context["source"] == "Superset · analytics.vw_market_price"


@pytest.mark.parametrize("case", ["error", "truncated"])
def test_incomplete_superset_data_never_becomes_ai_context(bundle, mask, record, case):
    guest = MagicMock()
    guest.headers = {}
    guest.get.return_value.status_code = 403
    guest.post.return_value.status_code = 200 if case == "truncated" else 403
    guest.post.return_value.json.return_value = {"result": [{"data": [record] * MAX_ROWS}]}
    with patch("providers.superset_sync.requests.Session", return_value=guest):
        with pytest.raises(SyncError):
            SupersetSyncClient("http://localhost:8089").filtered_context(bundle, mask, "Report")


def test_empty_filtered_result_is_a_valid_zero_sample(bundle, mask):
    guest = MagicMock()
    guest.headers = {}
    guest.get.return_value.status_code = 403
    guest.post.return_value.status_code = 200
    guest.post.return_value.json.return_value = {"result": [{"data": []}]}
    with patch("providers.superset_sync.requests.Session", return_value=guest):
        context = SupersetSyncClient("http://localhost:8089").filtered_context(bundle, mask, "Report")
    assert context["sample_size"] == 0
    assert context["overall_prices"][0]["median_rent_vnd"] is None


def test_embed_setup_error_keeps_manual_view_available(record):
    from streamlit.testing.v1 import AppTest
    provider = SupabaseProvider.from_records([record])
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


def test_first_visit_manual_then_auto_then_clear_without_duplicate_calls(bundle, mask, record):
    from streamlit.testing.v1 import AppTest
    provider = SupabaseProvider.from_records([record])
    client = MagicMock()
    client.prepare.return_value = bundle
    event = {"type": "filters_changed", "slug": "phongtro-market", "instance": "1", "revision": 1, "data_mask": mask}
    context = build_report_context([record], "Report", {"Khu vực": mask["NATIVE_FILTER-region"]["extraFormData"]["filters"]}, "Superset")
    context["scope_origin"] = "superset"
    client.filtered_context.return_value = context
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
        assert generate.call_count == 1
        assert client.filtered_context.call_count == 1
        assert "report_district" not in [select.key for select in app.selectbox]
        assert any("Đang đồng bộ" in x.value for x in app.success)
        assert generate.call_args.args[0]["source"] == "Superset"
        app.run()
        assert generate.call_count == 1
        assert client.filtered_context.call_count == 1
        # Clearing native filters must stay automatic and use the dashboard's
        # full default population, not restore the previous manual controls.
        cleared = deepcopy(context)
        cleared["filters"] = {}
        client.filtered_context.return_value = cleared
        bridge.return_value = {**event, "revision": 2, "data_mask": {}}
        app.run()
        assert not app.exception
        assert generate.call_count == 2
        assert "report_district" not in [select.key for select in app.selectbox]
        # A failed new scope must not display the previous report or loop APIs.
        client.filtered_context.side_effect = SyncError("Lỗi truy vấn Superset thử nghiệm")
        other = deepcopy(mask)
        other["NATIVE_FILTER-region"]["extraFormData"]["filters"][0]["val"] = ["Thanh Xuân"]
        bridge.return_value = {**event, "revision": 3, "data_mask": other}
        app.run()
        assert not app.exception
        assert any("Lỗi truy vấn" in x.value for x in app.error)
        assert "Nhận định đúng dữ liệu Superset" not in [x.value for x in app.markdown]
        assert generate.call_count == 2
        queries = client.filtered_context.call_count
        app.run()
        assert client.filtered_context.call_count == queries


def test_auto_waits_for_api_key_and_does_not_retry_failures_on_rerender(bundle, mask, record):
    from streamlit.testing.v1 import AppTest
    provider = SupabaseProvider.from_records([record])
    client = MagicMock()
    client.prepare.return_value = bundle
    client.filtered_context.return_value = build_report_context([record], "Report", {}, "Superset")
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
        assert generate.call_count == 1
        assert any("Hết hạn mức" in x.value for x in app.error)
        app.run()
        assert generate.call_count == 1
        app.button(key="generate_market_report").click().run()
        assert generate.call_count == 2
