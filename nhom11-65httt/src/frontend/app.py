"""Main entry point for TV4 Streamlit BI & AI Rental Market Analysis Portal (100% Read-only)."""

from __future__ import annotations

import os
from pathlib import Path
import streamlit as st

from config import (
    DATA_SOURCES,
    DEFAULT_GEMINI_API_KEY,
    DEFAULT_REAL_LISTINGS_PATH,
    DEFAULT_SUPERSET_URL,
    DISTRICTS,
    PRICE_BASIS_LABELS,
    ROOM_TYPES,
    SUPPORTED_UI_VERSION,
)
from providers.ai_service import MarketAiService
from providers.supabase_provider import SupabaseProvider
from ui.ai_market_view import render_ai_market_view
from ui.bi_view import render_bi_view
from ui.data_explorer_view import render_data_explorer_view
from ui.rag_chat_view import render_rag_chat_view


st.set_page_config(
    page_title="Cổng Báo Cáo Phân Tích Thị Trường Phòng Trọ BI & AI",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource
def get_supabase_provider() -> SupabaseProvider:
    """Instantiate and cache the Supabase database provider without CSV fallback."""
    return SupabaseProvider()


def main() -> None:
    supabase_provider = get_supabase_provider()
    available_batches = supabase_provider.get_available_batches()
    if available_batches:
        batch_labels = {
            row["batch_id"]: row.get("label") or row["batch_id"]
            for row in available_batches
        }
    else:
        batch_labels = {}

    # --- SIDEBAR: Configuration & Global Slicing ---
    with st.sidebar:
        st.title("⚙️ Cấu hình & Bộ lọc")
        st.caption(f"Hệ thống Báo cáo BI & AI • Phiên bản `{SUPPORTED_UI_VERSION}`")

        # 1. Global Slicing Filter
        st.markdown("### 🎛️ Lát cắt phân tích chung")
        if batch_labels:
            selected_batch_id = st.selectbox(
                "Đợt dữ liệu đã công bố:",
                options=list(batch_labels),
                format_func=lambda batch_id: batch_labels[batch_id],
                key="global_filter_batch",
            )
            all_listings = supabase_provider.get_listings_for_batch(selected_batch_id)
        else:
            selected_batch_id = None
            all_listings = []
            st.error("Không có đợt dữ liệu đã công bố hoặc không thể kết nối cơ sở dữ liệu.")
        sel_district = st.selectbox(
            "Khu vực Quận:",
            options=["Tất cả"] + list(DISTRICTS),
            index=0,
            key="global_filter_district",
        )
        sel_room_type = st.selectbox(
            "Loại phòng:",
            options=["Tất cả"] + list(ROOM_TYPES.keys()),
            format_func=lambda k: "Tất cả" if k == "Tất cả" else ROOM_TYPES.get(k, k),
            index=0,
            key="global_filter_room_type",
        )
        sel_basis = st.selectbox(
            "Cơ sở giá:",
            options=["Tất cả", "room", "person"],
            format_func=lambda b: "Tất cả" if b == "Tất cả" else PRICE_BASIS_LABELS.get(b, b),
            index=0,
            key="global_filter_basis",
        )
        sel_source = st.selectbox(
            "Nguồn thu thập:",
            options=["Tất cả"] + list(DATA_SOURCES),
            index=0,
            key="global_filter_source",
        )

        st.divider()

        # 2. Data Source Status
        st.markdown("### 📦 Nguồn dữ liệu hiện hành")
        status_info = supabase_provider.get_status_summary()
        if status_info["is_supabase"]:
            st.success(f"🟢 **{status_info['source']}**\n\nTổng số tin: `{status_info['total_listings']}`")
        else:
            st.info(f"📁 **{status_info['source']}**\n\nTổng số tin: `{status_info['total_listings']}`")

        st.divider()

        # 3. Apache Superset URL Config
        st.markdown("### 📊 Kết nối Apache Superset (TV2)")
        superset_url = st.text_input(
            "Superset URL:",
            value=DEFAULT_SUPERSET_URL,
            help="Nhập Base URL Apache Superset đang chạy theo cấu hình triển khai của TV2.",
            key="global_superset_url",
        ).strip().rstrip("/")

        st.divider()

        # 4. Gemini API Key Config
        st.markdown("### 🔑 Trợ lý AI Gemini (TV3)")
        gemini_api_key = st.text_input(
            "Gemini API Key:",
            value=DEFAULT_GEMINI_API_KEY,
            type="password",
            help="Khóa API phục vụ diễn giải câu trả lời của Tab Chatbot RAG. Nếu để trống, hệ thống tự động chạy chế độ Deterministic RAG Fallback không cần mạng.",
            key="global_gemini_key",
        ).strip()

    # Apply global sidebar filters to active listings
    filtered_listings = all_listings
    if sel_district != "Tất cả":
        filtered_listings = [l for l in filtered_listings if l.get("district") == sel_district]
    if sel_room_type != "Tất cả":
        filtered_listings = [l for l in filtered_listings if l.get("room_type") == sel_room_type]
    if sel_basis != "Tất cả":
        filtered_listings = [l for l in filtered_listings if l.get("price_basis") == sel_basis]
    if sel_source != "Tất cả":
        filtered_listings = [l for l in filtered_listings if l.get("source_name") == sel_source]

    # Initialize AI Presentation Service
    ai_service = MarketAiService(filtered_listings)

    # --- MAIN VIEW HEADER ---
    st.title("📈 Cổng Trình Bày Báo Cáo Phân Tích Thị Trường Phòng Trọ Sinh Viên (Hà Nội)")
    st.markdown(
        "**Hệ thống Kinh Doanh Thông Minh (BI & AI) — Nhóm 11 (Lớp 65HTTT - ĐH Thủy Lợi)**  \n"
        "Đề tài: *Khảo sát, phân tích thị trường và dự báo giá thuê phòng trọ sinh viên tại 3 quận Đống Đa, Thanh Xuân, Cầu Giấy.*"
    )

    # Global Slice Status Banner
    st.info(
        f"📌 **Lát cắt phân tích hiện hành:** Quận: `{sel_district}` | Loại phòng: `{ROOM_TYPES.get(sel_room_type, sel_room_type)}` | "
        f"Cơ sở giá: `{PRICE_BASIS_LABELS.get(sel_basis, sel_basis)}` | Nguồn: `{sel_source}` | "
        f"Dữ liệu áp dụng: **`{len(filtered_listings)}`** / **`{len(all_listings)}`** tin"
    )

    # --- 4 PRIMARY TABS (READ-ONLY, ZERO CRUD) ---
    tab_bi, tab_ai, tab_rag, tab_data = st.tabs(
        [
            "📊 Dashboard BI (Superset & Data Mart - TV2)",
            "🤖 Phân tích Thị trường bằng AI (ML - TV3)",
            "💬 Trợ lý AI Hỏi đáp Báo cáo (RAG + Gemini - TV3)",
            "🔍 Tra cứu Dữ liệu Sạch & Chất lượng Tin (Read-only - TV1)",
        ]
    )

    # Tab 1: BI Dashboards & Data Mart (TV2)
    with tab_bi:
        render_bi_view(supabase_provider=supabase_provider, default_url=superset_url)

    # Tab 2: Machine Learning Market Analytics (TV3)
    with tab_ai:
        render_ai_market_view(ai_service=ai_service)

    # Tab 3: Grounded RAG Chatbot (TV3)
    with tab_rag:
        render_rag_chat_view(
            ai_service=ai_service,
            active_listings=filtered_listings,
            gemini_api_key=gemini_api_key,
        )

    # Tab 4: Clean Data Explorer & Quality Flags Inspection (TV1)
    with tab_data:
        render_data_explorer_view(all_listings=all_listings)


if __name__ == "__main__":
    main()
