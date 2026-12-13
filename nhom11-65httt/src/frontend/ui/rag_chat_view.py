"""Floating chat window for the grounded rental assistant."""

from __future__ import annotations

from typing import Any
import logging
import math

import streamlit as st

from providers.ai_service import MarketAiService
from ui.components import format_vnd
from ai.chat_policy import failure_reply

logger = logging.getLogger(__name__)


SUGGESTED_QUESTIONS: tuple[str, ...] = (
    "Giá thuê trung vị phòng trọ tại Cầu Giấy và Đống Đa chênh lệch bao nhiêu?",
    "Tỷ lệ tin có giá dưới 3 triệu/tháng tại Thanh Xuân là bao nhiêu?",
    "Những yếu tố nào tác động mạnh nhất đến giá thuê phòng trọ sinh viên?",
    "Tỷ lệ tin đăng thiếu thông tin tiền cọc và tọa độ trong bộ dữ liệu là bao nhiêu?",
)


def _toggle_chat_size() -> None:
    st.session_state["rag_expanded"] = not st.session_state.get("rag_expanded", False)


def render_rag_chat_view(
    ai_service: MarketAiService,
    active_listings: list[dict[str, Any]],
    gemini_api_key: str | None = None,
    ui_context: dict[str, Any] | None = None,
) -> None:
    """Mount the chat launcher independently of the selected portal tab."""
    with st.container(key="rag_launcher"):
        with st.popover("💬", help="Mở trợ lý hỏi đáp", key="rag_popover"):
            size_key = "rag_window_large" if st.session_state.get("rag_expanded") else "rag_window_small"
            with st.container(key=size_key):
                _render_chat_window(ai_service, active_listings, gemini_api_key, ui_context)


def _render_chat_window(
    ai_service: MarketAiService,
    active_listings: list[dict[str, Any]],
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
    if (ui_context or {}).get("data_origin") == "synthetic":
        st.caption(f"MÔ PHỎNG · Chỉ dùng snapshot {ui_context.get('snapshot_date', '')} đang chọn")
    elif (ui_context or {}).get("batch_id"):
        st.caption(f"Chỉ hỏi đáp trên {ui_context.get('batch_label', ui_context['batch_id'])} đang chọn ở sidebar")
    else:
        st.caption("Tìm trên toàn bộ dữ liệu cào · Bộ lọc giao diện chỉ là ngữ cảnh tham khảo")

    if reset:
        for key in ("rag_messages", "rag_pending_query", "rag_summary"):
            st.session_state.pop(key, None)
        st.rerun()

    with st.expander("Tóm tắt dữ liệu đang chọn"):
        if st.button("Sinh tóm tắt", key="rag_summarize", disabled=not active_listings):
            try:
                summary_text = ai_service.summarize_slice(active_listings, gemini_api_key=gemini_api_key)
            except Exception as exc:
                logger.warning("chat summary unavailable: %s", type(exc).__name__)
                summary_text = failure_reply("data_unavailable")
            st.session_state["rag_summary"] = summary_text
        if st.session_state.get("rag_summary"):
            st.markdown(st.session_state["rag_summary"])

    with st.expander("Câu hỏi gợi ý"):
        for idx, q_text in enumerate(SUGGESTED_QUESTIONS):
            if st.button(q_text, key=f"chip_q_{idx}", width="stretch"):
                st.session_state["rag_pending_query"] = q_text

    # 3. Chat History & Execution
    if "rag_messages" not in st.session_state:
        st.session_state["rag_messages"] = [
            {
                "role": "assistant",
                "content": (
                    "Bạn có thể hỏi về giá thuê, số tin và chất lượng dữ liệu tại Cầu Giấy, Đống Đa, Thanh Xuân. "
                    "Số liệu đối chiếu nằm trong phần dẫn chứng."
                ),
                "context": None,
                "engine": "System",
            }
        ]

    history_area = st.container(height=240 if st.session_state.get("rag_expanded") else 220,
                                border=False, autoscroll=True, key="rag_history")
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

        # AI Assistant Response
        with st.spinner("Đang đối chiếu dữ liệu…"):
            try:
                ans_data = ai_service.ask_rag_assistant(
                    query=user_input,
                    filtered_listings=active_listings,
                    gemini_api_key=gemini_api_key,
                    history=st.session_state["rag_messages"][:-1],
                    ui_context=ui_context,
                    gemini_model=st.session_state.get("global_gemini_model"),
                )
                if not isinstance(ans_data.get("answer"), str) or not ans_data["answer"].strip():
                    raise ValueError("Empty chat response")
            except Exception as exc:
                logger.warning("chat request unavailable: %s", type(exc).__name__)
                ans_data = {"answer": failure_reply("unexpected_error"), "context": None, "engine": None}

        st.session_state["rag_messages"].append({
            "role": "assistant", "content": ans_data["answer"],
            "context": ans_data.get("context"), "engine": ans_data.get("engine"),
        })
        st.rerun()


def _render_message(msg: dict[str, Any]) -> None:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("engine"):
            st.caption(f"Nguồn trả lời: {msg['engine']}")
        ctx = msg.get("context")
        if not ctx:
            return
        if ctx.get("indexed_count"):
            st.caption(f"Đã đối chiếu chỉ mục {ctx['indexed_count']} tin thu thập")
        if ctx.get("applied_filters"):
            st.caption(f"Điều kiện đang áp dụng · {ctx['applied_filters']}")
        with st.expander("Xem số liệu và tin truy xuất", expanded=False):
            if ctx.get("intent") != "listing":
                st.write(f"- **Cỡ mẫu đối chiếu:** `{ctx['sample_size']}` tin")
                st.write(f"- **Giá trung vị:** `{format_vnd(ctx['median_rent'])}/tháng`")
                st.write(f"- **Giá trung bình:** `{format_vnd(ctx['avg_rent'])}/tháng`")
                st.write(f"- **Biên độ giá:** `{format_vnd(ctx['min_rent'])}` đến `{format_vnd(ctx['max_rent'])}`")
            if ctx.get("ai_analysis"):
                st.write("Kết quả AI dùng trong câu trả lời")
                st.json(ctx["ai_analysis"])
            if ctx.get("representative_listings"):
                st.markdown("**Tin liên quan trong toàn bộ dữ liệu cào:**")
                rep_rows = [
                    {
                        "Mã tin": row.get("listing_id"),
                        "Tiêu đề": row.get("title"),
                        "Khu vực": f"{row.get('ward')}, {row.get('district')}",
                        "Diện tích": f"{row.get('area_m2')} m²",
                        "Giá thuê": _reference_price(row.get("rent_vnd_month")),
                        "Trạng thái": row.get("record_status"),
                        "Nguồn": row.get("source_url"),
                    }
                    for row in ctx["representative_listings"]
                ]
                st.dataframe(rep_rows, width="stretch")


def _reference_price(value: Any) -> str:
    try:
        price = float(value)
        return format_vnd(price) if math.isfinite(price) and price > 0 else "Chưa có dữ liệu"
    except (TypeError, ValueError):
        return "Chưa có dữ liệu"
