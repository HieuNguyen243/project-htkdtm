# Báo cáo việc cần sửa (CSDL Supabase Data Mart & 3 Dashboard BI) — Thành viên 2 (TV2)

**Người phụ trách:** Trần Thị Minh Thư (TV2 — Cơ sở dữ liệu PostgreSQL/Supabase, Data Mart & **3 Dashboard Apache Superset BI**)  
**Ngày cập nhật:** 29/11/2026  
**Căn cứ phân công:** [`Nhiem_vu_chi_tiet_cua_Thuw_CSDL_va_BI.pdf`](../Nhiem_vu_chi_tiet_cua_Thuw_CSDL_va_BI.pdf)  
**Nguồn dữ liệu đầu vào cố định từ TV1:** [`nhom11-65httt/data/listings.csv`](../../data/listings.csv) (`672` dòng, **36 cột**, `v20261129_1139`), [`data/manifest.json`](../../data/manifest.json) và [`data/reference/*.csv`](../../data/reference/)  
**Thư mục phụ trách:** `src/database/`, `src/backend/bi/`, `docs/bi/`

> **Quy tắc Git:** Dữ liệu TV1 trong `nhom11-65httt/data/` **không đặt vào `.gitignore`**. TV2 chỉ cần `git pull` là lấy được ngay tệp `listings.csv` sạch (`672` dòng).

---

## 1. Phạm vi sở hữu chuẩn của TV2 (Không giao sang TV4)

Theo đúng tài liệu phân công TV2, **Trần Thị Minh Thư chịu trách nhiệm trọn vẹn cả phần CSDL/Data Mart lẫn toàn bộ phần Báo cáo Dashboard BI (30 biểu đồ & 3 Dashboard Apache Superset)**:
- **Giữ nguyên các công sức đã làm tốt:** Toàn bộ định nghĩa KPI (`vw_market_price`, `vw_affordability`, `vw_listing_quality`), SQL đối chiếu và script [`src/backend/bi/superset/build_dashboards.py`](../../src/backend/bi/superset/build_dashboards.py) tạo **3 Dashboard BI** (`phongtro-market`, `phongtro-affordability`, `phongtro-quality`) đã rất chuẩn hướng BI.
- **TV4 (Trịnh Khắc Hưng) KHÔNG làm thay BI hay viết lại KPI của TV2** — TV4 chỉ nhúng/hiển thị kết quả BI mà TV2 cung cấp và xây giao diện cho AI/RAG của TV3.
- **Mục tiêu cần sửa ở TV2:** Chuyển CSDL từ Docker cục bộ + dữ liệu giả 7 dòng (`B001/B002`) sang **Supabase (PostgreSQL Cloud)** chạy **dữ liệu thật `672` tin của TV1**, và cấp Data Mart chỉ đọc cho **TV3**, **TV4** và **3 Dashboard Superset**.

---

## 2. Những điểm kỹ thuật TV2 cần sửa

| Điểm lệch hiện tại | Vị trí trong mã TV2 | Vấn đề thực tế | Cách sửa cụ thể |
|---|---|---|---|
| **1. Schema thiếu 2 cột (`34` vs `36` cột)** | `src/database/migrations/002_create_tables.sql`, `src/backend/bi/importer/validator.py`, `docs/bi/data_contract.md` | Thiếu `public_code` và `available_rooms` nên nạp `listings.csv` của TV1 bị lỗi `INVALID_CSV_COLUMNS` | Cập nhật bảng `listings` đủ **36 cột chuẩn TV1** (thêm `public_code TEXT`, `available_rooms INTEGER`), **giữ nguyên tên 36 cột gốc** để TV3/TV4 chuyển nguồn mượt từ `listings.csv` sang Supabase. |
| **2. Dữ liệu giả `B001/B002` & chặn cứng `synthetic`** | `src/backend/bi/importer/validator.py` (dòng 37), `src/backend/bi/superset/build_dashboards.py` (dòng 8 & 51) | Importer ném `ONLY_SYNTHETIC_DATA_ALLOWED`; cả 3 Dashboard Superset lọc cứng `ORIGIN='synthetic'` nên chỉ thấy 7 dòng giả | Bỏ chặn `synthetic`, nạp trực tiếp `data/listings.csv` (`data_origin = 'real'`), và sửa `ORIGIN = 'real'` trong `build_dashboards.py` để cả 30 biểu đồ Superset hiển thị đúng `672` tin thật. |
| **3. Tách Docker Postgres cục bộ & lỗi quyền khi lên Supabase** | `src/backend/bi/docker-compose.yml`, `001_create_schema.sql`, `004_create_roles.sql`, `build_dashboards.py` (dòng 76) | Cả nhóm phải cài Docker Postgres (`5433`), tạo role `bi_admin`/`bi_reader` (dễ lỗi quyền trên Supabase Cloud) và không gọi được qua Supabase REST API | Chuyển CSDL lên **Supabase Cloud**; đặt bảng & View Data Mart ở schema `public` (hoặc giữ view tương thích tên `vw_*` để `build_dashboards.py` kết nối thẳng vào URI PostgreSQL của Supabase), bật **RLS chỉ `SELECT`** cho `anon` key. |
| **4. Công thức `missing_fee_info` trong `vw_listing_quality.sql`** | `src/database/views/vw_listing_quality.sql` (dòng 48–59) | TV1 luôn sinh 5 key phí (`status='unknown'` nếu thiếu). Điều kiện `EXISTS (... status='unknown')` đánh dấu thiếu phí cả tin đã có tiền điện/nước | Đổi sang `NOT EXISTS (... status IN ('known','free','included'))` để đếm đúng `340/672` tin chưa có khoản phí nào (và bổ sung `known_fee_count` nếu cần). |
| **5. Chưa làm phẳng trường phí/tiện ích trong Data Mart** | `src/database/views/` | TV3 và TV4 tự parse `fees_json` / `amenities_json` rất dễ lệch key | Tách sẵn các cột phẳng tiện dùng (`elec_amount`, `water_amount`, `known_fee_count`, `known_amenity_count`...) ngay trong View `mart_listings` trên Supabase, vẫn giữ nguyên cột JSONB gốc. |

---

## 3. Quy trình 4 bước TV2 triển khai trên Supabase & Superset (làm 1 lần cho cả nhóm)

1. **Tạo Project Supabase miễn phí** (region Singapore).
2. **Chạy SQL khởi tạo trên Supabase SQL Editor:**
   - Tạo bảng `public.listings` đủ **36 cột chuẩn TV1** (các cột số/ngày rỗng để `NULL`, cột `*_json` dùng `JSONB`).
   - Tạo **4 View Data Mart (bật RLS `SELECT` chỉ đọc cho `anon` key, tuyệt đối không mở quyền ghi/sửa/xóa):**
     - **`mart_listings`** *(hoặc view tương thích `vw_listing_current`)*: Tập `672` tin `record_status = 'accepted' AND is_representative = TRUE`, đủ 36 cột + các cột tách sẵn từ `fees_json` (`elec_amount`, `water_amount`, `parking_status`, `known_fee_count`, `known_amenity_count`...) để **TV3** & **TV4** đọc trực tiếp.
     - **`mart_market_summary`** *(tương ứng `vw_market_price`)*: Giá min/P25/median/P75/max và `median_rent_per_m2` (**chỉ tính khi `price_basis = 'room'` và `area_m2 > 0`**) theo `district`, `room_type`, `price_basis`.
     - **`mart_affordability`** *(tương ứng `vw_affordability`)*: Số tin & tỷ lệ đạt ngưỡng `2tr / 3tr / 4tr / 5tr` theo `district`, `price_basis` + thống kê đặt cọc.
     - **`mart_data_quality`** *(tương ứng `vw_listing_quality`)*: Độ phủ theo `source_name`, thiếu phường (`80/672`), thiếu ngày đăng (`56/672`), thiếu toàn bộ phí (`340/672`), thiếu toàn bộ tiện ích (`32/672`), tin `suspected` (`66/672`), `area_only` (`672/672`).
3. **Import `nhom11-65httt/data/listings.csv` 1 lần** qua **Supabase Table Editor → Import Data from CSV**.
   - Kiểm tra nhanh bằng SQL: `SELECT district, COUNT(*) FROM mart_listings GROUP BY district;` phải trả về **`Đống Đa: 229`, `Thanh Xuân: 210`, `Cầu Giấy: 233`** (Tổng **672**).
4. **Cập nhật 3 Dashboard Apache Superset của TV2 chạy trên dữ liệu thật Supabase:**
   - Sửa `build_dashboards.py`: kết nối Superset Database URI tới PostgreSQL của Supabase (thay vì `@phongtro_bi_db:5432`) và đổi `ORIGIN = 'real'`.
   - Chạy `python superset/build_dashboards.py --bootstrap` tạo lại 30 biểu đồ cho 3 Dashboard (`phongtro-market`, `phongtro-affordability`, `phongtro-quality`) chạy **672 tin thật**, kiểm tra đối chiếu số liệu khớp SQL.
   - Gửi cho TV3 & TV4: **`SUPABASE_URL`**, **`SUPABASE_ANON_KEY`** (read-only) và đường dẫn/cách mở **3 Dashboard Superset BI** để TV4 nhúng vào cổng giao diện chung *(không commit mật khẩu DB hay `service_role` key lên Git)*.
