"""Tab 2: original source records across collection runs and preserved snapshots."""
from __future__ import annotations

import hashlib
from html import escape
import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import streamlit as st

from config import PROJECT_DATA_DIR
from providers.collection_history import (
    CollectionHistory, RawObservation, export_csv, export_json, filter_observations,
    history_signature, load_collection_history,
)
from ui.components import is_safe_http_url


def database_observation(row) -> RawObservation:
    stamp = row.get("collected_at")
    return RawObservation(str(row["observation_id"]),row["batch_id"],row["source_name"],
        row.get("district") or "Chưa rõ",stamp.isoformat() if hasattr(stamp,"isoformat") else str(stamp or ""),
        row.get("source_artifact") or "",int(row.get("source_row_number") or 0)+1,dict(row["raw_data"]))


def render_database_explorer_view(repository, batch) -> None:
    batch_id = batch["id"]
    st.markdown('<div class="report-section-label">KHO DỮ LIỆU THU THẬP</div>', unsafe_allow_html=True)
    heading, refresh = st.columns([4, 1], vertical_alignment="center")
    heading.header("Dữ liệu gốc của đợt đã công bố")
    heading.caption("Đọc trực tiếp từ Supabase · Giữ nguyên giá trị và dấu vết nguồn thu thập")
    if refresh.button("Làm mới dữ liệu", key="history_refresh", icon=":material/refresh:", width="stretch"):
        st.session_state.pop("history_export_payload", None)
        st.rerun()
    previous_sources = st.session_state.get("history_sources", [])
    options = repository.get_raw_options(batch_id, previous_sources)
    with st.container(border=True, key="history_filters"):
        title, reset = st.columns([4, 1], vertical_alignment="center")
        title.markdown("**Bộ lọc tra cứu dữ liệu gốc**")
        reset.button("Đặt lại bộ lọc", on_click=_reset_history_filters, key="history_reset", icon=":material/restart_alt:", width="stretch")
        label, sources_control, district_control = st.columns([1.2, 1, 1])
        label.caption("ĐỢT ĐANG CHỌN")
        label.markdown(f"**{batch['label']}**")
        _valid_multiselect("history_sources", options["sources"])
        sources = sources_control.multiselect("Nguồn tin", options["sources"], key="history_sources", placeholder="Tất cả nguồn")
        if sources != previous_sources:
            options = repository.get_raw_options(batch_id, sources)
        _valid_multiselect("history_districts", options["districts"])
        districts = district_control.multiselect("Khu vực (quận)", options["districts"], key="history_districts", placeholder="Tất cả khu vực")
        search = st.text_input("Tìm kiếm từ khóa", key="history_search", max_chars=300,
                               placeholder="Mã tin, tiêu đề, địa chỉ hoặc nội dung…")
    filters = {"sources": sources, "districts": districts, "query": search}
    summary = repository.get_raw_summary(batch_id, filters)
    scope = json.dumps([batch.get("cache_token", batch_id), filters], sort_keys=True, ensure_ascii=False)
    if st.session_state.get("history_filter_scope") != scope:
        st.session_state["history_page"] = 1
        st.session_state["history_filter_scope"] = scope
        st.session_state.pop("history_export_payload", None)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Bản ghi đang chọn", f"{summary['count']:,}", help=f"Trong {batch['raw_count']:,} quan sát gốc trong phạm vi")
    m2.metric("Đợt thu thập", 1)
    m3.metric("Nguồn tin", summary["sources"])
    m4.metric("Khu vực", summary["districts"])
    if not summary["count"]:
        st.info("Không có bản ghi khớp bộ lọc. Hãy xóa từ khóa hoặc đặt lại phạm vi tra cứu.")
        return
    with st.container(border=True, key="history_records"):
        rec_head, export_col = st.columns([3.2, 1.3], vertical_alignment="center")
        rec_head.subheader("Bản ghi từ nguồn")
        if export_col.button("Xuất dữ liệu đã lọc", key="history_prepare_export", icon=":material/ios_share:", width="stretch"):
            complete = [database_observation(r) for r in repository.export_raw(batch_id, filters)]
            st.session_state["history_export_payload"] = {"scope": scope, "csv": export_csv(complete), "json": export_json(complete), "count": len(complete)}
        payload = st.session_state.get("history_export_payload")
        if payload and payload["scope"] == scope:
            csv_action, json_action, dl_info = st.columns([1, 1, 2.5], vertical_alignment="center")
            csv_action.download_button("Tải CSV", payload["csv"], file_name=f"{batch_id}_raw.csv", mime="text/csv", key="history_csv", icon=":material/download:", width="stretch")
            json_action.download_button("Tải JSON", payload["json"], file_name=f"{batch_id}_raw.json", mime="application/json", key="history_json", icon=":material/download:", width="stretch")
            dl_info.caption(f"Sẵn sàng tải {payload['count']:,} bản ghi khớp bộ lọc.")
        all_columns = options["columns"]
        defaults = [n for n in ["listing_id", "title", "price_raw", "area_m2", "posted_at", "collected_at"] if n in all_columns]
        _valid_multiselect("history_columns", all_columns)
        columns = st.multiselect("Cột dữ liệu gốc hiển thị", all_columns, default=defaults,
                                 format_func=lambda n: COLUMN_LABELS.get(n, n), key="history_columns")
        tools, jump, previous, following = st.columns([1.8, 1.2, 1, 1], vertical_alignment="bottom")
        size = tools.selectbox("Số dòng mỗi trang", [25, 50, 100], key="history_page_size")
        if st.session_state.get("history_size") != size:
            st.session_state["history_page"] = 1
            st.session_state["history_size"] = size
        pages = max(1, (summary["count"] + size - 1) // size)
        if st.session_state.get("history_page", 1) > pages:
            st.session_state["history_page"] = 1
        page = jump.number_input("Trang", min_value=1, max_value=pages, step=1, key="history_page")
        previous.button("Trang trước", key="history_previous", icon=":material/chevron_left:", disabled=page <= 1, on_click=_move_page, args=(-1, pages), width="stretch")
        following.button("Trang sau", key="history_next", icon=":material/chevron_right:", disabled=page >= pages, on_click=_move_page, args=(1, pages), width="stretch")
        page_result = repository.get_raw_page(batch_id, filters, limit=size, page=page)
        records = [database_observation(r) for r in page_result["rows"]]
        frame = pd.DataFrame([{"_collection_source": r.source, "_collection_district": r.district,
                               **{name: r.values.get(name, "") for name in columns}} for r in records], dtype=str)
        table_key = hashlib.sha256((scope + str(page) + json.dumps(columns)).encode()).hexdigest()[:16]
        column_config = {n: st.column_config.TextColumn(COLUMN_LABELS.get(n, n)) for n in columns}
        column_config.update({"_collection_source": st.column_config.TextColumn("Nguồn tin"),
                              "_collection_district": st.column_config.TextColumn("Khu vực")})
        selection = st.dataframe(frame, column_config=column_config, width="stretch", height=420, hide_index=True,
                                 on_select="rerun", selection_mode="single-row", key=f"history_table_{table_key}")
        start = (page - 1) * size
        st.caption(f"Đang xem {start + 1}–{start + len(records)} / {summary['count']:,} bản ghi · Trang {page}/{pages} · Chọn một dòng để xem chi tiết.")
    selected_rows = selection.selection.rows
    if selected_rows and 0 <= selected_rows[0] < len(records):
        detail = repository.get_raw_detail(batch_id, int(records[selected_rows[0]].key))
        _detail(database_observation(detail), {batch_id: SimpleNamespace(label=batch["label"])})
    st.caption("Dữ liệu gốc giữ nguyên tin trùng tại nguồn; các bản ghi bị loại nằm ngoài tập báo cáo BI.")

COLUMN_LABELS = {
    "listing_id": "Mã tin gốc", "title": "Tiêu đề", "price_raw": "Giá tại nguồn",
    "rent_vnd_month": "Giá tháng (gốc)", "area_m2": "Diện tích (gốc)",
    "collected_at": "Thời gian thu thập (gốc)", "source_name": "Nguồn (gốc)",
    "posted_at": "Ngày đăng tại nguồn", "posted_date": "Ngày đăng tại nguồn",
    "district": "Quận (gốc)", "ward": "Phường (gốc)", "source_url": "Liên kết nguồn",
    "description_clean": "Nội dung đã lưu", "price_basis": "Cơ sở giá (gốc)",
}


@st.cache_data(max_entries=4, show_spinner=False)
def _cached_history(root: str, signature: tuple) -> CollectionHistory:
    # The complete file signature invalidates the cache when a snapshot appears,
    # disappears or changes. Nothing in the source directory is written here.
    return load_collection_history(Path(root))


def _reset_history_filters() -> None:
    for key, value in (("history_batch", None), ("history_sources", []), ("history_districts", []),
                       ("history_search", ""), ("history_page", 1)):
        st.session_state[key] = value


def _move_page(delta: int, maximum: int) -> None:
    st.session_state["history_page"] = min(maximum, max(1, st.session_state.get("history_page", 1) + delta))


def _valid_multiselect(key: str, options: list[str]) -> None:
    current = st.session_state.get(key, [])
    if any(value not in options for value in current):
        st.session_state[key] = [value for value in current if value in options]


def _detail(record: RawObservation, batches: dict) -> None:
    with st.container(border=True, key="history_detail"):
        d_head, d_link = st.columns([4, 1], vertical_alignment="center")
        d_head.subheader("Chi tiết bản ghi gốc")
        title = record.values.get("title") or record.values.get("listing_id") or "Bản ghi không có tiêu đề"
        d_head.markdown(f"**{title}**")
        url = record.values.get("source_url", "").strip()
        if is_safe_http_url(url):
            d_link.link_button("Mở tin gốc", url, icon=":material/open_in_new:", width="stretch")

        content, provenance = st.columns([1.5, 1], gap="large")
        with content:
            st.markdown("**Nội dung mô tả từ nguồn**")
            description = record.values.get("description_clean") or record.values.get("description") or ""
            if description:
                st.text(description)
            else:
                st.caption("Tệp nguồn không có nội dung mô tả.")
        with provenance:
            st.markdown("**Thông tin quan sát**")
            batch_lbl = batches[record.batch_id].label
            st.html(
                '<div class="raw-detail-meta">'
                f'<div class="raw-detail-row"><span class="raw-detail-key">Nguồn tin</span><span class="raw-detail-val">{escape(str(record.source))}</span></div>'
                f'<div class="raw-detail-row"><span class="raw-detail-key">Khu vực</span><span class="raw-detail-val">{escape(str(record.district))}</span></div>'
                f'<div class="raw-detail-row"><span class="raw-detail-key">Đợt thu thập</span><span class="raw-detail-val">{escape(str(batch_lbl))}</span></div>'
                '</div>'
            )
            st.caption(f"Tệp: {record.artifact} · Hàng CSV: {record.csv_row} (tính cả tiêu đề)")
        with st.expander("Toàn bộ trường dữ liệu gốc", expanded=True):
            st.json(record.values, expanded=False)


def render_data_explorer_view(data_dir: Path = PROJECT_DATA_DIR, batch_label: str | None = None) -> None:
    st.markdown('<div class="report-section-label">KHO DỮ LIỆU THU THẬP</div>', unsafe_allow_html=True)
    heading, refresh = st.columns([4, 1], vertical_alignment="center")
    with heading:
        st.header("Dữ liệu gốc qua các lần thu thập")
        st.caption("Tra cứu các quan sát trước chuẩn hóa · Giữ giá trị tại nguồn và thông tin tệp gốc")
    with refresh:
        if st.button("Làm mới danh mục", icon=":material/refresh:", width="stretch", key="history_refresh"):
            _cached_history.clear()
            st.rerun()

    root = Path(data_dir).resolve()
    history = _cached_history(str(root), history_signature(root))
    if history.issues:
        with st.expander(f"Cần kiểm tra {len(history.issues)} vấn đề tệp nguồn"):
            for issue in history.issues:
                st.warning(issue)
    if not history.records:
        st.info("Chưa có bản ghi nguồn để tra cứu. Cần có tệp *_rooms.csv, *_rooms_historical.csv hoặc bản gốc trong thư mục raw của snapshot.")
        return

    batches = {batch.id: batch for batch in history.batches}
    if any(batch.kind == "simulation" for batch in history.batches):
        st.warning("Dữ liệu trong kho này là mô phỏng. Mốc snapshot là ngày giả định; collected_at/generated_at ghi thời điểm tạo dữ liệu thực tế.", icon=":material/science:")
    batch_options = [None] + list(batches)
    if st.session_state.get("history_batch") not in batch_options:
        st.session_state["history_batch"] = None
    with st.container(border=True, key="history_filters"):
        top, reset = st.columns([4, 1], vertical_alignment="center")
        top.markdown("**Bộ lọc tra cứu dữ liệu gốc**")
        reset.button("Đặt lại bộ lọc", on_click=_reset_history_filters, icon=":material/restart_alt:", width="stretch", key="history_reset")
        c1, c2, c3 = st.columns([1.2, 1, 1])
        if batch_label:
            c1.caption("ĐỢT ĐANG CHỌN")
            c1.markdown(f"**{batch_label}**")
            batch_id = None
        else:
            batch_id = c1.selectbox("Đợt thu thập", batch_options,
                                   format_func=lambda value: batches[value].label if value else "Tất cả đợt thu thập",
                                   key="history_batch")
        in_batch = filter_observations(history.records, batch_id=batch_id)
        sources = sorted({record.source for record in in_batch})
        _valid_multiselect("history_sources", sources)
        selected_sources = c2.multiselect("Nguồn tin", sources, placeholder="Tất cả nguồn", key="history_sources")
        in_source = filter_observations(in_batch, sources=selected_sources)
        districts = sorted({record.district for record in in_source})
        _valid_multiselect("history_districts", districts)
        selected_districts = c3.multiselect("Khu vực (quận)", districts, placeholder="Tất cả khu vực", key="history_districts")
        search = st.text_input("Tìm kiếm từ khóa", placeholder="Mã tin, tiêu đề, địa chỉ hoặc nội dung…",
                               key="history_search", max_chars=300)
    records = filter_observations(in_source, districts=selected_districts, query=search)
    if any(batch.kind == "timestamp" for batch in history.batches):
        st.caption("Tệp cũ chưa có mã đợt riêng: các nhóm thời gian được xác định từ collected_at, không phải ngày xử lý ETL. Thời gian hiển thị theo giờ Việt Nam (UTC+7).")
    if any(batch.kind == "unknown" for batch in history.batches):
        st.caption("Một số bản ghi thiếu mã đợt hoặc thời gian có múi giờ; chúng được tách thành nhóm Chưa rõ đợt.")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Bản ghi đang chọn", f"{len(records):,}", help=f"Trong tổng số {len(history.records):,} quan sát gốc đã lưu")
    m2.metric("Nhóm thời gian ghi nhận" if batch_label else "Đợt / nhóm thu thập", len({r.batch_id for r in records}))
    m3.metric("Nguồn tin", len({r.source for r in records}))
    m4.metric("Khu vực", len({r.district for r in records}))
    if not records:
        st.info("Không có bản ghi khớp bộ lọc. Hãy xóa từ khóa hoặc đặt lại phạm vi tra cứu.")
        return

    with st.container(border=True, key="history_records"):
        st.subheader("Bản ghi từ nguồn")
        summary, csv_action, json_action = st.columns([3, 1, 1], vertical_alignment="center")
        summary.caption(f"{len(records):,} / {len(history.records):,} quan sát · Có thể gồm tin lịch sử và tin trùng")
        csv_action.download_button("Tải CSV", export_csv(records), file_name="du_lieu_goc_da_loc.csv",
                                   mime="text/csv", icon=":material/download:", width="stretch", key="history_csv")
        json_action.download_button("Tải JSON", export_json(records), file_name="du_lieu_goc_da_loc.json",
                                    mime="application/json", icon=":material/download:", width="stretch", key="history_json")
        all_columns = list(dict.fromkeys(name for record in records for name in record.values))
        defaults = [name for name in ("listing_id", "title", "price_raw" if "price_raw" in all_columns else "rent_vnd_month", "area_m2", "posted_at", "snapshot_at" if "snapshot_at" in all_columns else "collected_at") if name in all_columns]
        if not defaults:
            defaults = all_columns[:5]
        _valid_multiselect("history_columns", all_columns)
        columns = st.multiselect("Cột dữ liệu gốc hiển thị", all_columns, default=defaults,
                                 format_func=lambda name: COLUMN_LABELS.get(name, name), key="history_columns")
        tools, jump, previous, following = st.columns([2, 1, 1, 1], vertical_alignment="bottom")
        size = tools.selectbox("Số dòng mỗi trang", [25, 50, 100], key="history_page_size")
        scope = json.dumps([batch_id, selected_sources, selected_districts, search, size], ensure_ascii=False)
        if st.session_state.get("history_scope") != scope:
            st.session_state["history_page"] = 1
            st.session_state["history_scope"] = scope
        pages = max(1, (len(records) + size - 1) // size)
        if st.session_state.get("history_page", 1) > pages:
            st.session_state["history_page"] = 1
        page = jump.number_input("Trang", min_value=1, max_value=pages, step=1, key="history_page")
        previous.button("Trang trước", icon=":material/chevron_left:", width="stretch", disabled=page <= 1,
                        on_click=_move_page, args=(-1, pages), key="history_previous")
        following.button("Trang sau", icon=":material/chevron_right:", width="stretch", disabled=page >= pages,
                         on_click=_move_page, args=(1, pages), key="history_next")
        start = (page - 1) * size
        current_page = records[start:start + size]
        table = [{
            "_collection_batch": batches[record.batch_id].label.rsplit(" · ", 1)[0],
            "_collection_source": record.source, "_collection_district": record.district,
            **{name: record.values.get(name, "") for name in columns},
        } for record in current_page]
        # All original fields remain strings: leading zeros and raw price text
        # must not be converted by Pandas or the grid.
        frame = pd.DataFrame(table, dtype=str)
        table_key = hashlib.sha256(("".join(r.key for r in current_page) + json.dumps(columns)).encode()).hexdigest()[:16]
        config = {name: st.column_config.TextColumn(COLUMN_LABELS.get(name, name)) for name in columns}
        config.update({
            "_collection_batch": st.column_config.TextColumn("Đợt thu thập", width="medium"),
            "_collection_source": st.column_config.TextColumn("Nguồn tin"),
            "_collection_district": st.column_config.TextColumn("Khu vực"),
        })
        selection = st.dataframe(frame, column_config=config, width="stretch", height=420, hide_index=True,
                                 on_select="rerun", selection_mode="single-row", key=f"history_table_{table_key}")
        st.caption(f"Đang xem {start + 1}–{min(start + size, len(records))} / {len(records):,} bản ghi · Trang {page}/{pages} · Chọn một dòng để xem chi tiết.")
    selected_rows = selection.selection.rows
    if selected_rows and 0 <= selected_rows[0] < len(current_page):
        _detail(current_page[selected_rows[0]], batches)

    with st.expander("Nguồn dữ liệu và cách xác định lịch sử"):
        st.write("Chỉ đọc tệp xuất gốc của các nguồn và bản gốc được lưu trong snapshot. Không dùng listings.csv hoặc listings_all.csv làm dữ liệu gốc.")
        st.caption("Một tin được quan sát ở hai thời điểm vẫn là hai bản ghi. Bản sao giống hệt giữa tệp hiện tại và snapshot chỉ hiển thị một lần; tin trùng có sẵn trong cùng tệp vẫn được giữ.")
        if history.copied_records:
            st.caption(f"Đã bỏ qua {history.copied_records:,} bản sao giữa các tệp/snapshot.")
        st.write("Các tệp đang được sử dụng:")
        st.text("\n".join(history.files))
        st.caption("Những lần thu thập đã bị ghi đè và không lưu bản gốc không thể khôi phục từ dữ liệu hiện tại.")
