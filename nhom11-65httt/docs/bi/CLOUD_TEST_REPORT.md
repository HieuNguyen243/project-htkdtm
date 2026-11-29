# Báo cáo kiểm thử phân hệ CSDL và BI Cloud

## 1. Môi trường kiểm thử

- PostgreSQL: Supabase Cloud.
- Apache Superset: 6.1.0.
- Python: 3.12.
- Docker Compose.
- Ngày kiểm thử: 29/11/2026.

## 2. Kết quả kiểm thử

| ID | Nội dung | Kết quả thực tế | Trạng thái |
|---|---|---|---|
| TC01 | Kết nối Supabase | Kết nối thành công | PASS |
| TC02 | Import dữ liệu | 672/672 bản ghi | PASS |
| TC03 | Bản ghi bị từ chối | 0 | PASS |
| TC04 | Reader đọc Data Mart | Thành công | PASS |
| TC05 | Reader truy cập schema core | Bị từ chối | PASS |
| TC06 | Tổng số tin | 672 | PASS |
| TC07 | Số tin thuê theo phòng | 650 | PASS |
| TC08 | Số tin thuê theo người | 22 | PASS |
| TC09 | Giá trung vị | 3.800.000 VND | PASS |
| TC10 | Ngân sách 3 triệu | 217 tin | PASS |
| TC11 | Tỷ lệ phù hợp 3 triệu | 33,38% | PASS |
| TC12 | Độ phủ giá theo phòng | 100% | PASS |
| TC13 | Superset kết nối Cloud | Thành công | PASS |
| TC14 | Đối chiếu KPI Dashboard D2 | Khớp SQL | PASS |
| TC15 | Tạo 3 Dashboard | Đã tạo | PASS |
| TC16 | Kiểm thử toàn bộ biểu đồ | Chờ xác nhận | PENDING |
| TC17 | Kiểm thử toàn bộ bộ lọc | Chờ xác nhận | PENDING |
| TC18 | Triển khai môi trường sạch | Chưa kiểm thử | PENDING |

## 3. Kết quả phân tích khả năng chi trả

| Ngân sách tối đa | Số tin | Tỷ lệ |
|---|---:|---:|
| 2 triệu | 66 | 10,15% |
| 3 triệu | 217 | 33,38% |
| 4 triệu | 371 | 57,08% |
| 5 triệu | 536 | 82,46% |

Mẫu phân tích gồm 650 tin thuê theo phòng có giá hợp lệ.

## 4. Kết luận

Hệ thống đã nhập thành công 672 bản ghi thực tế
vào PostgreSQL trên Supabase.

Các Data Mart có thể cung cấp nguồn dữ liệu thống nhất
cho phân hệ BI, AI và Web.

Ba Dashboard đã được triển khai trên Apache Superset.

Cần hoàn thành kiểm thử toàn bộ biểu đồ, bộ lọc
và triển khai trên môi trường sạch trước nghiệm thu.


## Doi chieu chi so tien ich

Tong so ban ghi: 672.

- Co it nhat mot tien ich true: 636.
- Tat ca tien ich deu null: 32.
- Co false nhung khong co true: 4.
- JSON rong hoac NULL: 0.
- Khong co tien ich true: 36.

Chi so missing_amenities_count do muc do
thieu toan bo thong tin tien ich.

Chi so no_confirmed_amenities_count do so tin
khong co tien ich nao duoc xac nhan la co.

Hai chi so co y nghia khac nhau.
Khong thay doi du lieu goc de ep khop KPI.

