"""Rental market analysis portal."""
from __future__ import annotations

import streamlit as st

from config import (
    DATA_SOURCES, DEFAULT_GEMINI_API_KEY, DEFAULT_SUPERSET_URL,
    DISTRICTS, PRICE_BASIS_LABELS, ROOM_TYPES,
)
from providers.ai_service import MarketAiService
from providers.supabase_provider import SupabaseProvider
from ui.ai_market_view import render_ai_market_view
from ui.bi_view import render_bi_view
from ui.data_explorer_view import render_data_explorer_view
from ui.rag_chat_view import render_rag_chat_view
from ui.theme import apply_theme

st.set_page_config(page_title="Thị trường phòng trọ · Hà Nội", page_icon="🏘️", layout="wide")


@st.cache_resource(ttl=300)
def get_supabase_provider() -> SupabaseProvider:
    return SupabaseProvider()


def reset_filters() -> None:
    for name in ("district", "room_type", "basis", "source"):
        st.session_state[f"global_filter_{name}"] = "Tất cả"


def main() -> None:
    apply_theme()
    provider = get_supabase_provider()
    all_listings = provider.get_listings_list()
    with st.sidebar:
        st.title("Phòng trọ Hà Nội")
        st.caption("Phân tích giá chào thuê · Nhóm 11")
        st.divider()
        st.subheader("Bộ lọc dữ liệu")
        district = st.selectbox("Quận", ["Tất cả"] + list(DISTRICTS), key="global_filter_district")
        room_type = st.selectbox("Loại phòng", ["Tất cả"] + list(ROOM_TYPES),
            format_func=lambda k: ROOM_TYPES.get(k, k), key="global_filter_room_type")
        basis = st.selectbox("Cơ sở giá", ["Tất cả", "room", "person"],
            format_func=lambda k: PRICE_BASIS_LABELS.get(k, k), key="global_filter_basis")
        source = st.selectbox("Nguồn tin", ["Tất cả"] + list(DATA_SOURCES), key="global_filter_source")
        st.button("Đặt lại bộ lọc", on_click=reset_filters, width="stretch")
        st.divider()
        status = provider.get_status_summary()
        st.caption("Nguồn đang dùng")
        st.write("Supabase" if status["is_supabase"] else "Dữ liệu lưu cục bộ")
        st.caption(f"{len(all_listings):,} tin trong bộ dữ liệu")
        with st.expander("Kết nối dịch vụ"):
            superset_url = st.text_input("Địa chỉ Superset", DEFAULT_SUPERSET_URL,
                key="global_superset_url").strip().rstrip("/")
            gemini_key = st.text_input("Gemini API Key", DEFAULT_GEMINI_API_KEY,
                type="password", key="global_gemini_key").strip()
            st.caption("Để trống khóa để dùng trả lời thống kê cục bộ.")
        if st.button("Làm mới dữ liệu", width="stretch"):
            get_supabase_provider.clear()
            st.rerun()

    filters = {"district": district, "room_type": room_type, "price_basis": basis, "source_name": source}
    rows = [row for row in all_listings if all(value == "Tất cả" or row.get(key) == value for key, value in filters.items())]
    scope = tuple(filters.values())
    if st.session_state.get("active_scope") != scope:
        for key in ("rag_summary", "inspect_listing_id"):
            st.session_state.pop(key, None)
        st.session_state["active_scope"] = scope

    st.title("Thị trường phòng trọ")
    st.caption("Hà Nội · Đống Đa, Thanh Xuân và Cầu Giấy")
    selections = [ROOM_TYPES.get(v, PRICE_BASIS_LABELS.get(v, v)) for v in scope if v != "Tất cả"]
    st.write(f"**{len(rows):,} tin đang chọn** / {len(all_listings):,} tin" + (" · " + " · ".join(selections) if selections else " · Toàn bộ dữ liệu"))
    if not rows:
        st.info("Chưa có tin phù hợp. Hãy nới điều kiện hoặc đặt lại bộ lọc ở thanh bên.")
    ai_service = MarketAiService(rows)
    if rows:
        scoped_provider = SupabaseProvider.from_records(rows)
        tab_bi, tab_ai, tab_data = st.tabs(["Tổng quan", "Phân tích AI", "Tra cứu tin"])
        with tab_bi:
            render_bi_view(scoped_provider, default_url=superset_url)
        with tab_ai:
            render_ai_market_view(ai_service)
        with tab_data:
            render_data_explorer_view(rows)

    render_rag_chat_view(ai_service, rows, gemini_key, ui_context=filters)


if __name__ == "__main__":
    main()
