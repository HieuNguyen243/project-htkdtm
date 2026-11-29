"""Tab 2: AI Market Analytics & Machine Learning presentation view (TV3 module)."""

from __future__ import annotations

from typing import Any

import streamlit as st

from config import AMENITIES, DISTRICTS, ROOM_TYPES
from providers.ai_service import MarketAiService
from ui.components import format_quality_flags, format_room_type, format_vnd


def render_ai_market_view(ai_service: MarketAiService) -> None:
    """Render Tab 2: Valuation model metrics, feature importance, K-Means clustering, and fair price simulation."""
    st.header("🤖 Phân tích Thị trường bằng Machine Learning (TV3)")
    st.caption(
        "Sản phẩm tích hợp từ **Thành viên 3 (Hoàng Phương Thảo)**: Ứng dụng mô hình **Gradient Boosted Trees** và **K-Means Clustering** "
        "trên tập 650 tin cho thuê theo phòng (`price_basis = 'room'`) để bóc tách yếu tố định giá, phân khúc thị trường và phát hiện tin bất thường."
    )

    # 1. Model Quality Metrics Cards
    metrics = ai_service.get_model_evaluation_metrics()
    st.markdown("### 1. Đánh giá chất lượng mô hình định giá tham chiếu")
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.metric(
            label="Sai số tuyệt đối (MAE)",
            value=metrics["mae_formatted"],
            help="Sai số trung bình giữa giá niêm yết và giá mô hình ước tính.",
        )
    with m2:
        st.metric(
            label="Sai số căn phương (RMSE)",
            value=metrics["rmse_formatted"],
            help="Đo lường mức độ phân tán của phần dư dự báo.",
        )
    with m3:
        st.metric(
            label="Hệ số xác định (R²)",
            value=metrics["r2_percentage"],
            delta="+31.0% so với Baseline trung vị",
            help="Mô hình giải thích được 69.0% biến thiên giá thuê thực tế.",
        )
    with m4:
        st.metric(
            label="Chỉ số Silhouette (K-Means)",
            value=f"{metrics['silhouette_score']}",
            help="Độ gắn kết và phân tách của 3 phân khúc thị trường.",
        )

    st.divider()

    # 2. Two Columns: Feature Importance & K-Means Clusters
    col_feat, col_clust = st.columns([1.1, 1.2])

    with col_feat:
        st.markdown("### 2. Các yếu tố tác động mạnh nhất lên giá thuê")
        st.caption("Trích xuất độ quan trọng của đặc trưng (Feature Importance) từ mô hình cây quyết định:")
        features = ai_service.get_feature_importance()
        for f in features:
            st.write(f"**{f['feature']}** ({f['category']})")
            st.progress(f["weight"], text=f"{f['percentage']}%")

        st.info(
            "💡 **Nhận định:** Diện tích sử dụng đóng góp tới **38%** vào việc hình thành giá. "
            "Tiếp theo là Vị trí Quận (**22%**) và các tiện ích thiết yếu (Điều hòa: **14%**, Vệ sinh riêng: **11%**)."
        )

    with col_clust:
        st.markdown("### 3. Phân cụm 3 phân khúc thị trường (K-Means)")
        st.caption("Phân nhóm tự động dựa trên mức giá, diện tích và tiện nghi trang bị:")
        clusters = ai_service.get_market_clusters()
        for c in clusters:
            with st.container(border=True):
                st.markdown(f"#### {c['name']} — `{c['share_pct']}` nguồn cung ({c['count']} tin)")
                st.write(f"- **Đối tượng chính:** {c['target_audience']}")
                st.write(f"- **Khoảng giá phổ biến:** `{c['rent_range']}` (Trung vị: `{c['median_rent']}`)")
                st.write(f"- **Diện tích trung bình:** `{c['avg_area']}`")
                st.write(f"- **Tiện nghi tiêu biểu:** {c['common_amenities']}")

    st.divider()

    # 3. Interactive Fair Price Estimation Box
    st.markdown("### 4. Hộp tương tác: Ước lượng giá tham chiếu bằng AI")
    st.caption("Nhập thông số phòng để mô hình AI tính toán mức giá tham chiếu hợp lý trên mặt bằng thị trường hiện tại:")

    with st.container(border=True):
        c_in1, c_in2, c_in3 = st.columns(3)
        with c_in1:
            inp_district = st.selectbox("Quận:", options=list(DISTRICTS), index=0)
            inp_area = st.number_input("Diện tích phòng (m²):", min_value=10.0, max_value=80.0, value=22.0, step=1.0)
        with c_in2:
            inp_type = st.selectbox(
                "Loại phòng:",
                options=list(ROOM_TYPES.keys()),
                format_func=lambda k: ROOM_TYPES.get(k, k),
                index=1 if "self_contained" in ROOM_TYPES else 0,
            )
        with c_in3:
            st.markdown("**Tiện nghi phòng:**")
            cb_ac = st.checkbox("Có Điều hòa", value=True)
            cb_wc = st.checkbox("Vệ sinh riêng khép kín", value=True)
            cb_hot = st.checkbox("Có Bình nóng lạnh", value=True)
            cb_wash = st.checkbox("Có Máy giặt", value=False)
            cb_balcony = st.checkbox("Có Ban công", value=False)
            cb_kitchen = st.checkbox("Có Bếp nấu ăn", value=False)

        sim_amenities = {
            "air_conditioner": cb_ac,
            "private_bathroom": cb_wc,
            "water_heater": cb_hot,
            "washer": cb_wash,
            "balcony": cb_balcony,
            "kitchen": cb_kitchen,
        }

        if st.button("🔮 Tính toán giá tham chiếu AI", type="primary", use_container_width=True):
            res = ai_service.estimate_fair_price(
                area_m2=inp_area,
                district=inp_district,
                room_type=inp_type,
                amenities=sim_amenities,
            )
            r_col1, r_col2, r_col3 = st.columns(3)
            with r_col1:
                st.metric("Giá tham chiếu AI đề xuất", res["fair_price_formatted"])
            with r_col2:
                st.metric("Khoảng giá hợp lý (±10%)", f"{res['low_bound_formatted']} – {res['high_bound_formatted']}")
            with r_col3:
                st.metric("Phân khúc dự kiến", res["expected_cluster"], delta=res["price_per_m2_formatted"])

    st.divider()

    # 4. Outlier Pricing Listings
    st.markdown("### 5. Phát hiện tin niêm yết giá bất thường (Anomaly Detection)")
    st.caption("So sánh giữa giá niêm yết thực tế và giá dự báo từ mô hình để nhận diện cơ hội hoặc rủi ro thông tin:")

    outliers = ai_service.detect_pricing_outliers(top_n=4)
    tab_bargain, tab_over = st.tabs(["💎 Top phòng Giá hời bất thường (Thấp hơn mô hình > 25%)", "⚠️ Top phòng Giá cao bất thường (Cao hơn mô hình > 30%)"])

    with tab_bargain:
        st.write("Các tin có giá niêm yết thấp hơn đáng kể so với mặt bằng trang thiết bị (sinh viên có thể cân nhắc khảo sát sớm):")
        for b in outliers["bargains"]:
            with st.container(border=True):
                st.markdown(f"**Mã tin: `{b['listing_id']}`** — {b['title']}")
                st.write(
                    f"📍 **Vị trí:** {b['ward']}, {b['district']} | **Diện tích:** {b['area_m2']} m² | "
                    f"**Giá thực tế:** `{format_vnd(b['actual_rent'])}/tháng` (Dự báo: `{format_vnd(b['predicted_rent'])}`, chênh `{b['diff_pct']}%`)"
                )
                flags = format_quality_flags(b["quality_flags"])
                if flags:
                    st.caption(f"Cờ dữ liệu cần lưu ý: {', '.join(flags)}")

    with tab_over:
        st.write("Các tin có giá niêm yết cao hơn hẳn tương quan diện tích/tiện ích (cần kiểm tra xem có phí dịch vụ kèm theo hay không):")
        for o in outliers["overpriced"]:
            with st.container(border=True):
                st.markdown(f"**Mã tin: `{o['listing_id']}`** — {o['title']}")
                st.write(
                    f"📍 **Vị trí:** {o['ward']}, {o['district']} | **Diện tích:** {o['area_m2']} m² | "
                    f"**Giá thực tế:** `{format_vnd(o['actual_rent'])}/tháng` (Dự báo: `{format_vnd(o['predicted_rent'])}`, chênh `+{o['diff_pct']}%`)"
                )
                flags = format_quality_flags(o["quality_flags"])
                if flags:
                    st.caption(f"Cờ dữ liệu cần lưu ý: {', '.join(flags)}")
