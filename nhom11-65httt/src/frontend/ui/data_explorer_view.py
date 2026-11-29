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
    st.header("🔍 Tra cứu Dữ liệu Sạch & Kiểm tra Chất lượng Tin (TV1)")
    st.caption(
        "Khám phá toàn bộ tập dữ liệu đã qua quy trình ETL làm sạch nghiêm ngặt của **Thành viên 1 (Nguyễn Ngọc Hiếu)**. "
        "Giao diện hiển thị minh bạch 36 trường chuẩn, phân tách tiền thuê và tiền cọc, biểu phí phụ trội lồng và các cờ chất lượng."
    )

    # 1. Filters inside Tab 4
    with st.container(border=True):
        st.markdown("#### ⚙️ Bộ lọc tra cứu dữ liệu:")
        f_col1, f_col2, f_col3, f_col4 = st.columns(4)
        with f_col1:
            sel_district = st.selectbox("Quận:", options=["Tất cả"] + list(DISTRICTS), key="exp_district")
        with f_col2:
            sel_room_type = st.selectbox(
                "Loại phòng:",
                options=["Tất cả"] + list(ROOM_TYPES.keys()),
                format_func=lambda k: "Tất cả" if k == "Tất cả" else ROOM_TYPES.get(k, k),
                key="exp_room_type",
            )
        with f_col3:
            sel_basis = st.selectbox(
                "Cơ sở giá:",
                options=["Tất cả", "room", "person"],
                format_func=lambda b: "Tất cả" if b == "Tất cả" else PRICE_BASIS_LABELS.get(b, b),
                key="exp_basis",
            )
        with f_col4:
            sel_flag = st.selectbox(
                "Lọc theo cờ chất lượng:",
                options=["Tất cả", "POSSIBLE_DUPLICATE", "MISSING_POSTED_AT", "CONTACT_REDACTED", "Đầy đủ thông tin"],
                key="exp_flag",
            )

    # Apply filters
    filtered = all_listings
    if sel_district != "Tất cả":
        filtered = [l for l in filtered if l.get("district") == sel_district]
    if sel_room_type != "Tất cả":
        filtered = [l for l in filtered if l.get("room_type") == sel_room_type]
    if sel_basis != "Tất cả":
        filtered = [l for l in filtered if l.get("price_basis") == sel_basis]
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
            "Độ tin cậy vị trí": l.get("geo_confidence"),
        }
        for l in filtered
    ]
    st.dataframe(table_data, width="stretch", height=350)

    st.divider()

    # 3. Deep Detail Inspection Section
    st.markdown("### 🔎 Kiểm tra chi tiết 1 tin đăng (Read-only)")
    if not filtered:
        st.info("Không có tin nào phù hợp với bộ lọc hiện tại.")
        return

    listing_ids = [l["listing_id"] for l in filtered]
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
            st.markdown("##### 1. Chi phí & Vị trí")
            st.write(f"- **Tiền thuê hàng tháng:** `{format_price_with_basis(target_listing.get('rent_vnd_month'), target_listing.get('price_basis', 'room'))}`")
            st.write(f"- **Tiền đặt cọc (tách biệt):** `{format_deposit(target_listing.get('deposit_vnd'), target_listing.get('deposit_months'))}`")
            st.write(f"- **Diện tích sử dụng:** `{target_listing.get('area_m2')} m²`" if target_listing.get("area_m2") else "- **Diện tích:** *Chưa có thông tin*")
            st.write(f"- **Địa chỉ chuẩn hóa:** {target_listing.get('address_clean')}")
            st.write(f"- **Phường / Quận:** {target_listing.get('ward')}, {target_listing.get('district')}")

            # Geo confidence
            geo_conf = target_listing.get("geo_confidence", "unknown")
            st.write(f"- **Độ tin cậy tọa độ:** `{geo_conf}` — *{GEO_CONFIDENCE_LABELS.get(geo_conf, 'Chưa rõ')}*")

            # Fees breakdown
            st.markdown("##### 2. Biểu phí phụ trội (Điện, nước, dịch vụ):")
            fee_rows = format_fees_breakdown(target_listing.get("fees") or target_listing.get("fees_json"))
            fee_table = [{"Khoản phí": k, "Mức thu quy định": v} for k, v in fee_rows]
            st.table(fee_table)

        with d_col2:
            st.markdown("##### 3. Tiện ích trang bị (3 trạng thái chuẩn):")
            amenity_rows = build_amenity_rows(target_listing.get("amenities") or target_listing.get("amenities_json"))
            am_table = [{"Tiện ích": k, "Trạng thái": v} for k, v in amenity_rows]
            st.table(am_table)

            # Quality flags & Source URL
            st.markdown("##### 4. Kiểm định chất lượng & Nguồn tin:")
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
