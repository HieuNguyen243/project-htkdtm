"""Rental market reporting portal with one shared, real collection batch."""
from __future__ import annotations
from html import escape
import streamlit as st
from config import DEFAULT_GEMINI_API_KEY, DEFAULT_GEMINI_MODEL, DEFAULT_SUPERSET_URL, portal_data_source, service_setting
from providers.csv_chat_service import CsvChatService
from ai.collection_batches import DEFAULT_ROOT, load_catalog, batch_directory, batch_context
from providers.batch_provider import BatchProvider
from bi.batch_repository import DatabaseBatchRepository, DatabaseError
from ui.bi_view import render_bi_view
from ui.data_explorer_view import render_data_explorer_view, render_database_explorer_view
from ui.rag_chat_view import render_rag_chat_view
from ui.theme import apply_theme

st.set_page_config(page_title="Observatory · Thị trường phòng trọ", page_icon="▥", layout="wide")


def reset_batch_scope(batch_id, version=None):
    if (st.session_state.get("active_batch_id") == batch_id
            and st.session_state.get("active_batch_version") == version):
        return
    for key in list(st.session_state):
        if key.startswith(("history_", "report_", "superset_")) and key != "superset_instance_counter":
            del st.session_state[key]
    st.session_state["active_batch_id"] = batch_id
    st.session_state["active_batch_version"] = version


def main() -> None:
    apply_theme()
    try:
        data_source = portal_data_source()
        repository = DatabaseBatchRepository() if data_source == "database" else None
        batches = repository.list_available_batches() if repository else load_catalog()
        if not batches:
            st.info("Chưa có đợt dữ liệu thật đã công bố.")
            st.stop()
    except DatabaseError as exc:
        st.error(str(exc))
        if st.button("Thử kết nối lại", key="database_retry"):
            st.rerun()
        st.stop()
    except (OSError, ValueError, KeyError):
        st.error("Cấu hình hoặc danh sách đợt không hợp lệ. Kiểm tra nguồn dữ liệu đã chọn.")
        st.stop()
    with st.sidebar:
        st.html(
            '<div class="portal-brand">'
            '<span class="portal-brand-mark">▥</span>'
            '<div>OBSERVATORY<small>RENTAL MARKET INTELLIGENCE · NHÓM 11</small></div>'
            '</div>'
        )
        options = [b["id"] for b in batches]
        if "selected_batch_id" not in st.session_state:
            st.session_state["selected_batch_id"] = options[0]
        elif st.session_state.get("selected_batch_id") not in options and st.session_state.get("selected_batch_id") is not None:
            st.session_state["selected_batch_id"] = None
            st.session_state["batch_selection_required"] = True
        needs_selection = st.session_state.get("batch_selection_required", False)
        if needs_selection:
            st.warning("Đợt đang xem không còn trong danh sách đã công bố. Vui lòng chọn một đợt để tiếp tục.")
        selected = st.selectbox(
            "Đợt thu thập",
            options,
            key="selected_batch_id",
            index=None if needs_selection else 0,
            format_func=lambda value: next(b["label"] for b in batches if b["id"] == value),
        )
        if selected is None:
            st.info("Chọn đợt dữ liệu đã công bố ở sidebar.")
            st.stop()
        st.session_state["batch_selection_required"] = False
        batch = next(b for b in batches if b["id"] == selected)
        try:
            provider = BatchProvider(batch, repository=repository, data_source=data_source)
        except DatabaseError as exc:
            st.error(str(exc))
            if st.button("Thử tải lại đợt", key="database_batch_retry"):
                st.rerun()
            st.stop()
        except (OSError, ValueError, KeyError):
            st.error("Dữ liệu đợt này không vượt qua kiểm tra tính toàn vẹn. Chọn đợt khác hoặc kiểm tra manifest.")
            st.stop()
        batch = provider.batch if hasattr(provider, "batch") else batch
        reset_batch_scope(selected, batch.get("cache_token"))
        rows = provider.get_listings_list()
        scope = batch_context(batch)
        scope.update({k: batch.get(k) for k in ("dataset_version", "checksum", "raw_checksum", "published_at")})

        pill_cls = "sb-status-pill" if repository else "sb-status-pill csv"
        source_text = "Dữ liệu đã xác thực" if repository else "Dữ liệu CSV cục bộ"
        meta_rows = []
        if batch.get("publication_window"):
            window = batch["publication_window"]
            meta_rows.append(
                f'<div class="sb-meta-row"><strong>Kỳ tin đăng:</strong> {escape(window["from"][:10])} → {escape(window["through"][:10])}</div>'
            )
        if batch.get("published_at"):
            meta_rows.append(
                f'<div class="sb-meta-row"><strong>Cập nhật:</strong> {escape(str(batch["published_at"])[:10])}</div>'
            )
        st.html(
            f'<div class="sb-batch-card">'
            f'<div class="{pill_cls}"><span class="sb-status-dot"></span>{escape(source_text)}</div>'
            f'<div class="sb-stats-grid">'
            f'<div class="sb-stat-box"><div class="sb-stat-label">Tin thu thập</div><div class="sb-stat-val">{batch["raw_count"]:,}</div></div>'
            f'<div class="sb-stat-box"><div class="sb-stat-label">Tin chuẩn hóa</div><div class="sb-stat-val">{len(rows):,}</div></div>'
            f'</div>'
            f'<div class="sb-meta-list">{"".join(meta_rows)}</div>'
            f'</div>'
        )
        if st.button("Làm mới danh sách đợt", icon=":material/refresh:", width="stretch"):
            st.rerun()

        st.html(
            '<div class="sb-guide-card">'
            '<div class="sb-guide-title">Hướng dẫn nhanh</div>'
            '<div class="sb-guide-item">• <strong>Tab 1:</strong> Biểu đồ BI &amp; Nhận định AI</div>'
            '<div class="sb-guide-item">• <strong>Tab 2:</strong> Tra cứu danh sách tin đăng</div>'
            '<div class="sb-guide-item">• <strong>Nút 🤖:</strong> Trợ lý hỏi đáp số liệu</div>'
            '</div>'
        )

        st.divider()
        f_col1, f_col2 = st.columns([4, 1], vertical_alignment="center")
        f_col1.html('<div class="sb-footer-label">Nhóm 11 · Lớp 65HTTT</div>')
        with f_col2:
            with st.popover("", icon=":material/settings:", help="Thiết lập kết nối (nâng cao)"):
                st.caption("Tùy chọn kết nối máy chủ")
                superset_url = st.text_input("Địa chỉ Superset", DEFAULT_SUPERSET_URL, key="global_superset_url").strip().rstrip("/")
                manual_key = st.text_input("Gemini API Key cho phiên này", "", type="password", key="global_gemini_key").strip()
                gemini_key = manual_key or DEFAULT_GEMINI_API_KEY
                if DEFAULT_GEMINI_API_KEY:
                    st.caption("Gemini đã được cấu hình sẵn trên máy chủ.")
                configured_model = service_setting("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
                if st.session_state.get("configured_gemini_model") != configured_model:
                    st.session_state["global_gemini_model"] = configured_model
                    st.session_state["configured_gemini_model"] = configured_model
                gemini_model = st.text_input("Mô hình Gemini", key="global_gemini_model").strip()

    st.html(
        f'<div class="portal-hero">'
        f'<div class="portal-hero-left">'
        f'<div class="portal-eyebrow"><span></span> HÀ NỘI · ĐỐNG ĐA · THANH XUÂN · CẦU GIẤY</div>'
        f'<h1 class="portal-title">Thị trường phòng trọ</h1>'
        f'<p class="portal-subtitle">Theo dõi mặt bằng giá thuê, khả năng chi trả và chất lượng dữ liệu qua số liệu thực tế.</p>'
        f'</div>'
        f'<div class="portal-meta">'
        f'<span class="portal-badge verified">DỮ LIỆU THẬT</span>'
        f'<span class="portal-badge">{escape(batch["label"])}</span>'
        f'<span class="portal-badge">{len(rows):,} tin phân tích</span>'
        f'</div>'
        f'</div>'
    )
    reports, data = st.tabs(["Phân tích và nhận định thị trường", "Dữ liệu gốc"])
    with reports:
        try:
            render_bi_view(provider, default_url=superset_url, gemini_api_key=gemini_key,
                           gemini_model=gemini_model, batch_scope=scope)
        except DatabaseError as exc:
            st.error(str(exc))
    with data:
        if repository:
            try:
                render_database_explorer_view(repository, batch)
            except DatabaseError as exc:
                st.error(str(exc))
                if st.button("Thử tải lại dữ liệu gốc", key="database_raw_retry"):
                    st.rerun()
        else:
            render_data_explorer_view(batch_directory(DEFAULT_ROOT, batch) / "raw", batch_label=batch["label"])
    render_rag_chat_view(CsvChatService(), gemini_api_key=gemini_key, ui_context=scope)


if __name__ == "__main__":
    main()
