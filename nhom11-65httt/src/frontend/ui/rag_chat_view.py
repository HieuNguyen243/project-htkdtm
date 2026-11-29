"""Tab 3: Grounded RAG Assistant & Gemini Chatbot presentation view (TV3 module)."""

from __future__ import annotations

from typing import Any

import streamlit as st

from providers.ai_service import MarketAiService
from ui.components import format_vnd


SUGGESTED_QUESTIONS: tuple[str, ...] = (
    "Giá thuê trung vị phòng trọ tại Cầu Giấy và Đống Đa chênh lệch bao nhiêu?",
    "Với ngân sách dưới 3 triệu/tháng, tôi có thể thuê được phòng như thế nào ở Thanh Xuân?",
    "Những yếu tố nào tác động mạnh nhất đến giá thuê phòng trọ sinh viên?",
    "Tỷ lệ tin đăng thiếu thông tin tiền cọc và tọa độ trong bộ dữ liệu là bao nhiêu?",
)


def render_rag_chat_view(
    ai_service: MarketAiService,
    active_listings: list[dict[str, Any]],
    gemini_api_key: str | None = None,
) -> None:
    """Render Tab 3: Grounded RAG chat assistant with factual evidence blocks and Gemini integration."""
    st.header("💬 Trợ lý AI Hỏi đáp Báo cáo Thị trường (RAG + Gemini)")
    st.caption(
        "Sản phẩm tích hợp từ **Thành viên 3 (Hoàng Phương Thảo)**: Ứng dụng kiến trúc **Grounded RAG** (Truy xuất số liệu thật trước → Diễn giải sau) "
        "kết hợp Google Gemini API. Cam kết **100% câu trả lời đều có dẫn chứng từ dữ liệu thực tế và mã tin thật**, không bịa số."
    )

    # 1. Executive Summary Generator Button
    with st.container(border=True):
        st.markdown("#### 📋 Báo cáo tóm tắt điều hành (Executive Summary)")
        st.write("Tự động phân tích và sinh nhận định tổng quan cho lát cắt dữ liệu đang được lọc:")
        if st.button("⚡ Sinh tóm tắt điều hành cho tập dữ liệu hiện tại", type="primary"):
            summary_text = ai_service.summarize_slice(active_listings, gemini_api_key=gemini_api_key)
            st.markdown(summary_text)

    st.divider()

    # 2. Suggested Prompt Chips
    st.markdown("#### 💡 Câu hỏi gợi ý nhanh:")
    chip_cols = st.columns(2)
    for idx, q_text in enumerate(SUGGESTED_QUESTIONS):
        with chip_cols[idx % 2]:
            if st.button(f"❓ {q_text}", key=f"chip_q_{idx}", use_container_width=True):
                st.session_state["rag_pending_query"] = q_text

    # 3. Chat History & Execution
    if "rag_messages" not in st.session_state:
        st.session_state["rag_messages"] = [
            {
                "role": "assistant",
                "content": (
                    "Xin chào! Tôi là Trợ lý AI phân tích thị trường phòng trọ sinh viên (TV3). "
                    "Bạn có thể hỏi tôi bất kỳ thông tin nào về mặt bằng giá, tiện ích, tương quan chi phí các quận Đống Đa, Thanh Xuân, Cầu Giấy. "
                    "Mọi phản hồi của tôi đều được bảo đảm bằng số liệu kiểm chứng từ Data Mart."
                ),
                "context": None,
                "engine": "System",
            }
        ]

    # Display existing chat history
    for msg in st.session_state["rag_messages"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("engine"):
                st.caption(f"Động cơ phân tích: `{msg['engine']}`")
            # Evidence block
            if msg.get("context"):
                ctx = msg["context"]
                with st.expander("🔍 Xem khối dẫn chứng dữ liệu truy xuất (Factual Evidence)", expanded=False):
                    st.write(f"- **Cỡ mẫu đối chiếu:** `{ctx['sample_size']}` tin")
                    st.write(f"- **Giá trung vị:** `{format_vnd(ctx['median_rent'])}/tháng`")
                    st.write(f"- **Giá trung bình:** `{format_vnd(ctx['avg_rent'])}/tháng`")
                    st.write(f"- **Biên độ giá:** `{format_vnd(ctx['min_rent'])}` đến `{format_vnd(ctx['max_rent'])}`")
                    if ctx.get("representative_listings"):
                        st.markdown("**Danh sách mã tin thật tiêu biểu:**")
                        rep_rows = [
                            {
                                "Mã tin (listing_id)": r.get("listing_id"),
                                "Tiêu đề": r.get("title"),
                                "Khu vực": f"{r.get('ward')}, {r.get('district')}",
                                "Diện tích": f"{r.get('area_m2')} m²",
                                "Giá thuê": format_vnd(r.get("rent_vnd_month")),
                            }
                            for r in ctx["representative_listings"]
                        ]
                        st.dataframe(rep_rows, use_container_width=True)

    # Chat input
    pending_prompt = st.session_state.pop("rag_pending_query", None)
    user_input = st.chat_input("Nhập câu hỏi của bạn về thị trường...") or pending_prompt

    if user_input:
        # User message
        st.session_state["rag_messages"].append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        # AI Assistant Response
        with st.spinner("Đang truy xuất Data Mart và đối chiếu dữ liệu thật..."):
            ans_data = ai_service.ask_rag_assistant(
                query=user_input,
                filtered_listings=active_listings,
                gemini_api_key=gemini_api_key,
            )

        st.session_state["rag_messages"].append(
            {
                "role": "assistant",
                "content": ans_data["answer"],
                "context": ans_data["context"],
                "engine": ans_data["engine"],
            }
        )
        st.rerun()
