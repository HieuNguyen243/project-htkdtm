# HƯỚNG DẪN BÀN GIAO SUPABASE DATA MART

## 1. Thông tin chung

- Phụ trách: TV2 - CSDL và BI.
- Cơ sở dữ liệu: Supabase PostgreSQL Cloud.
- Batch: v20261129_1139_bi_fix01.
- Tổng số tin đăng: 672.
- Số trường dữ liệu gốc: 36.
- Số trường BI bổ sung: 9.
- Tổng số trường: 45.
- Số Data Mart: 6.
- Số Dashboard: 3.

## 2. Cấu hình kết nối

SUPABASE_URL=https://ssffyglrrcobokmujtfq.supabase.co
SUPABASE_ANON_KEY=<key được cung cấp riêng>

Không đưa mật khẩu hoặc secret key lên GitHub.

API anon chỉ được sử dụng khi quyền chia sẻ công khai
đã được phê duyệt.

## 3. Danh sách Data Mart

| Data Mart | Mục đích | Số dòng hiện tại |
|---|---|---:|
| mart_listings | Chi tiết tin đăng | 672 |
| mart_market_summary | Thống kê giá thuê | 17 |
| mart_affordability | Khả năng chi trả | 1 |
| mart_data_quality | Chất lượng dữ liệu | 1 |
| mart_affordability_by_district | Khả năng chi trả theo quận | 6 |
| mart_data_quality_by_source | Chất lượng theo nguồn | 3 |

## 4. Ví dụ kết nối REST API

```python
import os
import requests

url = os.environ["SUPABASE_URL"].rstrip("/")
key = os.environ["SUPABASE_ANON_KEY"]

response = requests.get(
    url + "/rest/v1/mart_listings",
    headers={
        "apikey": key,
        "Authorization": "Bearer " + key
    },
    params={"select": "*", "limit": 1000},
    timeout=30
)

response.raise_for_status()
listings = response.json()

print("Total listings:", len(listings))
```

Ví dụ sử dụng legacy anon key.
Khi dữ liệu vượt quá 1000 dòng cần bổ sung phân trang.

## 5. Bàn giao cho TV3 - AI

- Sử dụng mart_listings làm dữ liệu đầu vào.
- Giữ nguyên 36 trường gốc của TV1.
- Có thể sử dụng thêm 9 trường BI.
- Không thay thế dữ liệu NULL bằng 0.
- Phân biệt giá theo phòng và giá theo người.
- Không suy diễn vị trí chính xác từ area_only.
- Không thực hiện lại quy trình thu thập dữ liệu.

## 6. Bàn giao cho TV4 - Frontend

- Kết nối các Data Mart qua REST API khi được phép.
- Hiển thị danh sách phòng trọ.
- Hiển thị kết quả AI.
- Sử dụng KPI từ Data Mart.
- Tích hợp 3 Dashboard Superset.
- Không cần tạo lại cơ sở dữ liệu phòng trọ local.
- Không cần viết lại Dashboard của TV2.

## 7. Khởi chạy Superset

Di chuyển đến thư mục src/backend/bi.

Cấu hình .env và .env.reader theo các file mẫu.

Chạy:

    bash setup_bi_cloud.sh

Dashboard D1 - Giá thuê:

http://localhost:8089/superset/dashboard/phongtro-market/

Dashboard D2 - Khả năng chi trả:

http://localhost:8089/superset/dashboard/phongtro-affordability/

Dashboard D3 - Chất lượng dữ liệu:

http://localhost:8089/superset/dashboard/phongtro-quality/

Các địa chỉ localhost chỉ sử dụng trên máy chạy Superset.

## 8. Lưu ý về dữ liệu

- Tổng số tin đăng: 672.
- Giá theo phòng: 650.
- Giá theo người: 22.
- Giá thuê phòng trung vị: 3800000 VND/tháng.
- Số phòng phù hợp ngân sách 3 triệu: 217 tin.
- Tỷ lệ phù hợp ngân sách 3 triệu: 33.38%.
- Thiếu thông tin phí: 340 tin.
- Thiếu toàn bộ thông tin tiện ích: 32 tin.
- Không có tiện ích được xác nhận: 36 tin.
- Nghi ngờ trùng lặp: 66 tin.
- Toàn bộ vị trí hiện ở mức area_only.

## 9. Kết quả kiểm thử

- Import dữ liệu: 672/672 PASS.
- REST API: 6/6 PASS.
- Data Mart: 8/8 PASS.
- Cấu trúc 36 trường gốc: PASS.
- Đối soát chất lượng dữ liệu: 10/10 PASS.
- Cài đặt Cloud trên máy TV2: PASS.
- Kiểm thử trên máy mới: chưa xác nhận.
- Kiểm thử quyền ghi API: chưa xác nhận.

## 10. Bảo mật và phân quyền

- Thành viên sử dụng quyền đọc dữ liệu.
- Không sử dụng service_role trong ứng dụng.
- Không chia sẻ tài khoản quản trị PostgreSQL.
- Không commit các file môi trường chứa mật khẩu.
- Sử dụng PostgreSQL Reader nếu chỉ chia sẻ nội bộ.
- Xác nhận quyền công bố dữ liệu trước khi mở API anon.
- Thu hồi quyền anon nếu chưa được phép công bố.

