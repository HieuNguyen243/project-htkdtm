# Cổng Báo Cáo Phân Tích Thị Trường Phòng Trọ Sinh Viên (BI & AI) — Phân Hệ Streamlit (TV4)

**Học phần:** Hệ Thống Kinh Doanh Thông Minh (HTKDTM) — Lớp 65HTTT  
**Giảng viên hướng dẫn:** ThS. Đỗ Oanh Cường  
**Thành viên phụ trách:** Trịnh Khắc Hưng (MSV: `2351160526` — TV4: Giao diện Streamlit & Trải nghiệm tích hợp)  
**Nhánh làm việc:** `feature/hungw-frontend-streamlit`  
**Phiên bản:** `2.0.0-portal-bi-ai` (100% Read-only, 0 CRUD)

---

## 1. Kiến Trúc & Cấu Trúc Thư Mục `src/frontend/`

Ứng dụng được thiết kế theo đúng quy chuẩn môn học: đóng vai trò **Presentation Layer / Integration Portal** kết nối sản phẩm của cả 4 thành viên trong nhóm mà không lấn sân hay tự viết lại logic tính toán:
- **TV1 (Nguyễn Ngọc Hiếu):** 672 tin sạch (36 cột chuẩn), bóc tách biểu phí lồng, 4 mã tọa độ, danh mục cờ chất lượng in hoa.
- **TV2 (Trần Thị Minh Thư):** 3 Dashboard Apache Superset BI (`phongtro-market`, `phongtro-affordability`, `phongtro-quality`) và 4 View Data Mart Supabase (`mart_listings`, `mart_market_summary`, `mart_affordability`, `mart_data_quality`).
- **TV3 (Hoàng Phương Thảo):** Mô hình Machine Learning định lượng thị trường (`RandomForestRegressor`, `K-Means`) và Trợ lý AI Grounded RAG + Google Gemini API trong `src/backend/ai/`.
- **TV4 (Trịnh Khắc Hưng):** Xây dựng Cổng Báo cáo Phân tích Streamlit 3 tab và cửa sổ hỏi đáp nổi, quản lý kết nối Superset, SupabaseProvider kèm offline fallback an toàn, và giao diện hỏi đáp AI có đối chiếu dữ liệu thật.

```text
src/frontend/
├── app.py                      # Điểm chạy chính của Cổng Báo Cáo BI & AI (3 tab và chatbot nổi)
├── config.py                   # Cấu hình 36 cột schema, danh mục động, Superset & Supabase & Gemini
├── state.py                    # Quản lý session_state
├── requirements.txt            # Thư viện phụ thuộc
├── fixtures/
│   ├── sample_listings.csv     # 7 tin mẫu chuẩn 36 cột TV1
│   └── sample_results.json     # Kết quả mẫu
├── providers/
│   ├── base.py                 # Interface nhà cung cấp dữ liệu, nạp CSV 36 cột, validate schema
│   ├── supabase_provider.py    # Dual-source adapter kết nối 4 view Supabase Data Mart + offline fallback listings.csv
│   ├── ai_service.py           # Adapter nối UI TV4 trực tiếp sang src/backend/ai/ của TV3 (ML + RAG + Gemini)
│   ├── mock_provider.py        # Adapter kiểm thử chế độ mẫu
│   ├── real_provider.py        # Adapter dữ liệu thực TV1 & TV3
│   └── tv3_adapter.py          # Adapter kết nối thuật toán gợi ý TV3
├── ui/
│   ├── bi_view.py              # Tab 1: Nhúng 3 Dashboard Superset (8089) & preview KPI Data Mart TV2
│   ├── ai_market_view.py       # Tab 2: Chỉ số ML (MAE, RMSE, R²), Feature Importance, K-Means, Ước lượng giá AI
│   ├── rag_chat_view.py        # Cửa sổ hỏi đáp nổi: RAG + Gemini, tóm tắt và tin dẫn chứng
│   ├── data_explorer_view.py   # Tab 3: Tra cứu 672 tin sạch TV1 (100% Read-only), bộ lọc đa chiều, chi tiết tin
│   └── components.py           # Hàm định dạng: phí lồng TV1, 3 trạng thái tiện ích, 4 geo_confidence, 9 cờ chất lượng
├── scripts/
│   └── run_checks.py           # Bộ kiểm tra tự động (cú pháp, schema, 27 bài unit test)
└── tests/
    ├── test_ui_helpers.py      # Kiểm thử định dạng phí lồng, 4 geo confidence, 9 quality flags, count_missing_fields
    ├── test_providers.py       # Kiểm thử Supabase fallback, schema join
    ├── test_state.py           # Kiểm thử session state
    └── test_end_to_end_flows.py# Kiểm thử luồng tích hợp toàn diện
```

---

## 2. Danh Sách 5 Lỗi Kỹ Thuật Đã Được Khắc Phục Triệt Để

| STT | Vấn đề ban đầu | Giải pháp kỹ thuật đã triển khai (TV4) |
|---|---|---|
| **1** | Lệch cấu trúc `fees_json` — luôn hiện `"Chưa có dữ liệu"` với 332/672 tin có phí | Viết lại `format_fees_breakdown` parse chuẩn nested JSON của TV1 (`electricity`, `water`, `service`, `parking`, `internet` chứa `amount`, `unit`, `status in ("known", "free", "included")`). |
| **2** | Lệch bộ mã `geo_confidence` & `quality_flags_json` | Map đủ 4 mã `geo_confidence` chuẩn TV1 (`confirmed`, `approximate`, `area_only`, `unknown`) và toàn bộ 9 mã IN HOA trong `data/reference/quality_flag_catalog.csv`. |
| **3** | Hàm `count_missing_fields` đếm sai | Cập nhật logic: đếm thiếu phí khi **không** có phí nào `known/free/included`; thiếu tiện ích khi toàn bộ 8 key là `None`; coi `area_only/unknown` là thiếu tọa độ điểm. |
| **4** | Chưa kết nối Supabase Data Mart của TV2 | Xây dựng mới `SupabaseProvider` kết nối PostgREST API đọc 4 bảng/view mart (`mart_listings`, `mart_market_summary`, `mart_affordability`, `mart_data_quality`) kèm cơ chế offline fallback tự động về `data/listings.csv`. |
| **5** | Lệch Schema kiểm tra & dữ liệu mẫu 23 cột | Thêm `record_status`, `is_representative`, `duplicate_status` vào `REQUIRED_LISTING_COLUMNS` (chuẩn đủ 36 cột TV1), cập nhật `sample_listings.csv` và đọc động danh mục từ `room_types.csv`, `amenity_catalog.csv`. |

---

## 3. Hướng Dẫn Khởi Chạy Ứng Dụng

### Phạm vi dữ liệu của chatbot

Chatbot tạo chỉ mục tìm kiếm từ `data/listings_all.csv` (gồm tin được nhận,
chờ kiểm tra, bị loại và bản phụ trùng) và
`data/thuephongtro_rooms_historical.csv` (tin lịch sử). Bản dữ liệu hiện tại
có 698 tin trong chỉ mục. Văn bản từng tin được biểu diễn bằng TF-IDF và
vector Truncated SVD để truy xuất; chỉ mục tự dựng lại khi hai tệp thay đổi.
Bộ lọc trên giao diện không thu hẹp phạm vi tìm kiếm. Bộ lọc được nêu trong
câu hỏi hoặc được kế thừa từ câu hỏi tiếp nối chỉ áp dụng cho KPI trên
`data/listings.csv`. Tin bị loại, trùng và quá hạn chỉ là thông tin tham khảo,
không góp vào KPI. Các tệp `*_rejected.csv` chỉ có URL/lý do, không có nội dung
tin, nên không tạo vector cho chúng.

Nếu Gemini không khả dụng, chatbot vẫn trả KPI và các tin liên quan từ chỉ
mục. Khi không có tin sạch thỏa điều kiện thống kê, chatbot nói rõ điều đó và
phân biệt các tin tham khảo với kết quả thỏa điều kiện.

Yêu cầu **Python >= 3.10**.

```bash
# 1. Cài đặt các thư viện phụ thuộc (nếu chưa có)
pip install -r nhom11-65httt/src/frontend/requirements.txt

# 2. Chạy toàn bộ kiểm tra tự động và test suite
python nhom11-65httt/src/frontend/scripts/run_checks.py

# 3. Khởi chạy giao diện Streamlit
streamlit run nhom11-65httt/src/frontend/app.py
```
