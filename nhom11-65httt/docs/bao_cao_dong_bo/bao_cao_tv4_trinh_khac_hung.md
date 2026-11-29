# Báo cáo tái cấu trúc giao diện Streamlit (Tích hợp BI & Phân tích AI) — Thành viên 4 (TV4)

**Người phụ trách:** Trịnh Khắc Hưng (TV4 — Giao diện Streamlit & Trải nghiệm tích hợp)  
**Ngày cập nhật:** 29/11/2026  
**Căn cứ phân công:** [`Nhiem_vu_chi_tiet_cua_Hungw-Giao_dien_va_Trai_nghiem.pdf`](../Nhiem_vu_chi_tiet_cua_Hungw-Giao_dien_va_Trai_nghiem.pdf)  
**Nguồn dữ liệu sử dụng (`Dual-Source Adapter`):**
- **Làm NGAY song song với TV3 (trước khi TV2 xong Supabase):** Đọc trực tiếp tệp SẠCH [`nhom11-65httt/data/listings.csv`](../../data/listings.csv) (`672` tin, **36 cột**, đã track trên Git — **không đặt vào `.gitignore`**).
- **Khi TV2 hoàn tất Supabase & Superset:** Đọc bảng `mart_listings` (và các view `mart_*` đã tính sẵn của TV2) qua `SUPABASE_URL` + `SUPABASE_ANON_KEY`, đồng thời nhúng **3 Dashboard Apache Superset BI do TV2 xây dựng** (vẫn giữ `data/listings.csv` làm fallback khi offline).  
**Thư mục phụ trách:** `src/frontend/`

---

## 1. Ranh giới nhiệm vụ chuẩn của TV4 (Không lấn sang phần BI của TV2)

- **Theo đúng phân công TV4:** Hưng chịu trách nhiệm **Giao diện Streamlit, luồng tương tác và hiển thị kết quả** — **KHÔNG** thiết kế CSDL, **KHÔNG** tự định nghĩa hay tự tính lại các công thức KPI BI thay **TV2 (Minh Thư)**.
- **Vấn đề ở giao diện hiện tại cần sửa theo yêu cầu giảng viên:** Mở `app.py` lên hiện tại giống một **"app tìm kiếm & so sánh phòng trọ"** (*Nhập nhu cầu tìm phòng → Kết quả gợi ý → Chi tiết phòng → So sánh 2–4 phòng → Bản đồ*). Cần chuyển giao diện này sang **Cổng Trình bày Báo cáo BI & Phân tích AI (100% Read-only, 0 CRUD)**, nơi:
  - **Phần Dashboard & KPI BI** là **sản phẩm của TV2** (nhúng 3 Dashboard Superset `phongtro-market`, `phongtro-affordability`, `phongtro-quality` hoặc đọc trực tiếp số liệu tổng hợp sẵn từ 4 View Data Mart của TV2).
  - **Phần Phân tích AI & RAG/Gemini Chatbot** là **sản phẩm của TV3** được TV4 thiết kế giao diện tương tác trực quan.

---

## 2. Cấu trúc giao diện Streamlit mới đề xuất cho TV4 (4 Tab Tích hợp, 0 CRUD)

- **Sidebar cấu hình & lọc tra cứu chung:**
  - Bộ lọc xem dữ liệu/phân tích AI: `Quận` (`Tất cả`, `Đống Đa`, `Thanh Xuân`, `Cầu Giấy`), `Loại phòng` (`data/reference/room_types.csv`), `Cơ sở giá` (`room` / `person`), `Nguồn tin` (`phongtro123`, `muaban`, `mixstay`).
  - Trạng thái nguồn dữ liệu đang dùng (`Supabase Data Mart — TV2` hoặc `Local Clean Dataset — TV1`, tổng `672` tin).
  - Ô nhập cấu hình Superset URL (mặc định đọc từ `.env`/localhost) và ô nhập `GEMINI_API_KEY` dạng mật khẩu (chỉ dùng tại runtime cho Tab Chatbot AI của TV3, nếu trống chạy chế độ RAG Fallback).

- **4 Tab chính trên giao diện TV4:**
  1. **Tab 1 — 📊 Tích hợp Dashboard BI (sản phẩm của TV2):**
     - Hiển thị & nhúng trực tiếp **3 Dashboard Apache Superset của TV2** (`phongtro-market`, `phongtro-affordability`, `phongtro-quality`, tiếp tục dùng slug đã cấu hình ở [`ui/bi_view.py`](../../src/frontend/ui/bi_view.py)) kèm nút mở tab riêng.
     - **Khi Superset offline / chưa bật Docker:** Đọc trực tiếp bảng tổng hợp đã tính sẵn từ **3 View Data Mart của TV2** trên Supabase (`mart_market_summary`, `mart_affordability`, `mart_data_quality`) để hiển thị nhanh các thẻ KPI & biểu đồ tóm tắt *(chỉ đọc/render kết quả có sẵn của TV2, không tự viết lại logic tính KPI; nếu chạy offline hoàn toàn chưa nối Supabase thì lấy tổng hợp tối thiểu từ `listings.csv`)*.
  2. **Tab 2 — 🤖 Trình bày Phân tích Thị trường bằng AI (sản phẩm của TV3):**
     - Kết nối và hiển thị kết quả từ mô-đun ML của TV3 trên `650` tin `price_basis='room'`:
       - Thẻ chỉ số chất lượng mô hình (`MAE`, `RMSE`, `R²`, `Silhouette Score`),
       - Biểu đồ **Feature Importance** (yếu tố tác động mạnh nhất lên giá thuê),
       - Biểu đồ phân cụm phân khúc `K-Means` & bảng đặc trưng từng cụm,
       - Bảng **Top tin định giá bất thường (Giá hời / Giá cao bất thường)** cho phép chọn xem chi tiết thông số & cờ chất lượng,
       - Hộp tương tác **"Ước lượng giá tham chiếu bằng AI"**: TV4 nhận thông số đầu vào → gọi hàm `estimate_fair_price()` của TV3 → hiển thị kết quả dự báo & phân khúc.
  3. **Tab 3 — 💬 Giao diện Trợ lý AI Hỏi đáp Báo cáo (RAG + Gemini từ TV3):**
     - Khung chat hỏi đáp về thị trường 3 quận + các câu hỏi mẫu gợi ý sẵn.
     - Nút **"Sinh tóm tắt báo cáo (Executive Summary)"** gọi hàm `summarize_slice()` của TV3 cho bộ lọc đang chọn.
     - Luôn hiển thị khối **"Dẫn chứng dữ liệu truy xuất"** (bảng số liệu & danh sách `listing_id` thật) bên dưới câu trả lời để kiểm chứng AI không bịa số.
  4. **Tab 4 — 🔍 Tra cứu Dữ liệu Sạch & Chất lượng Tin (Read-only):**
     - Thay cho luồng *"Tìm phòng + Giỏ so sánh 2–4 phòng + Bản đồ điểm giả lập"* cũ: hiển thị bảng tra cứu `672` tin đã làm sạch của TV1 (lọc theo quận, loại phòng, cơ sở giá, cờ chất lượng `POSSIBLE_DUPLICATE`, `MISSING_POSTED_AT`) và khung xem chi tiết từng tin đọc-only theo `listing_id` (tách rõ tiền thuê, phí phụ trội, tiền cọc, tiện ích 3 trạng thái).

---

## 3. Các lỗi kỹ thuật hiện có trong `src/frontend/` TV4 cần sửa

| Mức độ | Điểm lệch hiện tại | Tệp / Vị trí cụ thể | Cách sửa cụ thể |
|---|---|---|---|
| **Nghiêm trọng** | **1. Lệch cấu trúc `fees_json` — luôn hiện `"Chưa có dữ liệu"`** | `src/frontend/ui/components.py` (`FEE_LABELS`, `format_fees_breakdown`, dòng 11–71) | Hỗ trợ chuẩn nested JSON TV1 (`{"electricity": {"amount": 4000, "unit": "vnd_per_kwh", "status": "known"}, "parking": {"status": "free"}}`) hoặc đọc cột tách sẵn từ `mart_listings` TV2; sửa ngay tình trạng 332/672 tin có phí bị báo thiếu. |
| **Cao** | **2. Lệch bộ mã `geo_confidence` & `quality_flags_json`** | `src/frontend/ui/components.py` (`GEO_CONFIDENCE_LABELS`, dòng 20–25; `QUALITY_FLAG_LABELS`, dòng 122–134) | Map đủ 4 mã chuẩn TV1 (`confirmed`, `approximate`, `area_only`, `unknown`) và toàn bộ 9 mã IN HOA trong `data/reference/quality_flag_catalog.csv` (`GEO_AREA_ONLY`, `MISSING_POSTED_AT`, `POSSIBLE_DUPLICATE`...). |
| **Cao** | **3. Hàm `count_missing_fields` đếm sai trên dữ liệu TV1** | `src/frontend/ui/components.py` (dòng 137–151) | Đếm thiếu phí khi **không** có phí nào có `status in ("known", "free", "included")` (hiện tại 340 tin toàn `unknown` vẫn bị đếm là đủ phí); đếm thiếu tiện ích khi toàn bộ 8 key là `None`; coi `geo_confidence in ("area_only", "unknown")` là thiếu tọa độ. |
| **Cao** | **4. Chưa kết nối Supabase Data Mart của TV2** | `src/frontend/providers/`, `src/frontend/app.py`, `src/frontend/ui/bi_view.py` | Bổ sung `SupabaseProvider` đọc `mart_listings` và 3 view `mart_*` của TV2 qua `SUPABASE_URL` + `SUPABASE_ANON_KEY`, fallback tự động về `data/listings.csv` khi chưa có cấu hình Supabase / mất mạng. |
| **Trung bình** | **5. Lệch Schema kiểm tra & dư thừa dữ liệu mẫu `23` cột** | `src/frontend/config.py` (`REQUIRED_LISTING_COLUMNS`), `src/frontend/fixtures/sample_listings.csv`, `src/frontend/README.md` | Thêm `record_status`, `is_representative`, `duplicate_status` vào `REQUIRED_LISTING_COLUMNS` để tránh nạp nhầm `listings_all.csv`; bỏ bộ mẫu tìm trọ `23` cột lệch chuẩn và đọc động danh mục `room_types.csv`, `amenity_catalog.csv` từ `data/reference/`. |

---

## 4. Kiểm thử cần cập nhật ở TV4

1. Cập nhật `src/frontend/tests/` cho cấu trúc Portal Báo cáo BI + AI mới:
   - Test `format_fees_breakdown` đọc chuẩn nested `fees_json`, test `GEO_AREA_ONLY` / `POSSIBLE_DUPLICATE`, test `count_missing_fields` với 5 phí `status="unknown"`.
   - Test `SupabaseProvider` (mock HTTP response từ Supabase + fallback đọc đúng `672` dòng từ `data/listings.csv`).
   - Test lớp gọi/hiển thị cho `estimate_fair_price()` và `ask_rag_assistant()` của TV3, bảo đảm không tự tính lại công thức AI/BI trong UI.
2. Chạy `python nhom11-65httt/src/frontend/scripts/run_checks.py` đạt 100% và chạy thử `streamlit run nhom11-65httt/src/frontend/app.py`.
