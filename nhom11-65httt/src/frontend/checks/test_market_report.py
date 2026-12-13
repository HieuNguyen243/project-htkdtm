"""Focused regression checks for aggregate accuracy, API failures and report UI."""
from copy import deepcopy
import io
import json
from pathlib import Path
import sys
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

import pytest

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))

from providers.market_report import REPORT_SECTIONS, ReportError, build_report_context, generate_market_commentary, report_fingerprint
from providers.supabase_provider import SupabaseProvider


@pytest.fixture
def rows():
    return [
        {"listing_id": "a", "district": "Cầu Giấy", "source_name": "s1", "price_basis": "room",
         "room_type": "room", "rent_vnd_month": 2_000_000, "area_m2": 20,
         "collected_at": "2026-11-29T11:00:00+07:00", "description_clean": "PRIVATE TEXT",
         "fees": {"water": {"status": "free"}}, "quality_flags": ["POSSIBLE_DUPLICATE"]},
        {"listing_id": "b", "district": "Cầu Giấy", "source_name": "s1", "price_basis": "room",
         "room_type": "room", "rent_vnd_month": 4_000_000, "area_m2": 30},
        {"listing_id": "c", "district": "Đống Đa", "source_name": "s2", "price_basis": "person",
         "room_type": "shared_place", "rent_vnd_month": 500_000, "area_m2": None},
        {"listing_id": "d", "district": "Đống Đa", "source_name": "s2", "price_basis": "room",
         "room_type": "room", "rent_vnd_month": float("nan"), "area_m2": float("inf")},
    ]


@pytest.fixture
def context(rows):
    return build_report_context(rows, "Thị trường", {"district": "Tất cả"}, "CSV")


@pytest.fixture
def result():
    return {"summary": "Tóm tắt thử nghiệm", **{key: ["Nhận định có dẫn chứng [overall_prices]."] for key in REPORT_SECTIONS}}


def response_for(result, reason="STOP"):
    body = {"candidates": [{"finishReason": reason, "content": {"parts": [{"text": json.dumps(result)}]}}]}
    response = MagicMock()
    response.__enter__.return_value.read.return_value = json.dumps(body).encode()
    return response


def test_prices_have_correct_units_and_denominators(context):
    room, person = context["overall_prices"]
    assert room["valid_price_count"] == 2
    assert room["median_rent_vnd"] == 3_000_000
    assert room["p25_rent_vnd"] == 2_500_000
    assert room["budget_coverage"][1] == {"budget_vnd": 3_000_000, "count": 1, "denominator": 2, "percent": 50}
    assert person["median_rent_vnd"] == 500_000
    assert context["quality"]["missing_price_count"] == 1
    assert context["quality"]["missing_fees_count"] == 3
    assert context["quality"]["possible_duplicate_count"] == 1
    assert context["area"]["valid_count"] == 2
    assert "PRIVATE TEXT" not in json.dumps(context)
    json.dumps(context, allow_nan=False)


def test_empty_data_is_unknown_not_zero():
    context = build_report_context([], "Market", {}, "CSV")
    assert context["overall_prices"][0]["median_rent_vnd"] is None
    assert context["overall_prices"][0]["budget_coverage"][0]["percent"] is None
    assert context["collection_period"]["from"] is None


def test_cache_changes_with_data_scope_model_and_report(context):
    original = report_fingerprint(context, "model-a")
    assert original != report_fingerprint(context, "model-b")
    for key, value in (("sample_size", 99), ("filters", {"district": "Cầu Giấy"}), ("report", "Chất lượng")):
        other = deepcopy(context)
        other[key] = value
        assert original != report_fingerprint(other, "model-a")


def test_gemini_transport_uses_header_key_and_aggregate_only(context, result):
    with patch("providers.market_report.urlopen", return_value=response_for(result)) as call:
        assert generate_market_commentary(context, "TEST-SECRET", "gemini-test") == result
    request = call.call_args.args[0]
    payload = json.loads(request.data)
    assert "TEST-SECRET" not in request.full_url
    assert request.get_header("X-goog-api-key") == "TEST-SECRET"
    assert payload["generationConfig"]["responseMimeType"] == "application/json"
    assert "PRIVATE TEXT" not in request.data.decode()
    assert call.call_args.kwargs["timeout"] == 45


@pytest.mark.parametrize("status", [400, 401, 403, 404, 429, 503])
def test_api_errors_do_not_leak_secrets(context, status):
    error = HTTPError("https://example.invalid/?key=SECRET", status, "SECRET BODY", {}, io.BytesIO(b"SECRET"))
    with patch("providers.market_report.urlopen", side_effect=error):
        with pytest.raises(ReportError) as captured:
            generate_market_commentary(context, "SECRET", "gemini-test")
    assert "SECRET" not in str(captured.value)


def test_timeout_and_bad_model_are_actionable(context):
    with patch("providers.market_report.urlopen", side_effect=URLError("SECRET")):
        with pytest.raises(ReportError, match="kết nối"):
            generate_market_commentary(context, "SECRET", "gemini-test")
    with pytest.raises(ReportError, match="mô hình"):
        generate_market_commentary(context, "SECRET", "../../invalid")


@pytest.mark.parametrize("reason,result", [("MAX_TOKENS", {}), ("STOP", {"summary": "Incomplete"})])
def test_incomplete_generation_is_not_saved(context, reason, result):
    with patch("providers.market_report.urlopen", return_value=response_for(result, reason)):
        with pytest.raises(ReportError, match="đầy đủ"):
            generate_market_commentary(context, "KEY", "gemini-test")


def test_portal_tabs_and_generation_cache(rows, result):
    from streamlit.testing.v1 import AppTest
    provider = SupabaseProvider.from_records(rows)
    with patch("providers.batch_provider.BatchProvider", return_value=provider), \
         patch("ui.bi_view.superset_available", return_value=False), \
         patch("ui.bi_view.generate_market_commentary", return_value=result) as generate, \
         patch("providers.ai_service.MarketAiService._get_live_bundle", side_effect=AssertionError("Unexpected ML training")):
        app = AppTest.from_file(str(FRONTEND / "app.py")).run(timeout=20)
        assert not app.exception
        assert [t.label for t in app.tabs] == ["Báo cáo & nhận định AI", "Dữ liệu thu thập"]
        assert app.button(key="generate_market_report").disabled
        generate.assert_not_called()
        app.text_input(key="global_gemini_key").set_value("TEST-KEY").run()
        app.button(key="generate_market_report").click().run()
        assert not app.exception
        assert generate.call_count == 1
        assert "Tóm tắt thử nghiệm" in [m.value for m in app.markdown]
        app.run()
        assert generate.call_count == 1
        app.selectbox(key="report_basis").select("person").run()
        assert "Tóm tắt thử nghiệm" not in [m.value for m in app.markdown]
        app.selectbox(key="report_basis").select("room").run()
        assert "Tóm tắt thử nghiệm" in [m.value for m in app.markdown]
        assert generate.call_count == 1
        app.text_input(key="global_superset_url").set_value("not-a-url").run()
        assert not app.exception
        assert any("chưa hợp lệ" in warning.value for warning in app.warning)
        assert app.button(key="generate_market_report")


def test_online_superset_requires_scoped_embed_without_custom_charts(rows):
    from streamlit.testing.v1 import AppTest
    provider = SupabaseProvider.from_records(rows)
    with patch("providers.batch_provider.BatchProvider", return_value=provider), \
         patch("ui.bi_view.superset_available", return_value=True), \
         patch("ui.bi_view.components.iframe") as iframe:
        app = AppTest.from_file(str(FRONTEND / "app.py")).run(timeout=20)
        assert not app.exception
        assert iframe.call_count == 0
        assert any("đúng đợt" in item.value for item in app.info)
        assert not app.get("vega_lite_chart")
