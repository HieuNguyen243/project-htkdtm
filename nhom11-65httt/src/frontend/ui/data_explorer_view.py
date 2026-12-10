"""Tab 4: Clean Data Explorer & Listing Quality Inspection view (TV1 clean dataset, 100% Read-only)."""

from __future__ import annotations

import json
from typing import Any

import streamlit as st

from config import AMENITIES, DATA_SOURCES, DISTRICTS, PRICE_BASIS_LABELS, ROOM_TYPES
from ui.components import (
    build_amenity_rows,
    count_missing_fields,
    format_deposit,
    format_fees_breakdown,
    format_price_with_basis,
    format_quality_flags,
    format_room_type,
    format_vnd,
    GEO_CONFIDENCE_LABELS,
    is_safe_http_url,
)


def render_data_explorer_view(all_listings: list[dict[str, Any]]) -> None:
    """Render Tab 4: 100% Read-only clean dataset explorer and deep listing detail inspection."""
    st.header("Tra cứu tin đăng")
    st.caption("Danh sách áp dụng bộ lọc ở thanh bên. Chọn một tin để xem giá, phí và chất lượng thông tin.")
    sel_flag = st.selectbox("Chất lượng thông tin", options=["Tất cả", "POSSIBLE_DUPLICATE", "MISSING_POSTED_AT", "CONTACT_REDACTED", "Đầy đủ thông tin"],
        format_func=lambda value: {"POSSIBLE_DUPLICATE": "Nghi trùng", "MISSING_POSTED_AT": "Thiếu ngày đăng", "CONTACT_REDACTED": "Đã ẩn liên hệ"}.get(value, value), key="exp_flag")
    filtered = all_listings
    if sel_flag == "POSSIBLE_DUPLICATE":
        filtered = [l for l in filtered if "POSSIBLE_DUPLICATE" in str(l.get("quality_flags") or "")]
    elif sel_flag == "MISSING_POSTED_AT":
        filtered = [l for l in filtered if "MISSING_POSTED_AT" in str(l.get("quality_flags") or "")]
    elif sel_flag == "CONTACT_REDACTED":
        filtered = [l for l in filtered if "CONTACT_REDACTED" in str(l.get("quality_flags") or "")]
    elif sel_flag == "Đầy đủ thông tin":
        filtered = [l for l in filtered if count_missing_fields(l) == 0]

    st.write(f"📊 Đang hiển thị **{len(filtered)}** / **{len(all_listings)}** tin hợp lệ:")

    # 2. Main Listings Table
    table_data = [
        {
            "Mã tin": l.get("listing_id"),
            "Tiêu đề": (l.get("title") or "")[:45] + ("..." if len(l.get("title") or "") > 45 else ""),
            "Quận": l.get("district"),
            "Phường": l.get("ward"),
            "Loại phòng": format_room_type(l.get("room_type", "")),
            "Diện tích": f"{l.get('area_m2')} m²" if l.get("area_m2") else "Chưa rõ",
            "Giá niêm yết": format_price_with_basis(l.get("rent_vnd_month"), l.get("price_basis", "room")),
            "Nguồn": l.get("source_name"),
            "Độ tin cậy vị trí": GEO_CONFIDENCE_LABELS.get(l.get("geo_confidence"), "Chưa rõ"),
        }
        for l in filtered
    ]
    st.dataframe(table_data, width="stretch", hide_index=True, height=390)

    st.divider()

    # 3. Deep Detail Inspection Section
    st.markdown("### Chi tiết tin đăng")
    if not filtered:
        st.info("Không có tin nào phù hợp với bộ lọc hiện tại.")
        return

    listing_ids = [l["listing_id"] for l in filtered]
    if st.session_state.get("inspect_listing_id") not in listing_ids:
        st.session_state.pop("inspect_listing_id", None)
    sel_id = st.selectbox("Chọn mã tin đăng để xem chi tiết toàn diện:", options=listing_ids, key="inspect_listing_id")
    target_listing = next((l for l in filtered if l["listing_id"] == sel_id), None)

    if not target_listing:
        return

    with st.container(border=True):
        st.markdown(f"#### 🏷️ Mã tin: `{target_listing.get('listing_id')}` — {target_listing.get('title')}")
        st.caption(f"Nguồn thu thập: **{target_listing.get('source_name')}** | Thu thập lúc: `{target_listing.get('collected_at')}` | Ngày đăng nguồn: `{target_listing.get('posted_date') or 'Chưa rõ'}`")

        # Column split
        d_col1, d_col2 = st.columns([1.2, 1])

        with d_col1:
            st.markdown("##### Chi phí & vị trí")
            st.write(f"- **Tiền thuê hàng tháng:** `{format_price_with_basis(target_listing.get('rent_vnd_month'), target_listing.get('price_basis', 'room'))}`")
            st.write(f"- **Tiền đặt cọc (tách biệt):** `{format_deposit(target_listing.get('deposit_vnd'), target_listing.get('deposit_months'))}`")
            st.write(f"- **Diện tích sử dụng:** `{target_listing.get('area_m2')} m²`" if target_listing.get("area_m2") else "- **Diện tích:** *Chưa có thông tin*")
            st.write(f"- **Địa chỉ chuẩn hóa:** {target_listing.get('address_clean')}")
            st.write(f"- **Phường / Quận:** {target_listing.get('ward')}, {target_listing.get('district')}")

            # Geo confidence
            geo_conf = target_listing.get("geo_confidence", "unknown")
            st.write(f"- **Độ tin cậy tọa độ:** `{geo_conf}` — *{GEO_CONFIDENCE_LABELS.get(geo_conf, 'Chưa rõ')}*")

            # Fees breakdown
            st.markdown("##### Phí phụ trội")
            fee_rows = format_fees_breakdown(target_listing.get("fees") or target_listing.get("fees_json"))
            fee_table = [{"Khoản phí": k, "Mức thu quy định": v} for k, v in fee_rows]
            st.table(fee_table)

        with d_col2:
            st.markdown("##### Tiện ích")
            amenity_rows = build_amenity_rows(target_listing.get("amenities") or target_listing.get("amenities_json"))
            am_table = [{"Tiện ích": k, "Trạng thái": v} for k, v in amenity_rows]
            st.table(am_table)

            # Quality flags & Source URL
            st.markdown("##### Chất lượng & nguồn tin")
            flags = format_quality_flags(target_listing.get("quality_flags") or target_listing.get("quality_flags_json"))
            if flags:
                st.warning("⚠️ **Các cờ chất lượng được ghi nhận:**\n- " + "\n- ".join(flags))
            else:
                st.success("✅ Bản ghi đạt chuẩn chất lượng dữ liệu cao (không gắn cờ cảnh báo).")

            raw_url = target_listing.get("source_url")
            if is_safe_http_url(raw_url):
                st.link_button("🌐 Mở liên kết nguồn gốc bài đăng", url=raw_url, type="secondary")
            else:
                st.caption("Liên kết nguồn gốc không khả dụng hoặc không đạt chuẩn an toàn HTTP.")
