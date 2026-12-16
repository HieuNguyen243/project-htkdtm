"""Persistent CSV retrieval, corpus versioning and Gemini/UI integration."""
import csv
import hashlib
import json
import os
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

from ai.csv_vector_store import CsvVectorStore, IndexUnavailable, load_chunks
from providers.csv_chat_service import (
    CsvChatService,
    SYSTEM_PROMPT,
    _build_history,
    _build_payload,
    _build_context,
    _fallback_answer,
)

class Encoder:
    def __init__(self):
        self.calls = []

    def encode(self, texts):
        self.calls.extend(texts)
        result = []
        for text in texts:
            digest = hashlib.sha256(text.encode()).digest()
            vector = np.frombuffer(digest, dtype=np.uint8).astype(float) - 128
            result.append(vector / np.linalg.norm(vector))
        return np.array(result)


@pytest.fixture
def corpus(tmp_path):
    batches = []
    for number in (1, 2):
        directory = tmp_path / f"batch{number}"
        directory.mkdir()
        fields = ["listing_id", "title", "description_clean", "source_url", "rent_vnd_month"]
        path = directory / "listings.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fields)
            writer.writeheader()
            for i in range(6):
                writer.writerow({"listing_id": f"source:{i}", "title": f"Phòng {i}, đợt {number}",
                                 "description_clean": "Dòng một\nDòng hai, có dấu", "rent_vnd_month": "03000000",
                                 "source_url": f"https://example.test/{i}"})
        info = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "row_count": 6}
        manifest = {"batch_id": f"batch{number}", "data_origin": "real", "dataset_version": f"version{number}",
                    "files": {"listings.csv": info}}
        (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        batches.append({"id": f"batch{number}", "directory": f"batch{number}", "sequence": number,
                        "label": f"Đợt {number}", "status": "ready", "data_origin": "real"})
    (tmp_path / "catalog.json").write_text(json.dumps({"batches": batches}), encoding="utf-8")
    return tmp_path


def test_rows_are_chunks_without_header_and_preserve_strings_and_multiline(corpus):
    chunks = load_chunks(corpus)
    assert len(chunks) == 12 and len({c["id"] for c in chunks}) == 12
    assert {c["metadata"]["batch_id"] for c in chunks} == {"batch1", "batch2"}
    assert all(c["metadata"]["listing_id"] != "listing_id" for c in chunks)
    assert "03000000" in chunks[0]["document"]
    assert "Dòng một\nDòng hai, có dấu" in chunks[0]["document"]


def test_persistence_cosine_top_eight_and_idempotent_build(corpus, tmp_path):
    encoder = Encoder()
    path = tmp_path / "chroma"
    store = CsvVectorStore(root=corpus, path=path, encoder=encoder)
    built = store.build()
    assert built["count"] == 12 and len(encoder.calls) == 12
    assert store.build() == built and len(encoder.calls) == 12
    # A separate adapter reopens the persisted collection.
    reopened = CsvVectorStore(root=corpus, path=path, encoder=encoder)
    query = "phòng có thông tin giá thuê"
    found = reopened.search(query)
    assert len(found["sources"]) == 8
    chunks = load_chunks(corpus)
    vectors = Encoder().encode([c["document"] for c in chunks])
    reference = vectors @ Encoder().encode([query])[0]
    order = np.argsort(-reference)[:8]
    assert [s["chunk_id"] for s in found["sources"]] == [chunks[i]["id"] for i in order]
    assert np.allclose([s["similarity"] for s in found["sources"]], reference[order], atol=1e-5)


def test_corpus_or_model_change_rejects_old_index(corpus, tmp_path):
    path = tmp_path / "chroma"
    store = CsvVectorStore(root=corpus, path=path, encoder=Encoder())
    store.build()
    changed = CsvVectorStore(root=corpus, path=path, encoder=Encoder(), revision="changed-model-version")
    with pytest.raises(IndexUnavailable):
        changed.search("phòng trọ")
    catalog = corpus / "catalog.json"
    data = json.loads(catalog.read_text())
    data["batches"] = data["batches"][:1]
    catalog.write_text(json.dumps(data))
    with pytest.raises(IndexUnavailable):
        store.search("phòng trọ")
    assert store.build()["count"] == 6
    assert {s["batch_id"] for s in store.search("phòng trọ")["sources"]} == {"batch1"}


def test_failed_build_can_resume_without_serving_partial_index(corpus, tmp_path):
    store = CsvVectorStore(root=corpus, path=tmp_path / "chroma", encoder=Encoder())
    with patch.object(store, "_encode", side_effect=RuntimeError("encoding failed")):
        with pytest.raises(RuntimeError):
            store.build()
    with pytest.raises(IndexUnavailable):
        store.search("phòng")
    assert store.build()["count"] == 12
    assert len(store.search("phòng")["sources"]) == 8


def test_prompt_uses_top_eight_from_both_batches_and_same_gemini_model(corpus, tmp_path):
    store = CsvVectorStore(root=corpus, path=tmp_path / "chroma", encoder=Encoder())
    store.build()
    service = CsvChatService(store)
    with patch("providers.csv_chat_service.generate_with_gemini", return_value=("Trả lời [1]", None)) as generate:
        response = service.ask_rag_assistant("phòng trọ", gemini_api_key="test-key", gemini_model="shared-model",
                                             ui_context={"batch_id": "batch2", "batch_label": "Đợt 2"},
                                             history=[{"role": "assistant", "content": "Lịch sử"}])
    assert response["status"] == "success" and response["engine"] == "Gemini"
    payload = json.loads(generate.call_args.args[0])
    assert len(payload["retrieved_rows"]) == 8
    assert {r["batch_id"] for r in payload["retrieved_rows"]} == {"batch1", "batch2"}
    assert [r["citation"] for r in payload["retrieved_rows"]] == list(range(1, 9))
    assert generate.call_args.kwargs["model_name"] == "shared-model"
    assert generate.call_args.kwargs["system_instruction"] == SYSTEM_PROMPT
    assert payload["history"][0]["content"] == "Lịch sử"


def test_failure_preserves_retrieved_sources_without_claiming_success(corpus, tmp_path):
    store = CsvVectorStore(root=corpus, path=tmp_path / "chroma", encoder=Encoder())
    store.build()
    with patch("providers.csv_chat_service.generate_with_gemini", return_value=(None, "timeout")):
        response = CsvChatService(store).ask_rag_assistant("phòng", gemini_api_key="test-key")
    assert response["status"] == "unavailable" and response["engine"] is None
    assert len(response["context"]["representative_listings"]) == 8


def test_portal_uses_same_model_for_report_and_csv_chat_and_keeps_history(corpus, tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from providers.market_report import REPORT_SECTIONS

    monkeypatch.setenv("PORTAL_DATA_SOURCE", "csv")
    store = CsvVectorStore(root=corpus, path=tmp_path / "chroma", encoder=Encoder())
    store.build()
    report = {"summary": "Nhận định thử", **{key: ["Kết quả thử."] for key in REPORT_SECTIONS}}
    app_file = Path(__file__).resolve().parents[1] / "app.py"
    with patch("ui.bi_view.superset_available", return_value=False), \
         patch("providers.csv_chat_service._store", return_value=store), \
         patch("providers.csv_chat_service.generate_with_gemini", return_value=("Tin phù hợp [1]", None)) as chat, \
         patch("ui.bi_view.generate_market_commentary", return_value=report) as commentary:
        app = AppTest.from_file(str(app_file)).run(timeout=30)
        app.text_input(key="global_gemini_key").set_value("test-key").run()
        app.text_input(key="global_gemini_model").set_value("shared-model").run()
        app.button(key="generate_market_report").click().run()
        app.chat_input[0].set_value("Tìm phòng trọ").run()
        assert not app.exception
        assert chat.call_args.kwargs["model_name"] == commentary.call_args.args[2] == "shared-model"
        context = app.session_state["rag_messages"][-1]["context"]
        assert len(context["representative_listings"]) == 8
        assert {r["batch_id"] for r in context["representative_listings"]} == {"batch1", "batch2"}
        assert any("Độ tương đồng cosine" in frame.value.columns for frame in app.dataframe)
        app.selectbox(key="selected_batch_id").select("batch_202611_01_real").run()
        assert not app.exception
        assert app.session_state["rag_messages"][-1]["content"] == "Tin phù hợp [1]"
        app.chat_input[0].set_value("Tin nào có chỗ để xe?").run()
        assert not app.exception and chat.call_count == 2
        payload = json.loads(chat.call_args.args[0])
        assert payload["history"] and len(payload["retrieved_rows"]) == 8
        # A server model change updates existing sessions, while manual edits persist
        # across ordinary reruns with the same server configuration.
        monkeypatch.setenv("GEMINI_MODEL", "new-server-model")
        app.run()
        assert app.text_input(key="global_gemini_model").value == "new-server-model"
        app.text_input(key="global_gemini_model").set_value("session-model").run()
        app.run()
        assert app.text_input(key="global_gemini_model").value == "session-model"
        app.button(key="rag_reset").click().run()
        assert len(app.session_state["rag_messages"]) == 1


@pytest.mark.skipif(os.getenv("RUN_CHATBOT_LOCAL_INTEGRATION") != "1", reason="Opt-in local embedding model")
def test_real_local_model_and_existing_corpus():
    from ai.csv_vector_store import DEFAULT_ROOT

    store = CsvVectorStore()
    found = store.search("Tìm phòng trọ có ban công ở Cầu Giấy")
    assert found["indexed_count"] == 782 and len(found["sources"]) == 8
    chunks = load_chunks(DEFAULT_ROOT)
    assert {c["metadata"]["batch_id"] for c in chunks} == {"batch_202611_01_real", "batch_202612_02_real"}
    assert all(-1 <= row["similarity"] <= 1.00001 for row in found["sources"])
    assert all(row["document"] for row in found["sources"])
    # Compare real Chroma ranking with exhaustive cosine on the persisted vectors.
    collection = store._client().get_collection(found["collection"], embedding_function=None)
    saved = collection.get(include=["embeddings"])
    matrix = np.array(saved["embeddings"])
    query = store._encode(["Tìm phòng trọ có ban công ở Cầu Giấy"])[0]
    scores = matrix @ query / (np.linalg.norm(matrix, axis=1) * np.linalg.norm(query))
    expected = np.sort(scores)[-8:][::-1]
    assert np.allclose([row["similarity"] for row in found["sources"]], expected, atol=1e-5)

@pytest.mark.parametrize(
    "question",
    [None, "", "   ", "x" * 2001],
)
def test_search_rejects_invalid_questions_before_loading_index(
    corpus, tmp_path, question
):
    store = CsvVectorStore(
        root=corpus,
        path=tmp_path / "chroma",
        encoder=Encoder(),
    )

    with pytest.raises(ValueError):
        store.search(question)


def test_chat_returns_empty_when_no_relevant_sources_are_found():
    class EmptyStore:
        def search(self, question):
            return {
                "sources": [],
                "indexed_count": 12,
                "collection": "test_collection",
            }

    with patch(
        "providers.csv_chat_service.generate_with_gemini"
    ) as generate:
        response = CsvChatService(EmptyStore()).ask_rag_assistant(
            "Tìm phòng có ban công",
            gemini_api_key="test-key",
        )

    assert response["status"] == "empty"
    assert response["engine"] is None
    assert response["context"]["representative_listings"] == []
    generate.assert_not_called()


def test_chat_handles_index_unavailable_without_calling_gemini():
    class UnavailableStore:
        def search(self, question):
            raise IndexUnavailable("Index chưa sẵn sàng")

    with patch(
        "providers.csv_chat_service.generate_with_gemini"
    ) as generate:
        response = CsvChatService(UnavailableStore()).ask_rag_assistant(
            "Tìm phòng",
            gemini_api_key="test-key",
        )

    assert response["status"] == "unavailable"
    assert response["engine"] is None
    assert response["context"] is None
    assert "Index chưa sẵn sàng" in response["answer"]
    generate.assert_not_called()


def test_chat_filters_history_and_limits_message_content():
    class FakeStore:
        def search(self, question):
            return {
                "sources": [
                    {
                        "chunk_id": "test-1",
                        "document": "Phòng trọ tại Cầu Giấy",
                        "batch_id": "batch1",
                    }
                ],
                "indexed_count": 1,
                "collection": "test_collection",
            }

    history = [
        {"role": "user", "content": "Tin cũ 1"},
        {"role": "assistant", "content": "Tin cũ 2"},
        {"role": "system", "content": "Không đưa vào lịch sử"},
        {"role": "user", "content": "u" * 5000},
        {"role": "assistant", "content": "Trả lời 1"},
        {"role": "user", "content": "Câu hỏi 2"},
        {"role": "assistant", "content": "Trả lời 2"},
        {"role": "system", "content": "Bỏ qua"},
    ]

    with patch(
        "providers.csv_chat_service.generate_with_gemini",
        return_value=("Câu trả lời [1]", None),
    ) as generate:
        response = CsvChatService(FakeStore()).ask_rag_assistant(
            "Tìm phòng",
            gemini_api_key="test-key",
            history=history,
        )

    payload = json.loads(generate.call_args.args[0])

    assert response["status"] == "success"
    assert len(payload["history"]) == 4
    assert all(
        message["role"] in {"user", "assistant"}
        for message in payload["history"]
    )
    assert len(payload["history"][0]["content"]) == 4000

def test_build_history_keeps_only_recent_user_and_assistant_messages():
    history = [
        {"role": "user", "content": "Câu hỏi 1"},
        {"role": "system", "content": "Bỏ qua"},
        {"role": "assistant", "content": "Trả lời 1"},
        {"role": "user", "content": "u" * 5000},
        {"role": "assistant", "content": "Trả lời 2"},
        {"role": "system", "content": "Bỏ qua tiếp"},
        {"role": "user", "content": "Câu hỏi cuối"},
    ]

    result = _build_history(history)

    assert len(result) == 4
    assert all(
        item["role"] in {"user", "assistant"}
        for item in result
    )
    assert len(result[1]["content"]) == 4000
    assert result[-1]["content"] == "Câu hỏi cuối"


def test_build_history_handles_empty_history():
    assert _build_history(None) == []
    assert _build_history([]) == []


def test_build_payload_preserves_question_context_and_sources():
    sources = [
        {"chunk_id": "test-1", "citation": 1},
        {"chunk_id": "test-2", "citation": 2},
    ]

    result = _build_payload(
        "Tìm phòng Cầu Giấy",
        [{"role": "user", "content": "Câu hỏi trước"}],
        {"batch_label": "Đợt tháng 12"},
        sources,
    )

    assert result["question"] == "Tìm phòng Cầu Giấy"
    assert result["viewed_batch"] == "Đợt tháng 12"
    assert result["retrieved_rows"] == sources
    assert result["history"] == [
        {"role": "user", "content": "Câu hỏi trước"}
    ]


def test_build_context_preserves_retrieval_metadata():
    retrieved = {
        "indexed_count": 20,
        "collection": "test_collection",
    }
    sources = [{"chunk_id": "test-1", "citation": 1}]

    result = _build_context(retrieved, sources)

    assert result["intent"] == "csv_retrieval"
    assert result["indexed_count"] == 20
    assert result["collection"] == "test_collection"
    assert result["representative_listings"] == sources
    assert result["retrieval_method"] == "ChromaDB cosine top-8"


def test_fallback_answer_handles_known_errors():
    assert "API Key" in _fallback_answer("missing_api_key")
    assert "thời gian" in _fallback_answer("timeout")
    assert "giới hạn" in _fallback_answer("rate_limited")


def test_fallback_answer_handles_unknown_error():
    assert _fallback_answer("unknown_error") == (
        "Chưa nhận được câu trả lời từ Gemini. Vui lòng thử lại."
    )
def test_chat_returns_unavailable_when_api_key_is_missing():
    class FakeStore:
        def search(self, query):
            return {
                "indexed_count": 1,
                "sources": [
                    {
                        "listing_id": "ROOM001",
                        "title": "Phòng trọ thử nghiệm",
                    }
                ],
                "collection": "test_collection",
            }

    with (
        patch(
            "providers.csv_chat_service.DEFAULT_GEMINI_API_KEY",
            None,
        ),
        patch(
            "providers.csv_chat_service.generate_with_gemini",
            return_value=(None, "missing_api_key"),
        ) as generate,
    ):
        response = CsvChatService(FakeStore()).ask_rag_assistant(
            "Tìm phòng trọ",
            gemini_api_key=None,
        )

    assert generate.call_args.args[1] is None
    assert response["status"] == "unavailable"
    assert response["engine"] is None
    assert "API Key" in response["answer"]
    assert len(response["context"]["representative_listings"]) == 1
def test_chat_returns_unavailable_when_gemini_is_rate_limited():
    class FakeStore:
        def search(self, query):
            return {
                "indexed_count": 1,
                "sources": [
                    {
                        "listing_id": "ROOM002",
                        "title": "Phòng trọ kiểm thử",
                    }
                ],
                "collection": "test_collection",
            }

    with patch(
        "providers.csv_chat_service.generate_with_gemini",
        return_value=(None, "rate_limited"),
    ):
        response = CsvChatService(FakeStore()).ask_rag_assistant(
            "Tìm phòng trọ",
            gemini_api_key="test-key",
        )

    assert response["status"] == "unavailable"
    assert response["engine"] is None
    assert "giới hạn" in response["answer"]
    assert len(response["context"]["representative_listings"]) == 1
def test_chat_handles_empty_gemini_response_without_error():
    class FakeStore:
        def search(self, query):
            return {
                "indexed_count": 1,
                "sources": [
                    {
                        "listing_id": "ROOM003",
                        "title": "Phòng trọ thử nghiệm",
                    }
                ],
                "collection": "test_collection",
            }

    with patch(
        "providers.csv_chat_service.generate_with_gemini",
        return_value=(None, None),
    ):
        response = CsvChatService(FakeStore()).ask_rag_assistant(
            "Tìm phòng trọ",
            gemini_api_key="test-key",
        )

    assert response["answer"].strip()
    assert response["status"] == "unavailable"
    assert response["engine"] is None