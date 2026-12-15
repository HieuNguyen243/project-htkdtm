"""Tab 2: Clean, simple source listing explorer across published batches."""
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


COLUMN_LABELS = {
    "listing_id": "Mã tin",
    "title": "Tiêu đề tin",
    "price_raw": "Giá niêm yết",
    "rent_vnd_month": "Giá (VNĐ/tháng)",
    "area_m2": "Diện tích (m²)",
    "collected_at": "Thời gian thu thập",
    "source_name": "Nguồn",
    "posted_at": "Ngày đăng",
    "posted_date": "Ngày đăng",
    "district": "Quận",
    "ward": "Phường",
    "address": "Địa chỉ",
    "source_url": "Liên kết gốc",
    "description_clean": "Mô tả",
    "price_basis": "Đơn vị tính giá",
}


def database_observation(row) -> RawObservation:
    stamp = row.get("collected_at")
    return RawObservation(
        str(row["observation_id"]),
        row["batch_id"],
        row["source_name"],
        row.get("district") or "Chưa rõ",
        stamp.isoformat() if hasattr(stamp, "isoformat") else str(stamp or ""),
        row.get("source_artifact") or "",
        int(row.get("source_row_number") or 0) + 1,
        dict(row["raw_data"]),
    )


def render_database_explorer_view(repository, batch) -> None:
    batch_id = batch["id"]
    heading, refresh = st.columns([4.2, 0.8], vertical_alignment="center")
    heading.header("Tra cứu tin đăng gốc")
    heading.caption("Tìm kiếm, lọc và bấm vào từng dòng để xem chi tiết nội dung thu thập từ nguồn.")
    if refresh.button("Làm mới", key="history_refresh", icon=":material/refresh:", width="stretch"):
        st.session_state.pop("history_export_payload", None)
        st.rerun()

    previous_sources = st.session_state.get("history_sources", [])
    options = repository.get_raw_options(batch_id, previous_sources)
    with st.container(border=True, key="history_filters"):
        s_col, src_col, dist_col, rst_col = st.columns([2.2, 1.1, 1.1, 0.8], vertical_alignment="bottom")
        search = s_col.text_input(
            "Tìm kiếm",
            key="history_search",
            max_chars=300,
            placeholder="Nhập tiêu đề, địa chỉ hoặc mã tin…",
        )
        _valid_multiselect("history_sources", options["sources"])
        sources = src_col.multiselect("Nguồn tin", options["sources"], key="history_sources", placeholder="Tất cả nguồn")
        if sources != previous_sources:
            options = repository.get_raw_options(batch_id, sources)
        _valid_multiselect("history_districts", options["districts"])
        districts = dist_col.multiselect("Quận", options["districts"], key="history_districts", placeholder="Tất cả quận")
        rst_col.button("Xóa lọc", on_click=_reset_history_filters, key="history_reset", icon=":material/close:", width="stretch")

    filters = {"sources": sources, "districts": districts, "query": search}
    summary = repository.get_raw_summary(batch_id, filters)
    scope = json.dumps([batch.get("cache_token", batch_id), filters], sort_keys=True, ensure_ascii=False)
    if st.session_state.get("history_filter_scope") != scope:
        st.session_state["history_page"] = 1
        st.session_state["history_filter_scope"] = scope
        st.session_state.pop("history_export_payload", None)

    m1, m2, m3 = st.columns(3)
    m1.metric("Tin tìm thấy", f"{summary['count']:,}", help=f"Trong tổng {batch['raw_count']:,} tin thu thập")
    m2.metric("Nguồn dữ liệu", summary["sources"])
    m3.metric("Khu vực (Quận)", summary["districts"])
    if not summary["count"]:
        st.info("Không tìm thấy tin nào phù hợp. Hãy xóa từ khóa hoặc đặt lại bộ lọc.")
        return

    with st.container(border=True, key="history_records"):
        rec_head, col_picker, export_col = st.columns([3.0, 1.0, 1.2], vertical_alignment="center")
        rec_head.subheader("Danh sách tin đăng")

        all_columns = options["columns"]
        defaults = [n for n in ["listing_id", "title", "price_raw", "area_m2", "posted_at"] if n in all_columns]
        if not defaults:
            defaults = all_columns[:5]
        _valid_multiselect("history_columns", all_columns)
        with col_picker:
            with st.popover("Chọn cột", icon=":material/view_column:", width="stretch"):
                columns = st.multiselect(
                    "Các cột hiển thị trong bảng",
                    all_columns,
                    default=defaults,
                    format_func=lambda n: COLUMN_LABELS.get(n, n),
                    key="history_columns",
                )

        if export_col.button("Xuất dữ liệu", key="history_prepare_export", icon=":material/ios_share:", width="stretch"):
            complete = [database_observation(r) for r in repository.export_raw(batch_id, filters)]
            st.session_state["history_export_payload"] = {
                "scope": scope,
                "csv": export_csv(complete),
                "json": export_json(complete),
                "count": len(complete),
            }
        payload = st.session_state.get("history_export_payload")
        if payload and payload["scope"] == scope:
            dl_info, csv_action, json_action = st.columns([2.6, 1.2, 1.2], vertical_alignment="center")
            dl_info.caption(f"Sẵn sàng tải xuống toàn bộ {payload['count']:,} tin khớp bộ lọc:")
            csv_action.download_button("Tải CSV", payload["csv"], file_name=f"{batch_id}_raw.csv", mime="text/csv", key="history_csv", icon=":material/download:", width="stretch")
            json_action.download_button("Tải JSON", payload["json"], file_name=f"{batch_id}_raw.json", mime="application/json", key="history_json", icon=":material/download:", width="stretch")

        size = st.session_state.get("history_page_size", 25)
        pages = max(1, (summary["count"] + size - 1) // size)
        page = min(pages, max(1, st.session_state.get("history_page", 1)))

        page_result = repository.get_raw_page(batch_id, filters, limit=size, page=page)
        records = [database_observation(r) for r in page_result["rows"]]
        frame = pd.DataFrame(
            [
                {
                    "_collection_source": r.source,
                    "_collection_district": r.district,
                    **{name: r.values.get(name, "") for name in columns},
                }
                for r in records
            ],
            dtype=str,
        )
        table_key = hashlib.sha256((scope + str(page) + json.dumps(columns)).encode()).hexdigest()[:16]
        column_config = {n: st.column_config.TextColumn(COLUMN_LABELS.get(n, n)) for n in columns}
        column_config.update({
            "_collection_source": st.column_config.TextColumn("Nguồn tin"),
            "_collection_district": st.column_config.TextColumn("Quận"),
        })
        selection = st.dataframe(
            frame,
            column_config=column_config,
            width="stretch",
            height=410,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            key=f"history_table_{table_key}",
        )

        # Clean bottom pagination footer
        start = (page - 1) * size
        info_col, tools, jump, previous, following = st.columns([2.2, 1.0, 0.9, 0.9, 0.9], vertical_alignment="bottom")
        info_col.caption(f"Đang xem {start + 1}–{start + len(records)} / {summary['count']:,} tin · Trang {page}/{pages} (chọn 1 dòng để xem chi tiết)")
        st.session_state.setdefault("history_size", size)
        size_new = tools.selectbox("Số dòng", [25, 50, 100], key="history_page_size", label_visibility="collapsed")
        if st.session_state.get("history_size") != size_new:
            st.session_state["history_page"] = 1
            st.session_state["history_size"] = size_new
            st.rerun()
        if st.session_state.get("history_page", 1) > pages:
            st.session_state["history_page"] = 1
        jump.number_input("Trang", min_value=1, max_value=pages, step=1, key="history_page", label_visibility="collapsed")
        previous.button("Trước", key="history_previous", icon=":material/chevron_left:", disabled=page <= 1, on_click=_move_page, args=(-1, pages), width="stretch")
        following.button("Sau", key="history_next", icon=":material/chevron_right:", disabled=page >= pages, on_click=_move_page, args=(1, pages), width="stretch")

    selected_rows = selection.selection.rows
    if selected_rows and 0 <= selected_rows[0] < len(records):
        detail = repository.get_raw_detail(batch_id, int(records[selected_rows[0]].key))
        _detail(database_observation(detail), {batch_id: SimpleNamespace(label=batch["label"])})


@st.cache_data(max_entries=4, show_spinner=False)
def _cached_history(root: str, signature: tuple) -> CollectionHistory:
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

        content, provenance = st.columns([1.45, 1], gap="large")
        with content:
            st.markdown("**Nội dung mô tả**")
            description = record.values.get("description_clean") or record.values.get("description") or ""
            if description:
                safe_desc = escape(description).replace("\n", "<br>")
                st.html(f'<div class="raw-desc-box">{safe_desc}</div>')
            else:
                st.caption("Tin đăng không có mô tả chi tiết.")
        with provenance:
            st.markdown("**Thông tin tóm tắt**")
            batch_lbl = batches[record.batch_id].label
            price_val = record.values.get("price_raw") or record.values.get("rent_vnd_month") or "Chưa rõ"
            area_val = record.values.get("area_m2") or "Chưa rõ"
            if area_val != "Chưa rõ" and "m" not in str(area_val).lower():
                area_val = f"{area_val} m²"
            st.html(
                '<div class="raw-detail-meta">'
                f'<div class="raw-detail-row"><span class="raw-detail-key">Giá tại nguồn</span><span class="raw-detail-val">{escape(str(price_val))}</span></div>'
                f'<div class="raw-detail-row"><span class="raw-detail-key">Diện tích</span><span class="raw-detail-val">{escape(str(area_val))}</span></div>'
                f'<div class="raw-detail-row"><span class="raw-detail-key">Khu vực</span><span class="raw-detail-val">{escape(str(record.district))}</span></div>'
                f'<div class="raw-detail-row"><span class="raw-detail-key">Nguồn tin</span><span class="raw-detail-val">{escape(str(record.source))}</span></div>'
                f'<div class="raw-detail-row"><span class="raw-detail-key">Đợt thu thập</span><span class="raw-detail-val">{escape(str(batch_lbl))}</span></div>'
                '</div>'
            )
            st.caption(f"Tệp: {record.artifact} · Hàng CSV: {record.csv_row} (tính cả tiêu đề)")
        with st.expander("Xem dữ liệu thô đầy đủ (JSON)", expanded=False):
            st.json(record.values, expanded=False)


def render_data_explorer_view(data_dir: Path = PROJECT_DATA_DIR, batch_label: str | None = None) -> None:
    heading, refresh = st.columns([4.2, 0.8], vertical_alignment="center")
    heading.header("Tra cứu tin đăng gốc")
    heading.caption("Tìm kiếm, lọc và bấm vào từng dòng để xem chi tiết nội dung thu thập từ nguồn.")
    if refresh.button("Làm mới", icon=":material/refresh:", width="stretch", key="history_refresh"):
        _cached_history.clear()
        st.rerun()

    root = Path(data_dir).resolve()
    history = _cached_history(str(root), history_signature(root))
    if history.issues:
        with st.expander(f"Cần kiểm tra {len(history.issues)} vấn đề tệp nguồn"):
            for issue in history.issues:
                st.warning(issue)
    if not history.records:
        st.info("Chưa có bản ghi nguồn để tra cứu.")
        return

    batches = {batch.id: batch for batch in history.batches}
    if any(batch.kind == "simulation" for batch in history.batches):
        st.warning("Dữ liệu trong kho này là mô phỏng.", icon=":material/science:")
    batch_options = [None] + list(batches)
    if st.session_state.get("history_batch") not in batch_options:
        st.session_state["history_batch"] = None

    with st.container(border=True, key="history_filters"):
        if batch_label:
            batch_id = None
            s_col, src_col, dist_col, rst_col = st.columns([2.2, 1.1, 1.1, 0.8], vertical_alignment="bottom")
        else:
            b_col, src_col, dist_col, rst_col = st.columns([1.4, 1.1, 1.1, 0.8], vertical_alignment="bottom")
            batch_id = b_col.selectbox(
                "Đợt thu thập",
                batch_options,
                format_func=lambda value: batches[value].label if value else "Tất cả đợt thu thập",
                key="history_batch",
            )
        in_batch = filter_observations(history.records, batch_id=batch_id)
        sources = sorted({record.source for record in in_batch})
        _valid_multiselect("history_sources", sources)
        selected_sources = src_col.multiselect("Nguồn tin", sources, placeholder="Tất cả nguồn", key="history_sources")
        in_source = filter_observations(in_batch, sources=selected_sources)
        districts = sorted({record.district for record in in_source})
        _valid_multiselect("history_districts", districts)
        selected_districts = dist_col.multiselect("Quận", districts, placeholder="Tất cả quận", key="history_districts")
        rst_col.button("Xóa lọc", on_click=_reset_history_filters, icon=":material/close:", width="stretch", key="history_reset")
        if batch_label:
            search = s_col.text_input("Tìm kiếm", placeholder="Nhập tiêu đề, địa chỉ hoặc mã tin…", key="history_search", max_chars=300)
        else:
            search = st.text_input("Tìm kiếm", placeholder="Nhập tiêu đề, địa chỉ hoặc mã tin…", key="history_search", max_chars=300)

    records = filter_observations(in_source, districts=selected_districts, query=search)

    m1, m2, m3 = st.columns(3)
    m1.metric("Tin tìm thấy", f"{len(records):,}", help=f"Trong tổng số {len(history.records):,} tin thu thập")
    m2.metric("Nguồn dữ liệu", len({r.source for r in records}))
    m3.metric("Khu vực (Quận)", len({r.district for r in records}))
    if not records:
        st.info("Không tìm thấy tin nào phù hợp. Hãy xóa từ khóa hoặc đặt lại bộ lọc.")
        return

    with st.container(border=True, key="history_records"):
        rec_head, col_picker, csv_action, json_action = st.columns([2.6, 1.0, 0.9, 0.9], vertical_alignment="center")
        rec_head.subheader("Danh sách tin đăng")

        all_columns = list(dict.fromkeys(name for record in records for name in record.values))
        defaults = [
            name for name in ("listing_id", "title", "price_raw" if "price_raw" in all_columns else "rent_vnd_month", "area_m2", "posted_at")
            if name in all_columns
        ]
        if not defaults:
            defaults = all_columns[:5]
        _valid_multiselect("history_columns", all_columns)
        with col_picker:
            with st.popover("Chọn cột", icon=":material/view_column:", width="stretch"):
                columns = st.multiselect(
                    "Các cột hiển thị trong bảng",
                    all_columns,
                    default=defaults,
                    format_func=lambda name: COLUMN_LABELS.get(name, name),
                    key="history_columns",
                )
        csv_action.download_button("CSV", export_csv(records), file_name="du_lieu_goc_da_loc.csv",
                                   mime="text/csv", icon=":material/download:", width="stretch", key="history_csv")
        json_action.download_button("JSON", export_json(records), file_name="du_lieu_goc_da_loc.json",
                                    mime="application/json", icon=":material/download:", width="stretch", key="history_json")

        size = st.session_state.get("history_page_size", 25)
        scope = json.dumps([batch_id, selected_sources, selected_districts, search, size], ensure_ascii=False)
        if st.session_state.get("history_scope") != scope:
            st.session_state["history_page"] = 1
            st.session_state["history_scope"] = scope
        pages = max(1, (len(records) + size - 1) // size)
        page = min(pages, max(1, st.session_state.get("history_page", 1)))
        start = (page - 1) * size
        current_page = records[start:start + size]
        table = [
            {
                "_collection_batch": batches[record.batch_id].label.rsplit(" · ", 1)[0],
                "_collection_source": record.source,
                "_collection_district": record.district,
                **{name: record.values.get(name, "") for name in columns},
            }
            for record in current_page
        ]
        # Keep raw string representation for prices and IDs.
        frame = pd.DataFrame(table, dtype=str)
        table_key = hashlib.sha256(("".join(r.key for r in current_page) + json.dumps(columns)).encode()).hexdigest()[:16]
        config = {name: st.column_config.TextColumn(COLUMN_LABELS.get(name, name)) for name in columns}
        config.update({
            "_collection_batch": st.column_config.TextColumn("Đợt thu thập", width="medium"),
            "_collection_source": st.column_config.TextColumn("Nguồn tin"),
            "_collection_district": st.column_config.TextColumn("Quận"),
        })
        selection = st.dataframe(
            frame,
            column_config=config,
            width="stretch",
            height=410,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            key=f"history_table_{table_key}",
        )

        # Clean bottom pagination footer
        info_col, tools, jump, previous, following = st.columns([2.2, 1.0, 0.9, 0.9, 0.9], vertical_alignment="bottom")
        info_col.caption(f"Đang xem {start + 1}–{min(start + size, len(records))} / {len(records):,} tin · Trang {page}/{pages} (chọn 1 dòng để xem chi tiết)")
        size_new = tools.selectbox("Số dòng", [25, 50, 100], key="history_page_size", label_visibility="collapsed")
        if size_new != size:
            st.session_state["history_page"] = 1
            st.rerun()
        if st.session_state.get("history_page", 1) > pages:
            st.session_state["history_page"] = 1
        jump.number_input("Trang", min_value=1, max_value=pages, step=1, key="history_page", label_visibility="collapsed")
        previous.button("Trước", icon=":material/chevron_left:", width="stretch", disabled=page <= 1,
                        on_click=_move_page, args=(-1, pages), key="history_previous")
        following.button("Sau", icon=":material/chevron_right:", width="stretch", disabled=page >= pages,
                         on_click=_move_page, args=(1, pages), key="history_next")

    selected_rows = selection.selection.rows
    if selected_rows and 0 <= selected_rows[0] < len(current_page):
        _detail(current_page[selected_rows[0]], batches)
