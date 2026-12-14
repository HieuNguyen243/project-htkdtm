"""Current Gemini transport and CSV chat UI failure handling."""
import io
import json
from pathlib import Path
import sys
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

import pytest

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(FRONTEND.parent / "backend"))
from ai.gemini_client import generate_with_gemini


@pytest.fixture
def records():
    common = {"title": "Tin phòng trọ", "description_clean": "Phòng tại Cầu Giấy",
              "room_type": "room", "amenities_json": {}, "ward": "", "geo_confidence": "unknown",
              "duplicate_status": "unique", "quality_flags_json": [], "source_name": "test", "price_basis": "room"}
    return [{**common, "listing_id": "test:one", "district": "Cầu Giấy", "rent_vnd_month": 2_000_000, "area_m2": 20},
            {**common, "listing_id": "test:two", "district": "Cầu Giấy", "rent_vnd_month": 4_000_000, "area_m2": 30},
            {**common, "listing_id": "test:three", "district": "Đống Đa", "rent_vnd_month": 5_000_000, "area_m2": 35}]

@pytest.mark.parametrize("status,reason", [(400, "invalid_request"), (401, "invalid_api_key"), (403, "permission_denied"),
                                         (404, "model_unavailable"), (429, "rate_limited"), (503, "service_unavailable")])
def test_http_errors_are_normalized_without_leaking_credentials(status, reason):
    error = HTTPError("https://example.invalid/?key=SECRET", status, "SECRET BODY", {}, io.BytesIO(b"SECRET"))
    with patch("ai.gemini_client.urllib.request.urlopen", side_effect=error):
        answer, code = generate_with_gemini("Question", "SECRET")
    assert answer is None and code == reason
    assert "SECRET" not in code

@pytest.mark.parametrize("error,reason", [(TimeoutError(), "timeout"), (URLError(TimeoutError()), "timeout"),
                                        (URLError("PRIVATE NETWORK"), "network_error")])
def test_network_failures_are_bounded_and_safe(error, reason):
    with patch("ai.gemini_client.urllib.request.urlopen", side_effect=error) as request:
        assert generate_with_gemini("Question", "KEY") == (None, reason)
    assert request.call_count == 1
    assert request.call_args.kwargs["timeout"] == 12.0

def test_truncated_or_empty_api_response_is_not_shown_as_success():
    response = MagicMock()
    response.__enter__.return_value.read.return_value = json.dumps({"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": [{"text": "Incomplete assertion"}]}}]}).encode()
    with patch("ai.gemini_client.urllib.request.urlopen", return_value=response):
        assert generate_with_gemini("Question", "KEY") == (None, "empty_response")

def test_chat_widget_survives_unexpected_backend_exception(records):
    from streamlit.testing.v1 import AppTest
    from providers.batch_provider import BatchProvider
    provider = BatchProvider.from_records(records)
    with patch("providers.batch_provider.BatchProvider", return_value=provider), \
         patch("ui.bi_view.superset_available", return_value=False), \
         patch("providers.csv_chat_service.CsvChatService.ask_rag_assistant", side_effect=RuntimeError("PRIVATE API SECRET")):
        app = AppTest.from_file(str(FRONTEND / "app.py")).run(timeout=20)
        app.chat_input[0].set_value("Giá thuê tại Cầu Giấy?").run()
        assert not app.exception
        messages = app.session_state["rag_messages"]
        assert messages[-1]["content"] == "Tôi chưa xử lý được câu hỏi lúc này. Bạn vui lòng thử lại hoặc diễn đạt ngắn hơn."
        assert "PRIVATE" not in messages[-1]["content"]
        app.button(key="rag_reset").click().run()
        assert len(app.session_state["rag_messages"]) == 1
