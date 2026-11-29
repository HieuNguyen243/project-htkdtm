"""Apache Superset BI integration view (TV4) with multi-dashboard embedding and Data Mart fallback."""

from __future__ import annotations

import urllib.error
import urllib.request
from typing import Any

import streamlit as st
import streamlit.components.v1 as components

from config import DEFAULT_SUPERSET_URL, SUPERSET_DASHBOARDS
from providers.supabase_provider import SupabaseProvider
from ui.components import check_superset_health, format_room_type, format_vnd, is_safe_http_url


def render_bi_view(
    supabase_provider: SupabaseProvider,
    default_url: str = DEFAULT_SUPERSET_URL,
) -> None:
    """Render Tab 1: Superset BI dashboard embedding & Supabase Data Mart KPI preview (TV2)."""
    st.header("📊 Phân hệ Báo cáo BI — Apache Superset & Data Mart (TV2)")
    st.caption(
        "Sản phẩm tích hợp từ **Thành viên 2 (Trần Thị Minh Thư)**: Gồm **3 Dashboard BI** (30 biểu đồ) trên Apache Superset "
        "và các View tổng hợp Data Mart (`mart_market_summary`, `mart_affordability`, `mart_data_quality`)."
    )

    # 1. Configuration & Connection bar
    with st.container(border=True):
        c_url, c_status, c_embed = st.columns([2.5, 1.3, 1.2])
        with c_url:
            base_url = st.text_input(
                "Địa chỉ máy chủ Apache Superset (Base URL):",
                value=default_url,
                help="Mặc định là http://localhost:8089 theo cấu hình setup_bi.sh của TV2.",
                key="bi_superset_base_url",
            ).strip().rstrip("/")
        with c_status:
            st.markdown("**Trạng thái Apache Superset:**")
            is_online = check_superset_health(base_url)
            if is_online:
                st.success("🟢 Superset Online (8089)")
            else:
                st.warning("🟡 Superset Offline / Chưa bật Docker")
        with c_embed:
            st.markdown("**Chế độ nhúng:**")
            embed_mode = st.radio(
                "Kiểu xem:",
                options=["iframe", "links_only"],
                format_func=lambda x: "Nhúng trực tiếp (Iframe)" if x == "iframe" else "Chỉ mở liên kết",
                horizontal=True,
                key="bi_embed_mode_radio",
            )

    # 2. Tabs for the 3 TV2 Dashboards + Standalone Data Mart Preview
    tab_labels = [f"📊 {d['title']}" for d in SUPERSET_DASHBOARDS]
    tab_labels.append("📈 Dữ liệu tổng hợp Data Mart (TV2)")

    tabs = st.tabs(tab_labels)

    # Tab 1.1: Market Analysis
    with tabs[0]:
        d_info = SUPERSET_DASHBOARDS[0]
        slug = d_info["slug"]
        full_dash_url = f"{base_url}/superset/dashboard/{slug}/"
        dash_embed_url = f"{base_url}/superset/dashboard/{slug}/?standalone=true"

        st.subheader(f"1. {d_info['title']}")
        st.markdown(f"- **Mô tả:** {d_info['description']}")
        st.markdown(f"- **Cấu trúc:** {d_info['kpi_summary']}")
        st.markdown(f"- **Dashboard Slug:** `{slug}` | **URL:** `{full_dash_url}`")

        c_btn, _ = st.columns([1.5, 3.5])
        with c_btn:
            st.link_button(
                f"🔗 Mở `{slug}` trên Superset (Tab mới)",
                url=full_dash_url,
                type="primary",
                width="stretch",
            )

        if is_online and embed_mode == "iframe":
            st.caption("Khung nhúng trực tiếp Apache Superset (standalone mode):")
            components.iframe(dash_embed_url, height=750, scrolling=True)
        else:
            st.info("💡 **Xem trước nhanh từ Data Mart (khi Superset chưa bật):**")
            district_summary = supabase_provider.get_district_summary()
            market_data = supabase_provider.get_market_summary()
            if district_summary:
                m_cols = st.columns(len(district_summary))
                for idx, drow in enumerate(district_summary):
                    with m_cols[idx % len(m_cols)]:
                        st.metric(
                            label=f"Giá trung vị ({drow['district']})",
                            value=format_vnd(drow["median_rent"]) + "/tháng",
                            delta=f"{drow['listing_count']} tin | {format_vnd(drow['median_rent_per_m2'])}/m²",
                        )

            if market_data:
                st.markdown("#### Bảng chỉ số giá thuê theo Quận và Loại phòng (`price_basis = 'room'`):")
                table_rows = [
                    {
                        "Quận": r.get("district"),
                        "Loại phòng": r.get("room_type_label"),
                        "Số tin": r.get("listing_count"),
                        "Giá trung vị": format_vnd(r.get("median_rent")),
                        "Giá trung bình": format_vnd(r.get("avg_rent")),
                        "Khoảng giá (Min - Max)": f"{format_vnd(r.get('min_rent'))} – {format_vnd(r.get('max_rent'))}",
                        "Đơn giá/m² trung vị": (
                            format_vnd(r.get("median_rent_per_m2")) + "/m²"
                            if r.get("median_rent_per_m2") is not None
                            else "Chưa có dữ liệu"
                        ),
                    }
                    for r in market_data
                ]
                st.dataframe(table_rows, width="stretch")

    # Tab 1.2: Affordability Analysis
    with tabs[1]:
        d_info = SUPERSET_DASHBOARDS[1]
        slug = d_info["slug"]
        full_dash_url = f"{base_url}/superset/dashboard/{slug}/"
        dash_embed_url = f"{base_url}/superset/dashboard/{slug}/?standalone=true"

        st.subheader(f"2. {d_info['title']}")
        st.markdown(f"- **Mô tả:** {d_info['description']}")
        st.markdown(f"- **Cấu trúc:** {d_info['kpi_summary']}")
        st.markdown(f"- **Dashboard Slug:** `{slug}` | **URL:** `{full_dash_url}`")

        c_btn, _ = st.columns([1.5, 3.5])
        with c_btn:
            st.link_button(
                f"🔗 Mở `{slug}` trên Superset (Tab mới)",
                url=full_dash_url,
                type="primary",
                width="stretch",
            )

        if is_online and embed_mode == "iframe":
            st.caption("Khung nhúng trực tiếp Apache Superset (standalone mode):")
            components.iframe(dash_embed_url, height=750, scrolling=True)
        else:
            st.info("💡 **Xem trước nhanh từ Data Mart Khả năng chi trả (`mart_affordability`):**")
            aff_data = supabase_provider.get_affordability_stats()
            k1, k2, k3, k4 = st.columns(4)
            with k1:
                st.metric("Phù hợp mức ≤ 2M", f"{aff_data.get('under_2m_pct', 0)}%", f"{aff_data.get('under_2m_count', 0)} tin")
            with k2:
                st.metric("Phù hợp mức ≤ 3M", f"{aff_data.get('under_3m_pct', 0)}%", f"{aff_data.get('under_3m_count', 0)} tin")
            with k3:
                st.metric("Phù hợp mức ≤ 4M", f"{aff_data.get('under_4m_pct', 0)}%", f"{aff_data.get('under_4m_count', 0)} tin")
            with k4:
                st.metric("Tin có quy định cọc", f"{aff_data.get('listings_with_deposit_pct', 0)}%", f"{aff_data.get('listings_with_deposit_count', 0)} tin")

            st.write(
                "📌 **Nhận định BI:** Mức giá **3 triệu đồng/tháng** là điểm gãy quan trọng về khả năng chi trả của sinh viên. "
                f"Hiện tại có khoảng **{aff_data.get('under_3m_pct', 0)}%** tổng nguồn cung phòng trọ đáp ứng được mức trần này."
            )

            aff_dist = supabase_provider.get_affordability_by_district(price_basis="room")
            if aff_dist:
                st.markdown("#### So sánh khả năng chi trả theo Quận (`mart_affordability_by_district`):")
                st.dataframe(
                    [
                        {
                            "Quận": r["district"],
                            "Số tin phòng": r["total_listings"],
                            "≤ 2 triệu": f"{r['under_2m_count']} ({r['under_2m_pct']}%)",
                            "≤ 3 triệu": f"{r['under_3m_count']} ({r['under_3m_pct']}%)",
                            "≤ 4 triệu": f"{r['under_4m_count']} ({r['under_4m_pct']}%)",
                            "≤ 5 triệu": f"{r['under_5m_count']} ({r['under_5m_pct']}%)",
                            "Có thông tin cọc": f"{r['listings_with_deposit_count']} ({r['listings_with_deposit_pct']}%)",
                        }
                        for r in aff_dist
                    ],
                    width="stretch",
                )

    # Tab 1.3: Data Quality Analysis
    with tabs[2]:
        d_info = SUPERSET_DASHBOARDS[2]
        slug = d_info["slug"]
        full_dash_url = f"{base_url}/superset/dashboard/{slug}/"
        dash_embed_url = f"{base_url}/superset/dashboard/{slug}/?standalone=true"

        st.subheader(f"3. {d_info['title']}")
        st.markdown(f"- **Mô tả:** {d_info['description']}")
        st.markdown(f"- **Cấu trúc:** {d_info['kpi_summary']}")
        st.markdown(f"- **Dashboard Slug:** `{slug}` | **URL:** `{full_dash_url}`")

        c_btn, _ = st.columns([1.5, 3.5])
        with c_btn:
            st.link_button(
                f"🔗 Mở `{slug}` trên Superset (Tab mới)",
                url=full_dash_url,
                type="primary",
                width="stretch",
            )

        if is_online and embed_mode == "iframe":
            st.caption("Khung nhúng trực tiếp Apache Superset (standalone mode):")
            components.iframe(dash_embed_url, height=750, scrolling=True)
        else:
            st.info("💡 **Xem trước nhanh từ Data Mart Chất lượng dữ liệu (`mart_data_quality`):**")
            dq_data = supabase_provider.get_data_quality_stats()
            q1, q2, q3, q4 = st.columns(4)
            with q1:
                st.metric("Tọa độ chỉ biết cấp quận", f"{dq_data.get('area_only_geo_pct', 0)}%", f"{dq_data.get('area_only_geo_count', 0)} tin")
            with q2:
                st.metric("Thiếu ngày đăng nguồn", f"{dq_data.get('missing_posted_pct', 0)}%", f"{dq_data.get('missing_posted_count', 0)} tin")
            with q3:
                st.metric("Thiếu biểu phí phụ trội", f"{dq_data.get('missing_fees_pct', 0)}%", f"{dq_data.get('missing_fees_count', 0)} tin")
            with q4:
                st.metric("Cờ nghi trùng lặp", f"{dq_data.get('possible_duplicate_pct', 0)}%", f"{dq_data.get('possible_duplicate_count', 0)} tin")

            dq_src = supabase_provider.get_data_quality_by_source()
            if dq_src:
                st.markdown("#### Chất lượng dữ liệu theo nguồn thu thập (`mart_data_quality_by_source`):")
                st.dataframe(
                    [
                        {
                            "Nguồn tin": r["source_name"],
                            "Tổng tin": r["total_records"],
                            "Thiếu phường": f"{r['missing_ward_count']} ({r['missing_ward_pct']}%)",
                            "Thiếu ngày đăng": f"{r['missing_posted_count']} ({r['missing_posted_pct']}%)",
                            "Thiếu phí": f"{r['missing_fees_count']} ({r['missing_fees_pct']}%)",
                            "Thiếu toàn bộ tiện ích": f"{r['missing_amenities_count']} ({r['missing_amenities_pct']}%)",
                            "Nghi trùng": f"{r['suspected_duplicate_count']} ({r['suspected_duplicate_pct']}%)",
                        }
                        for r in dq_src
                    ],
                    width="stretch",
                )

            st.warning(
                "⚠️ **Cảnh báo chất lượng dữ liệu TV1:** 100% tin thu thập từ các website hiện tại chỉ có tọa độ khu vực (`geo_confidence = 'area_only'`), "
                "chưa định vị số nhà chính xác. Khi phân tích bản đồ hoặc tính khoảng cách đến trường học, cần lưu ý sai số cấp phường/quận."
            )

    # Tab 1.4: Standalone Data Mart Raw View
    with tabs[3]:
        st.subheader("Bảng chỉ số tổng hợp Data Mart Supabase (TV2)")
        status = supabase_provider.get_status_summary()
        st.write(f"- **Nguồn dữ liệu hiện hành:** `{status['source']}`")
        st.write(f"- **Địa chỉ Supabase:** `{status['supabase_url']}`")
        st.write(f"- **Tổng số bản ghi:** `{status['total_listings']}` tin")

        summary_rows = supabase_provider.get_market_summary()
        if summary_rows:
            st.dataframe(summary_rows, width="stretch")
