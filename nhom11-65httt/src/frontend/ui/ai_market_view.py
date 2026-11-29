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
        "Sản phẩm tích hợp trực tiếp từ **Thành viên 3 (Hoàng Phương Thảo — `src/backend/ai/`)**: Ứng dụng mô hình **Random Forest Regressor** "
        "và **K-Means Clustering** trên tập tin cho thuê theo phòng (`price_basis = 'room'`) để bóc tách yếu tố định giá, phân khúc thị trường và phát hiện tin bất thường."
    )

    # 1. Model Quality Metrics Cards
    metrics = ai_service.get_model_evaluation_metrics()
    st.markdown("### 1. Đánh giá chất lượng mô hình định giá tham chiếu")

    if metrics.get("status") == "insufficient_data":
        st.warning(
            f"⚠️ Lát cắt bộ lọc hiện tại chỉ có **`{metrics.get('dataset_size', 0)}` tin theo phòng có giá & diện tích hợp lệ** "
            "(cần tối thiểu 15 tin để huấn luyện và đánh giá mô hình ML). Hãy nới bộ lọc ở thanh bên (ví dụ chọn Cơ sở giá = `Tất cả` hoặc `Theo phòng`)."
        )
    else:
        mode_note = (
            f"Huấn luyện trực tiếp từ TV3 trên `{metrics.get('dataset_size')}` tin hợp lệ (`train={metrics.get('train_size')}`, `test={metrics.get('test_size')}`)"
            if metrics.get("is_live_trained")
            else f"Hiển thị kết quả đã đánh giá từ báo cáo TV3 trên `{metrics.get('dataset_size')}` tin (môi trường hiện tại chưa cài `scikit-learn`)"
        )
        st.caption(f"Mô hình: `{metrics['algorithm']}` • {mode_note}")

        m1, m2, m3, m4 = st.columns(4)
        with m1:
            st.metric(
                label="Sai số tuyệt đối (MAE)",
                value=metrics["mae_formatted"],
                help="Sai số trung bình giữa giá niêm yết và giá mô hình ước tính trên tập kiểm thử.",
            )
        with m2:
            st.metric(
                label="Sai số căn phương (RMSE)",
                value=metrics["rmse_formatted"],
                help="Đo lường mức độ phân tán của phần dư dự báo.",
            )
        with m3:
            r2_delta = metrics.get("r2_delta_pct")
            delta_text = f"{r2_delta:+.1f}% so với Baseline trung vị" if r2_delta is not None else None
            st.metric(
                label="Hệ số xác định (R²)",
                value=metrics["r2_percentage"],
                delta=delta_text,
                help="Tỷ lệ phương sai giá thuê được mô hình giải thích so với baseline trung vị quận/loại phòng.",
            )
        with m4:
            st.metric(
                label=f"Chỉ số Silhouette (K={metrics.get('optimal_clusters', 3)})",
                value=f"{metrics['silhouette_score']}",
                help="Độ gắn kết và phân tách của các phân khúc thị trường K-Means.",
            )

        st.divider()

        # 2. Two Columns: Feature Importance & K-Means Clusters
        col_feat, col_clust = st.columns([1.1, 1.2])

        with col_feat:
            st.markdown("### 2. Các yếu tố tác động mạnh nhất lên giá thuê")
            st.caption("Trích xuất bằng Permutation Importance (độ tăng sai số MAE khi hoán vị đặc trưng):")
            features = ai_service.get_feature_importance()
            if features:
                for f in features:
                    st.write(f"**{f['feature']}** ({f['category']})")
                    st.progress(f["weight"], text=f"Tỷ trọng tương đối: {f['percentage']}% (tác động MAE +{int(f['importance_mae_impact']):,} đ)")
                top_f = features[0]
                st.info(
                    f"💡 **Nhận định từ mô hình:** Yếu tố ảnh hưởng mạnh nhất trong lát cắt này là **{top_f['feature']}** "
                    f"(chiếm **{top_f['percentage']}%** trong nhóm đặc trưng dương nổi bật)."
                )
            else:
                st.info("Chưa trích xuất được độ quan trọng đặc trưng dương cho lát cắt này.")

        with col_clust:
            st.markdown(f"### 3. Phân cụm {metrics.get('optimal_clusters', 3)} phân khúc thị trường (K-Means)")
            excluded_note = (
                f" (đã loại `{metrics.get('excluded_area_outliers', 0)}` tin diện tích ngoại lai < 5m²)"
                if metrics.get("excluded_area_outliers")
                else ""
            )
            st.caption(f"Phân nhóm tự động dựa trên giá thuê, diện tích, đơn giá/m² và số tiện ích đã biết{excluded_note}:")
            clusters = ai_service.get_market_clusters()
            for c in clusters:
                with st.container(border=True):
                    st.markdown(f"#### {c['name']} — `{c['share_pct']}` nguồn cung ({c['count']} tin)")
                    st.write(f"- **Khoảng giá:** `{c['rent_range']}` (Trung vị: `{c['median_rent']}`)")
                    st.write(f"- **Diện tích trung vị:** `{c['avg_area']}` | **Đơn giá/m² trung vị:** `{c['median_rent_per_m2']}`")
                    st.write(f"- **Số tiện ích khai báo trung bình:** `{c['avg_known_amenities']}` / 8")

    st.divider()

    # 3. Interactive Fair Price Estimation Box
    st.markdown("### 4. Hộp tương tác: Ước lượng giá tham chiếu bằng AI")
    st.caption("Nhập thông số phòng để mô hình AI của TV3 tính toán mức giá tham chiếu hợp lý:")

    with st.container(border=True):
        c_in1, c_in2, c_in3 = st.columns(3)
        with c_in1:
            inp_district = st.selectbox("Quận:", options=list(DISTRICTS), index=0)
            inp_area = st.number_input("Diện tích phòng (m²):", min_value=8.0, max_value=80.0, value=22.0, step=1.0)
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

        if st.button("🔮 Tính toán giá tham chiếu AI", type="primary", width="stretch"):
            res = ai_service.estimate_fair_price(
                area_m2=inp_area,
                district=inp_district,
                room_type=inp_type,
                amenities=sim_amenities,
            )
            st.caption(f"Động cơ dự báo: `{res.get('model_used', 'TV3 PriceModel')}`")
            r_col1, r_col2, r_col3 = st.columns(3)
            with r_col1:
                st.metric("Giá tham chiếu AI đề xuất", res["fair_price_formatted"])
            with r_col2:
                st.metric("Khoảng giá hợp lý (±10%)", f"{res['low_bound_formatted']} – {res['high_bound_formatted']}")
            with r_col3:
                st.metric("Phân khúc gần nhất", res["expected_cluster"], delta=res["price_per_m2_formatted"])

    if metrics.get("status") == "insufficient_data":
        return

    st.divider()

    # 4. Outlier Pricing Listings
    st.markdown("### 5. Phát hiện tin niêm yết giá bất thường (5-Fold Out-of-Fold Residuals)")
    outliers = ai_service.detect_pricing_outliers(top_n=5)
    b_pct = int(abs(outliers["thresholds"]["potential_bargain"]) * 100)
    o_pct = int(abs(outliers["thresholds"]["potential_overpriced"]) * 100)
    st.caption(
        f"Phát hiện **{outliers['bargain_count']}** tin giá thấp bất thường (≤ -{b_pct}%) và "
        f"**{outliers['overpriced_count']}** tin giá cao bất thường (≥ +{o_pct}%):"
    )

    tab_bargain, tab_over = st.tabs([
        f"💎 Top tin Giá hời bất thường (≤ -{b_pct}%)",
        f"⚠️ Top tin Giá cao bất thường (≥ +{o_pct}%)",
    ])

    with tab_bargain:
        st.write("Các tin có giá niêm yết thấp hơn đáng kể so với dự báo mô hình (cần đối chiếu cờ chất lượng trước khi kết luận rẻ):")
        for b in outliers["bargains"]:
            with st.container(border=True):
                st.markdown(f"**Mã tin: `{b['listing_id']}`** — {b['title']}")
                st.write(
                    f"📍 **Vị trí:** {b['ward']}, {b['district']} | **Diện tích:** {b['area_m2']} m² | "
                    f"**Giá thực tế:** `{format_vnd(b['actual_rent'])}/tháng` (Dự báo: `{format_vnd(b['predicted_rent'])}`, chênh `{b['diff_pct']}%`)"
                )
                flags = format_quality_flags(b["quality_flags"])
                if flags:
                    st.caption(f"Cảnh báo kiểm chứng: {', '.join(flags)}")

    with tab_over:
        st.write("Các tin có giá niêm yết cao hơn hẳn dự báo tương quan diện tích/tiện ích:")
        for o in outliers["overpriced"]:
            with st.container(border=True):
                st.markdown(f"**Mã tin: `{o['listing_id']}`** — {o['title']}")
                st.write(
                    f"📍 **Vị trí:** {o['ward']}, {o['district']} | **Diện tích:** {o['area_m2']} m² | "
                    f"**Giá thực tế:** `{format_vnd(o['actual_rent'])}/tháng` (Dự báo: `{format_vnd(o['predicted_rent'])}`, chênh `+{o['diff_pct']}%`)"
                )
                flags = format_quality_flags(o["quality_flags"])
                if flags:
                    st.caption(f"Cảnh báo kiểm chứng: {', '.join(flags)}")
