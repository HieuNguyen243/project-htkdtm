"""Floating chat window for the grounded rental assistant."""

from __future__ import annotations

from typing import Any
import logging

import streamlit as st

from providers.csv_chat_service import CsvChatService

logger = logging.getLogger(__name__)


SUGGESTED_QUESTIONS: tuple[str, ...] = (
    "Tìm các tin phòng trọ tại Cầu Giấy có ban công.",
    "Các tin tại Thanh Xuân có thông tin tiền cọc như thế nào?",
    "Tìm tin cho thuê có chỗ để xe tại Đống Đa.",
    "Những tin nào có phòng tắm riêng và điều hòa?",
)


def _toggle_chat_size() -> None:
    st.session_state["rag_expanded"] = not st.session_state.get("rag_expanded", False)


def _queue_suggested_question(question: str) -> None:
    st.session_state["rag_pending_query"] = question


def render_rag_chat_view(
    chat_service: CsvChatService,
    gemini_api_key: str | None = None,
    ui_context: dict[str, Any] | None = None,
) -> None:
    """Mount the chat launcher independently of the selected portal tab."""
    with st.container(key="rag_launcher"):
        with st.popover("🤖", help="Mở trợ lý hỏi đáp", key="rag_popover"):
            size_key = "rag_window_large" if st.session_state.get("rag_expanded") else "rag_window_small"
            with st.container(key=size_key):
                _render_chat_window(chat_service, gemini_api_key, ui_context)
def _build_default_chat_message() -> dict[str, Any]:
    """Build the default assistant welcome message."""
    return {
        "role": "assistant",
        "content": (
            "Bạn có thể hỏi về tin đăng tại Cầu Giấy, Đống Đa, "
            "Thanh Xuân qua dữ liệu CSV hai đợt."
        ),
        "context": None,
        "engine": "System",
    }
def _initialize_chat_history() -> None:
    """Initialize chat history with the default assistant message."""
    if "rag_messages" not in st.session_state:
        st.session_state["rag_messages"] = [
            _build_default_chat_message()
        ]
def _render_chat_window(
    chat_service: CsvChatService,
    gemini_api_key: str | None,
    ui_context: dict[str, Any] | None,
) -> None:
    title, size_control, reset_control = st.columns([5, 1, 1], vertical_alignment="center")
    with title:
        st.markdown("#### Trợ lý hỏi đáp")
    with size_control:
        expanded = st.session_state.get("rag_expanded", False)
        st.button("⤡" if expanded else "⤢", key="rag_resize",
                  help="Thu nhỏ cửa sổ" if expanded else "Phóng to cửa sổ",
                  on_click=_toggle_chat_size, width="stretch")
    with reset_control:
        reset = st.button("↻", key="rag_reset", help="Bắt đầu hội thoại mới", width="stretch")
    st.caption("Tra cứu ngữ nghĩa trên CSV cả hai đợt · Trích dẫn tối đa 8 tin")

    if reset:
        for key in ("rag_messages", "rag_pending_query"):
            st.session_state.pop(key, None)
        st.rerun()

    # 3. Chat History & Execution
    if "rag_messages" not in st.session_state:
        st.session_state["rag_messages"] = [
            {
                "role": "assistant",
                "content": (
                    "Bạn có thể hỏi về tin đăng tại Cầu Giấy, Đống Đa, Thanh Xuân qua dữ liệu CSV hai đợt."
                ),
                "context": None,
                "engine": "System",
            }
        ]

    with st.expander("Câu hỏi gợi ý", expanded=len(st.session_state["rag_messages"]) <= 1):
        for idx, q_text in enumerate(SUGGESTED_QUESTIONS):
            st.button(
                q_text,
                key=f"chip_q_{idx}",
                width="stretch",
                on_click=_queue_suggested_question,
                args=(q_text,),
            )

    history_area = st.container(
        height=250 if st.session_state.get("rag_expanded") else 225,
        border=False,
        autoscroll=True,
        key="rag_history",
    )
    with history_area:
        for msg in st.session_state["rag_messages"]:
            _render_message(msg)

    # Chat input
    pending_prompt = st.session_state.pop("rag_pending_query", None)
    user_input = st.chat_input("Hỏi về giá thuê, số tin, chất lượng dữ liệu…", max_chars=2000) or pending_prompt

    if user_input:
        # User message
        st.session_state["rag_messages"].append({"role": "user", "content": user_input})
        with history_area:
            _render_message({"role": "user", "content": user_input})
            with st.spinner("Đang đối chiếu dữ liệu…"):
                try:
                    ans_data = chat_service.ask_rag_assistant(
                        query=user_input,
                        gemini_api_key=gemini_api_key,
                        history=st.session_state["rag_messages"][:-1],
                        ui_context=ui_context,
                        gemini_model=st.session_state.get("global_gemini_model"),
                    )
                    if not isinstance(ans_data.get("answer"), str) or not ans_data["answer"].strip():
                        raise ValueError("Empty chat response")
                except Exception as exc:
                    logger.warning("chat request unavailable: %s", type(exc).__name__)
                    ans_data = {"answer": "Tôi chưa xử lý được câu hỏi lúc này. Bạn vui lòng thử lại hoặc diễn đạt ngắn hơn.", "context": None, "engine": None}

        st.session_state["rag_messages"].append({
            "role": "assistant", "content": ans_data["answer"],
            "context": ans_data.get("context"), "engine": ans_data.get("engine"),
        })
        st.rerun()


def _build_source_rows(
    listings: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Convert retrieved listings into rows for the source table."""
    return [
        {
            "Dẫn chứng": f"[{row.get('citation', '')}]",
            "Đợt": row.get("batch_label"),
            "Mã tin": row.get("listing_id"),
            "Tiêu đề": row.get("title"),
            "Khu vực": row.get("district"),
            "Độ tương đồng cosine": row.get("similarity"),
            "Tệp CSV": row.get("csv_file"),
            "Bản ghi CSV": row.get("csv_record"),
            "Nguồn": row.get("source_url"),
        }
        for row in listings
    ]

def _get_message_context(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Get retrieval context from a chat message."""
    context = msg.get("context")
    return context if isinstance(context, dict) and context else None


def _build_message_metadata(
    msg: dict[str, Any],
    context: dict[str, Any] | None,
) -> list[str]:
    """Build metadata captions for a chat message."""
    metadata = []

    if msg.get("engine"):
        metadata.append(f"Nguồn trả lời: {msg['engine']}")

    if context and context.get("indexed_count"):
        metadata.append(
            f"Đã đối chiếu chỉ mục {context['indexed_count']} tin thu thập"
        )

    if context and context.get("applied_filters"):
        metadata.append(
            f"Điều kiện đang áp dụng · {context['applied_filters']}"
        )

    return metadata

def _build_source_title(row: dict[str, Any]) -> str:
    """Build a readable title for a retrieved source."""
    citation = row.get("citation", "")
    title = row.get("title") or row.get("listing_id") or "Tin chưa có tiêu đề"

    return f"[{citation}] {title}"

def _render_source_list(listings: list[dict[str, Any]]) -> None:
    """Render retrieved listings and their supporting documents."""
    if not listings:
        return

    st.markdown("**Tin liên quan trong toàn bộ dữ liệu cào:**")
    st.dataframe(
        _build_source_rows(listings),
        width="stretch",
    )

    for row in listings:
        with st.expander(_build_source_title(row)):
            st.text(row.get("document", ""))
def _render_message_metadata(
    msg: dict[str, Any],
    context: dict[str, Any] | None,
) -> None:
    """Render metadata captions for a chat message."""
    for metadata in _build_message_metadata(msg, context):
        st.caption(metadata)
def _render_message(msg: dict[str, Any]) -> None:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

        if msg.get("engine"):
            st.caption(f"Nguồn trả lời: {msg['engine']}")

        ctx = _get_message_context(msg)
        _render_message_metadata(msg, ctx)

        if not ctx:
            return
        if ctx.get("indexed_count"):
            st.caption(
                f"Đã đối chiếu chỉ mục {ctx['indexed_count']} tin thu thập"
            )

        if ctx.get("applied_filters"):
            st.caption(
                f"Điều kiện đang áp dụng · {ctx['applied_filters']}"
            )

        with st.expander("Xem số liệu và tin truy xuất", expanded=False):
            _render_source_list(
                ctx.get("representative_listings", [])
            )