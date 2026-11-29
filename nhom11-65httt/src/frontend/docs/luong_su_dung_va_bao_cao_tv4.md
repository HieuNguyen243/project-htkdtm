# Tài Liệu Luồng Sử Dụng, Kiểm Thử & Demo Cổng BI & AI (TV4)

**Phân hệ:** Giao diện Streamlit & Tích hợp Hệ thống (100% Read-only, 0 CRUD)  
**Thành viên phụ trách:** Trịnh Khắc Hưng (`2351160526` — TV4)  
**Tích hợp trực tiếp:** Dữ liệu TV1 (`listings.csv` 672 tin, 36 cột) • BI/Data Mart TV2 (`SupabaseProvider` + 3 Dashboard Superset) • AI/RAG TV3 (`src/backend/ai/`)

---

## 1. Kiến trúc 4 Tab & Bộ lọc chung

```text
[Sidebar: Bộ lọc Quận / Loại phòng / Cơ sở giá / Nguồn + Superset URL + GEMINI_API_KEY]
        │
        ├──► Tab 1 — Dashboard BI (TV2): Nhúng 3 Dashboard Superset (8089) hoặc xem Data Mart Preview
        ├──► Tab 2 — Phân tích AI / ML (TV3): MAE/RMSE/R², Permutation Importance, K-Means, Định giá tham chiếu, Bất thường giá
        ├──► Tab 3 — Chatbot RAG + Gemini (TV3): Executive Summary theo lát cắt, hỏi đáp có dẫn chứng mã tin thật
        └──► Tab 4 — Tra cứu Dữ liệu Sạch (TV1): Lọc theo cờ chất lượng, xem chi tiết 36 trường (thuê/cọc/phí lồng/tiện ích)
```

---

## 2. Kiểm thử trước bàn giao

1. Chạy kiểm tra tự động TV4 (`compile` cú pháp + kiểm tra fixture + unit test):
   ```bash
   python nhom11-65httt/src/frontend/scripts/run_checks.py
   ```
2. Khởi chạy giao diện Streamlit (khuyến nghị chạy bằng môi trường Python đã cài `scikit-learn` và `google-genai` từ `src/frontend/requirements.txt`):
   ```bash
   streamlit run nhom11-65httt/src/frontend/app.py
   ```

---

## 3. Kịch bản Demo 4 Tab (Read-only)

1. **Tab 1 — Dashboard BI (TV2):** Kiểm tra trạng thái Apache Superset (`http://localhost:8089`). Khi Superset bật, xem trực tiếp 3 dashboard (`phongtro-market`, `phongtro-affordability`, `phongtro-quality`); khi chưa bật Docker/Supabase, xem ngay bảng trung vị theo quận (`Đống Đa: 3.850.000 đ`, `Cầu Giấy: 3.800.000 đ`, `Thanh Xuân: 3.800.000 đ`), độ phủ ngân sách và chỉ số chất lượng dữ liệu.
2. **Tab 2 — Phân tích AI / ML (TV3):** Trình bày chỉ số `RandomForestRegressor` (`MAE`, `RMSE`, `R²`) so với Baseline, yếu tố tác động giá, 3 phân khúc K-Means, thử form **Ước lượng giá tham chiếu AI**, và xem Top tin giá thấp/cao bất thường kèm cảnh báo kiểm chứng.
3. **Tab 3 — Trợ lý AI Hỏi đáp (TV3):** Chọn câu hỏi mẫu (ví dụ *"Với ngân sách dưới 3 triệu/tháng..."*) hoặc bấm **Sinh tóm tắt điều hành** — chứng minh kết quả kèm **Khối dẫn chứng dữ liệu thật** và hoạt động ổn định cả khi có hoặc không có `GEMINI_API_KEY`.
4. **Tab 4 — Tra cứu Dữ liệu Sạch (TV1):** Lọc theo cờ `POSSIBLE_DUPLICATE` hoặc `MISSING_POSTED_AT`, mở chi tiết 1 tin đăng để minh họa tách biệt tiền thuê / tiền cọc, biểu phí lồng (`known` / `free` / `included` / `unknown`) và tiện ích 3 trạng thái (`Có` / `Không có` / `Chưa biết`).
