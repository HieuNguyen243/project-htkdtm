# Bàn giao dữ liệu Supabase - TV2

## 1. Thông tin hệ thống

- Dự án: Hệ thống phân tích thị trường phòng trọ.
- Phân hệ: Cơ sở dữ liệu và Business Intelligence.
- Thành viên phụ trách: Trần Thị Minh Thư.
- Cơ sở dữ liệu: PostgreSQL trên Supabase.
- Batch: v20261129_1139_bi_fix01.
- Tổng số bản ghi: 672.
- Import thành công: 672.
- Import thất bại: 0.

## 2. Phạm vi dữ liệu

| Khu vực | Số tin |
|---|---:|
| Cầu Giấy | 233 |
| Đống Đa | 229 |
| Thanh Xuân | 210 |
| Tổng | 672 |

Trong đó:
- 650 tin thuê theo phòng.
- 22 tin thuê theo người.

## 3. Data Mart dùng chung

| Data Mart | Mục đích |
|---|---|
| analytics.mart_listings | Dữ liệu phòng trọ cho AI và Web |
| analytics.mart_market_summary | Thống kê thị trường |
| analytics.mart_affordability | Phân tích khả năng chi trả |
| analytics.mart_data_quality | Đánh giá chất lượng dữ liệu |

## 4. Cấu hình kết nối

Di chuyển đến thư mục src/backend/bi.

Sao chép .env.reader.example thành .env.reader.

Điền mật khẩu BI Reader được cung cấp riêng.

Không đưa mật khẩu lên GitHub.
Không sử dụng tài khoản quản trị Supabase cho AI hoặc Web.

Cài đặt thư viện:

    python -m pip install -r requirements.txt

## 5. Module kết nối dùng chung

File: src/backend/bi/cloud_database.py

Ví dụ chạy từ thư mục src/backend/bi:

    from cloud_database import fetch_mart

    listings = fetch_mart("mart_listings")
    market = fetch_mart("mart_market_summary")
    affordability = fetch_mart("mart_affordability")
    quality = fetch_mart("mart_data_quality")

    print(len(listings))

Kết quả kỳ vọng với batch hiện tại: 672.

## 6. Bàn giao cho TV3 - AI

- Sử dụng mart_listings làm nguồn dữ liệu.
- Không cần import lại CSV vào PostgreSQL local.
- Kiểm tra price_basis trước khi so sánh giá.
- Xử lý giá trị thiếu trước khi tính điểm.
- Không coi dữ liệu thiếu là giá trị bằng 0.
- Không sử dụng vị trí khu vực như tọa độ chính xác.

TV3 chịu trách nhiệm tích hợp module vào phân hệ AI.

## 7. Bàn giao cho TV4 - Web

- Sử dụng module cloud_database.py ở phía server.
- Không đưa thông tin đăng nhập PostgreSQL ra trình duyệt.
- Sử dụng 4 Data Mart để hiển thị dữ liệu và KPI.
- Tích hợp 3 Dashboard Superset.

Địa chỉ Superset local:

    http://localhost:8089

Dashboard:

    /superset/dashboard/phongtro-market/
    /superset/dashboard/phongtro-affordability/
    /superset/dashboard/phongtro-quality/

TV4 chịu trách nhiệm tích hợp vào giao diện Web.

## 8. Hạn chế dữ liệu

- Thiếu thông tin đặt cọc: 637 tin.
- Thiếu thông tin phí: 340 tin.
- Thiếu phường: 80 tin.
- Nghi ngờ trùng lặp: 66 tin.
- Thiếu ngày đăng: 56 tin.
- Thiếu diện tích: 1 tin.
- Vị trí chỉ xác định theo khu vực: 672 tin.

## 9. Bảo mật và phạm vi sử dụng

- BI Reader chỉ được đọc các view analytics được cấp quyền.
- Không chia sẻ tài khoản Admin hoặc Importer.
- Không commit các file môi trường chứa mật khẩu.
- Dữ liệu thực tế cần được xác nhận quyền chia sẻ.
- Không công khai dữ liệu nguồn khi chưa được phép.

