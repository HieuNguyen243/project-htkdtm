from ui.rag_chat_view import _build_message_metadata
from ui.rag_chat_view import _build_source_rows
from ui.rag_chat_view import _build_default_chat_message
from ui.rag_chat_view import _get_message_context
from ui.rag_chat_view import _build_source_title
from unittest.mock import patch
from ui.rag_chat_view import _render_source_list
from ui.rag_chat_view import _render_message_metadata
from ui.rag_chat_view import _initialize_chat_history

def test_build_source_rows_with_complete_listing():
    listings = [
        {
            "citation": 1,
            "batch_label": "Đợt 1",
            "listing_id": "ROOM001",
            "title": "Phòng trọ Cầu Giấy",
            "district": "Cầu Giấy",
            "similarity": 0.92,
            "csv_file": "batch_1.csv",
            "csv_record": 10,
            "source_url": "https://example.com/room001",
        }
    ]

    result = _build_source_rows(listings)

    assert len(result) == 1
    assert result[0]["Dẫn chứng"] == "[1]"
    assert result[0]["Đợt"] == "Đợt 1"
    assert result[0]["Mã tin"] == "ROOM001"
    assert result[0]["Tiêu đề"] == "Phòng trọ Cầu Giấy"
    assert result[0]["Khu vực"] == "Cầu Giấy"
    assert result[0]["Độ tương đồng cosine"] == 0.92
    assert result[0]["Tệp CSV"] == "batch_1.csv"
    assert result[0]["Bản ghi CSV"] == 10
    assert result[0]["Nguồn"] == "https://example.com/room001"

def test_build_source_rows_handles_missing_fields():
    listings = [
        {
            "citation": 2,
            "title": "Phòng trọ Thanh Xuân",
        }
    ]

    result = _build_source_rows(listings)

    assert len(result) == 1
    assert result[0]["Dẫn chứng"] == "[2]"
    assert result[0]["Tiêu đề"] == "Phòng trọ Thanh Xuân"
    assert result[0]["Mã tin"] is None
    assert result[0]["Khu vực"] is None
    assert result[0]["Nguồn"] is None

def test_build_source_rows_handles_empty_list():
    assert _build_source_rows([]) == []

def test_get_message_context_returns_valid_context():
    context = {"indexed_count": 20, "retrieval_method": "ChromaDB"}

    result = _get_message_context(
        {"role": "assistant", "content": "Kết quả", "context": context}
    )

    assert result == context


def test_get_message_context_returns_none_for_missing_context():
    assert _get_message_context({"role": "assistant"}) is None


def test_get_message_context_returns_none_for_empty_context():
    assert _get_message_context({"context": {}}) is None


def test_get_message_context_returns_none_for_invalid_context():
    assert _get_message_context({"context": "invalid"}) is None


def test_build_message_metadata_with_all_fields():
    msg = {"engine": "Gemini"}
    context = {
        "indexed_count": 100,
        "applied_filters": "district=Cầu Giấy",
    }

    result = _build_message_metadata(msg, context)

    assert result == [
        "Nguồn trả lời: Gemini",
        "Đã đối chiếu chỉ mục 100 tin thu thập",
        "Điều kiện đang áp dụng · district=Cầu Giấy",
    ]

def test_build_message_metadata_without_context():
    result = _build_message_metadata(
        {"engine": "Gemini"},
        None,
    )

    assert result == ["Nguồn trả lời: Gemini"]


def test_build_message_metadata_without_optional_fields():
    result = _build_message_metadata({}, {})

    assert result == []


def test_build_message_metadata_with_partial_context():
    result = _build_message_metadata(
        {},
        {"indexed_count": 50},
    )

    assert result == ["Đã đối chiếu chỉ mục 50 tin thu thập"]
def test_build_source_title_with_citation_and_title():
    result = _build_source_title({
        "citation": 1,
        "title": "Phòng trọ Cầu Giấy",
        "listing_id": "ROOM001",
    })

    assert result == "[1] Phòng trọ Cầu Giấy"
def test_build_source_title_falls_back_to_listing_id():
    result = _build_source_title({
        "citation": 2,
        "title": "",
        "listing_id": "ROOM002",
    })

    assert result == "[2] ROOM002"
def test_build_source_title_handles_missing_identifiers():
    result = _build_source_title({})

    assert result == "[] Tin chưa có tiêu đề"
def test_build_source_rows_preserves_multiple_listings():
    listings = [
        {
            "citation": 1,
            "listing_id": "ROOM001",
            "title": "Phòng trọ Cầu Giấy",
        },
        {
            "citation": 2,
            "listing_id": "ROOM002",
            "title": "Phòng trọ Thanh Xuân",
        },
        {
            "citation": 3,
            "listing_id": "ROOM003",
            "title": "Phòng trọ Đống Đa",
        },
    ]

    result = _build_source_rows(listings)

    assert len(result) == 3
    assert [row["Mã tin"] for row in result] == [
        "ROOM001",
        "ROOM002",
        "ROOM003",
    ]
    assert [row["Dẫn chứng"] for row in result] == [
        "[1]",
        "[2]",
        "[3]",
    ]
def test_render_source_list_skips_empty_listings():
    with (
        patch("ui.rag_chat_view.st.markdown") as markdown,
        patch("ui.rag_chat_view.st.dataframe") as dataframe,
        patch("ui.rag_chat_view.st.expander") as expander,
    ):
        _render_source_list([])

    markdown.assert_not_called()
    dataframe.assert_not_called()
    expander.assert_not_called()
def test_render_source_list_displays_listing_and_document():
    listing = {
        "citation": 1,
        "listing_id": "ROOM001",
        "title": "Phòng trọ Cầu Giấy",
        "document": "Phòng rộng 25m2, giá thuê 3 triệu.",
    }

    with (
        patch("ui.rag_chat_view.st.markdown") as markdown,
        patch("ui.rag_chat_view.st.dataframe") as dataframe,
        patch("ui.rag_chat_view.st.expander") as expander,
        patch("ui.rag_chat_view.st.text") as text,
    ):
        _render_source_list([listing])

    markdown.assert_called_once()
    dataframe.assert_called_once()

    expander.assert_called_once_with("[1] Phòng trọ Cầu Giấy")
    text.assert_called_once_with(
        "Phòng rộng 25m2, giá thuê 3 triệu."
    )
def test_render_message_metadata_displays_all_captions():
    msg = {"engine": "Gemini"}
    context = {
        "indexed_count": 100,
        "applied_filters": "district=Cầu Giấy",
    }

    with patch("ui.rag_chat_view.st.caption") as caption:
        _render_message_metadata(msg, context)

    assert caption.call_count == 3
    assert caption.call_args_list[0].args[0] == "Nguồn trả lời: Gemini"
    assert caption.call_args_list[1].args[0] == (
        "Đã đối chiếu chỉ mục 100 tin thu thập"
    )
    assert caption.call_args_list[2].args[0] == (
        "Điều kiện đang áp dụng · district=Cầu Giấy"
    )


def test_render_message_metadata_skips_empty_metadata():
    with patch("ui.rag_chat_view.st.caption") as caption:
        _render_message_metadata({}, None)

    caption.assert_not_called()
def test_build_default_chat_message_has_expected_fields():
    result = _build_default_chat_message()

    assert result == {
        "role": "assistant",
        "content": (
            "Bạn có thể hỏi về tin đăng tại Cầu Giấy, Đống Đa, "
            "Thanh Xuân qua dữ liệu CSV hai đợt."
        ),
        "context": None,
        "engine": "System",
    }
def test_initialize_chat_history_preserves_existing_messages():
    from unittest.mock import patch

    existing_messages = [
        {"role": "user", "content": "Tìm phòng Cầu Giấy"},
        {"role": "assistant", "content": "Có 5 tin phù hợp"},
    ]

    state = {"rag_messages": existing_messages}

    with patch("ui.rag_chat_view.st.session_state", new=state):
        _initialize_chat_history()

    assert state["rag_messages"] == existing_messages
    assert len(state["rag_messages"]) == 2