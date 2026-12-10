"""Market overview computed from the active data slice."""
from __future__ import annotations

from statistics import median

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from config import DEFAULT_SUPERSET_URL, SUPERSET_DASHBOARDS
from providers.supabase_provider import SupabaseProvider
from ui.components import check_superset_health, format_vnd, is_safe_http_url


def render_bi_view(supabase_provider: SupabaseProvider, default_url: str = DEFAULT_SUPERSET_URL) -> None:
    rows = supabase_provider.get_listings_list()
    room_rows = [r for r in rows if r.get("price_basis") == "room" and (r.get("rent_vnd_month") or 0) > 0]
    aff = supabase_provider.get_affordability_stats()
    quality = supabase_provider.get_data_quality_stats()
    rents = [float(r["rent_vnd_month"]) for r in room_rows]
    st.subheader("Giá thuê & khả năng chi trả")
    st.caption(f"Chỉ số giá tính trên {len(room_rows):,} tin thuê theo phòng có giá hợp lệ trong bộ lọc. Giá chào chưa bao gồm phí phụ trội.")
    cols = st.columns(4)
    cols[0].metric("Tin trong bộ lọc", f"{len(rows):,}")
    cols[1].metric("Giá chào trung vị / tháng", format_vnd(median(rents)) if rents else "—")
    cols[2].metric("Phù hợp mức ≤ 3 triệu", f"{aff['under_3m_pct']:.2f}%" if rents else "—",
        help=f"{aff['under_3m_count']} / {len(room_rows)} tin thuê theo phòng có giá hợp lệ")
    cols[3].metric("Tin có thông tin cọc", f"{aff['listings_with_deposit_pct']:.2f}%" if rents else "—")

    if rents:
        left, right = st.columns([1.15, 1])
        with left:
            st.subheader("Giá trung vị theo quận")
            district = pd.DataFrame(supabase_provider.get_district_summary())
            chart = district.rename(columns={"district": "Quận", "median_rent": "Giá thuê (đ/tháng)"})
            st.bar_chart(chart, x="Quận", y="Giá thuê (đ/tháng)", color="#146b62", height=290)
        with right:
            st.subheader("Tỷ lệ đáp ứng ngân sách")
            budgets = pd.DataFrame({"Ngân sách": [f"≤ {n} triệu" for n in (2, 3, 4, 5)],
                "Tỷ lệ (%)": [aff[f"under_{n}m_pct"] for n in (2, 3, 4, 5)]})
            st.bar_chart(budgets, x="Ngân sách", y="Tỷ lệ (%)", color="#50779a", height=290)
        with st.expander("Xem số liệu theo quận và loại phòng"):
            market = supabase_provider.get_market_summary()
            table = pd.DataFrame(market)[["district", "room_type_label", "listing_count", "median_rent", "min_rent", "max_rent"]]
            table.columns = ["Quận", "Loại phòng", "Số tin", "Trung vị (đ)", "Thấp nhất (đ)", "Cao nhất (đ)"]
            st.dataframe(table, hide_index=True, width="stretch")
    else:
        st.info("Lát cắt hiện tại chưa có tin thuê theo phòng để tính chỉ số giá. Bạn vẫn có thể tra cứu các tin thuê theo người.")

    st.subheader("Chất lượng dữ liệu")
    qcols = st.columns(3)
    qcols[0].metric("Thiếu thông tin phí", f"{quality['missing_fees_pct']:.1f}%")
    qcols[1].metric("Thiếu ngày đăng", f"{quality['missing_posted_pct']:.1f}%")
    qcols[2].metric("Tin nghi trùng", f"{quality['possible_duplicate_pct']:.1f}%")
    st.caption(f"{quality['area_only_geo_count']} / {len(rows)} tin có tọa độ ở mức khu vực hoặc chưa rõ vị trí. Trạng thái còn phòng cần được xác minh với nguồn tin.")
    with st.expander("Chi tiết chất lượng theo nguồn"):
        table = pd.DataFrame(supabase_provider.get_data_quality_by_source())
        table = table[["source_name", "total_records", "missing_fees_count", "missing_posted_count", "suspected_duplicate_count"]]
        table.columns = ["Nguồn", "Số tin", "Thiếu phí", "Thiếu ngày đăng", "Nghi trùng"]
        st.dataframe(table, hide_index=True, width="stretch")

    st.divider()
    st.subheader("Báo cáo Apache Superset")
    st.caption("Dashboard Superset sử dụng bộ lọc riêng bên trong báo cáo. Các biểu đồ và KPI phía trên áp dụng bộ lọc ở thanh bên.")
    if not is_safe_http_url(default_url):
        st.warning("Nhập địa chỉ HTTP hoặc HTTPS hợp lệ trong phần Kết nối dịch vụ.")
        return
    dashboard = st.selectbox("Chọn báo cáo", SUPERSET_DASHBOARDS, format_func=lambda d: d["title"], key="bi_dashboard")
    url = f"{default_url}/superset/dashboard/{dashboard['slug']}/"
    st.link_button("Mở báo cáo Superset", url)
    if st.checkbox("Hiển thị báo cáo tại đây", key="bi_show_embed"):
        if check_superset_health(default_url):
            components.iframe(url + "?standalone=true", height=750, scrolling=True)
        else:
            st.info("Chưa kết nối được Superset. Kiểm tra máy chủ và địa chỉ trong phần Kết nối dịch vụ.")
