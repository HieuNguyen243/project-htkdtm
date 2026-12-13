"""Rental market reporting portal with one shared, real collection batch."""
from __future__ import annotations
from html import escape
import streamlit as st
from config import DEFAULT_GEMINI_API_KEY, DEFAULT_GEMINI_MODEL, DEFAULT_SUPERSET_URL
from providers.ai_service import MarketAiService
from ai.collection_batches import DEFAULT_ROOT, load_catalog, batch_directory, batch_context
from providers.batch_provider import BatchProvider
from ui.bi_view import render_bi_view
from ui.data_explorer_view import render_data_explorer_view
from ui.rag_chat_view import render_rag_chat_view
from ui.theme import apply_theme

st.set_page_config(page_title="Observatory · Thị trường phòng trọ", page_icon="▥", layout="wide")


def reset_batch_scope(batch_id):
    if st.session_state.get("active_batch_id") == batch_id:
        return
    st.session_state["batch_auto_update"] = st.session_state.get("active_batch_id") is not None
    for key in list(st.session_state):
        if key.startswith(("rag_", "history_", "report_", "superset_")) and key != "superset_instance_counter":
            del st.session_state[key]
    st.session_state["active_batch_id"] = batch_id


def main() -> None:
    apply_theme()
    try:
        batches = load_catalog()
    except (OSError, ValueError, KeyError):
        st.error("Chưa có đợt dữ liệu thật đã kiểm tra. Chạy scripts/prepare_real_batches.py để khởi tạo dữ liệu.")
        st.stop()
    with st.sidebar:
        st.html('<div class="portal-brand"><span class="portal-brand-mark">▥</span><div>OBSERVATORY<small>RENTAL MARKET INTELLIGENCE</small></div></div>')
        st.caption("CỔNG BÁO CÁO · NHÓM 11")
        st.markdown("### Thị trường phòng trọ\nHà Nội · Đống Đa, Thanh Xuân, Cầu Giấy")
        options = [b["id"] for b in batches]
        if st.session_state.get("selected_batch_id") not in options:
            st.session_state["selected_batch_id"] = options[0]
        selected = st.selectbox("Đợt thu thập", options, key="selected_batch_id",
                                format_func=lambda value: next(b["label"] for b in batches if b["id"] == value))
        batch = next(b for b in batches if b["id"] == selected)
        reset_batch_scope(selected)
        try:
            provider = BatchProvider(batch)
        except (OSError, ValueError, KeyError):
            st.error("Dữ liệu đợt này không vượt qua kiểm tra tính toàn vẹn. Chọn đợt khác hoặc kiểm tra manifest.")
            st.stop()
        rows = provider.get_listings_list()
        scope = batch_context(batch)
        scope["auto_update"] = st.session_state.get("batch_auto_update", False)
        st.caption("Báo cáo, nhận định AI, chatbot và dữ liệu gốc cùng sử dụng đợt đang chọn.")
        st.divider()
        st.markdown("**Dữ liệu thật đã kiểm tra**")
        st.caption(f"{batch['raw_count']:,} bản ghi gốc · {len(rows):,} tin chuẩn hóa")
        if batch.get("publication_window"):
            window = batch["publication_window"]
            st.caption(f"Ngày đăng: {window['from'][:10]} → {window['through'][:10]}")
        st.caption(batch["coverage_note"])
        if st.button("Làm mới danh sách đợt", icon=":material/refresh:", width="stretch"):
            st.rerun()
        st.divider()
        st.caption("PHƯƠNG PHÁP")
        st.caption("Thu thập tin đăng → Chuẩn hóa dữ liệu → Báo cáo thị trường → Nhận định AI")
        with st.expander("Cấu hình dịch vụ", icon=":material/settings:"):
            superset_url = st.text_input("Địa chỉ Superset", DEFAULT_SUPERSET_URL, key="global_superset_url").strip().rstrip("/")
            gemini_key = st.text_input("Gemini API Key", DEFAULT_GEMINI_API_KEY, type="password", key="global_gemini_key").strip()
            gemini_model = st.text_input("Mô hình Gemini", DEFAULT_GEMINI_MODEL, key="global_gemini_model").strip()
            st.caption("Biến môi trường: SUPERSET_URL, GEMINI_API_KEY, GEMINI_MODEL. Đồng bộ Superset cần SUPERSET_USERNAME + SUPERSET_PASSWORD hoặc SUPERSET_ACCESS_TOKEN ở máy chủ.")
    st.html('<div class="portal-eyebrow"><span></span> HÀ NỘI · MARKET OBSERVATORY</div><h1 class="portal-title">Thị trường phòng trọ</h1><p class="portal-subtitle">Theo dõi dữ liệu thu thập. Khai thác báo cáo. Hiểu thị trường qua số liệu.</p>')
    st.html(f'<div class="portal-meta"><span>DỮ LIỆU THẬT</span><span>{escape(batch["label"])}</span><span>{len(rows):,} tin chuẩn hóa</span></div>')
    reports, data = st.tabs(["Báo cáo & nhận định AI", "Dữ liệu thu thập"])
    with reports:
        render_bi_view(provider, default_url=superset_url, gemini_api_key=gemini_key,
                       gemini_model=gemini_model, batch_scope=scope)
    with data:
        st.caption(f"Dữ liệu gốc của {batch['label']}. Đổi đợt bằng bộ chọn ở sidebar.")
        render_data_explorer_view(batch_directory(DEFAULT_ROOT, batch) / "raw", batch_label=batch["label"])
    render_rag_chat_view(MarketAiService(rows), rows, gemini_key, ui_context=scope)


if __name__ == "__main__":
    main()
