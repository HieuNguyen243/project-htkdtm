# HỢP ĐỒNG DỮ LIỆU ĐẦU VÀO - TV2

## 1. Thông tin chung

- Đề tài: Hệ thống phân tích thị trường phòng trọ hỗ trợ sinh viên lựa chọn nơi ở.
- Nhóm: 11 - 65HTTT.
- Người thực hiện: Trần Thị Minh Thư.
- Nhiệm vụ: TV2-01.
- Bên cung cấp dữ liệu: Thành viên 1.
- Bên tiếp nhận dữ liệu: Thành viên 2.
- Schema version: 1.0.0-draft.1.
- Dataset version: v20261125_2139.
- Trạng thái hợp đồng: Dự thảo, chờ xác nhận bàn giao.

## 2. Mục đích

Thống nhất cấu trúc dữ liệu giữa phân hệ thu thập,
chuẩn hóa dữ liệu của TV1 và phân hệ PostgreSQL,
Business Intelligence của TV2.

TV2 không thực hiện lại quá trình thu thập, làm sạch
và loại bỏ trùng lặp thuộc trách nhiệm của TV1.

## 3. Các tệp dữ liệu đầu vào

| Tệp | Mục đích |
|---|---|
| listings.csv | Dữ liệu tin đăng đã được TV1 lựa chọn để công bố |
| manifest.json | Metadata, phiên bản, số dòng và checksum |
| listings_all.csv | Dữ liệu phục vụ đối soát nếu được phép bàn giao |
| reference/*.csv | Danh mục tham chiếu |

Định dạng dữ liệu:

- CSV mã hóa UTF-8, hỗ trợ BOM.
- Dòng đầu tiên chứa tên các cột.
- Giá thuê sử dụng đơn vị VND/tháng.
- Diện tích sử dụng đơn vị m2.
- Thời gian thu thập theo ISO 8601.
- Dữ liệu chưa biết không được tự động thay bằng 0.

## 4. Cấu trúc các trường dữ liệu

| Tên trường | Kiểu dữ liệu dự kiến | Ý nghĩa |
|---|---|---|
| listing_id | TEXT | Định danh ổn định của tin đăng |
| source_name | TEXT | Nguồn thu thập |
| source_record_key | TEXT | Mã tin tại nguồn |
| public_code | TEXT | Mã tin công khai tại nguồn |
| source_url | TEXT | Đường dẫn tin đăng |
| raw_ref | TEXT | Tham chiếu dữ liệu gốc |
| run_id | TEXT | Mã lần thu thập |
| content_hash | TEXT | Mã SHA-256 nội dung |
| collected_at | TIMESTAMPTZ | Thời gian thu thập |
| posted_at | TIMESTAMPTZ | Thời gian đăng tin |
| posted_date | DATE | Ngày đăng |
| expires_on | DATE | Ngày hết hạn |
| title | TEXT | Tiêu đề tin đăng |
| description_clean | TEXT | Nội dung đã chuẩn hóa |
| room_type | TEXT | Loại phòng |
| area_m2 | NUMERIC | Diện tích phòng |
| rent_vnd_month | BIGINT | Giá thuê theo tháng |
| price_basis | TEXT | Đơn vị tính giá |
| deposit_vnd | BIGINT | Tiền đặt cọc |
| deposit_months | NUMERIC | Số tháng đặt cọc |
| fees_json | JSONB | Thông tin các khoản phí |
| amenities_json | JSONB | Thông tin tiện ích |
| district | TEXT | Quận |
| ward | TEXT | Phường |
| address_clean | TEXT | Địa chỉ đã chuẩn hóa |
| latitude | NUMERIC | Vĩ độ |
| longitude | NUMERIC | Kinh độ |
| geo_confidence | TEXT | Độ tin cậy vị trí |
| max_occupants | INTEGER | Số người ở tối đa |
| available_rooms | INTEGER | Số phòng còn trống theo nguồn |
| duplicate_group_id | TEXT | Mã nhóm tin trùng |
| duplicate_status | TEXT | Trạng thái trùng lặp |
| is_representative | BOOLEAN | Tin đại diện |
| listing_status | TEXT | Trạng thái tin đăng |
| record_status | TEXT | Trạng thái chất lượng bản ghi |
| quality_flags_json | JSONB | Danh sách cờ chất lượng |

Các kiểu dữ liệu PostgreSQL trên là đề xuất thiết kế
của TV2, không thay thế đặc tả dữ liệu gốc của TV1.

## 5. Quy tắc định danh

listing_id được hình thành từ:

source_name:source_record_key

Mỗi listing_id đại diện cho một tin đăng tại nguồn.

Một tin đăng có thể xuất hiện trong nhiều đợt dữ liệu.

Mỗi cặp listing_id và batch_id chỉ có tối đa
một snapshot trong cơ sở dữ liệu.

## 6. Quy tắc kiểm tra dữ liệu

### 6.1. Giá thuê

- Giá thuê hợp lệ phải lớn hơn 0.
- Không tự suy diễn giá khi thiếu thông tin.
- Giá chưa biết được lưu dưới dạng NULL.

price_basis gồm:

- room: Giá thuê theo phòng.
- person: Giá thuê theo người.
- unknown: Chưa xác định đơn vị tính giá.

Không gộp giá theo phòng và giá theo người
để tính trung vị hoặc khả năng chi trả.

### 6.2. Diện tích

- Diện tích hợp lệ phải lớn hơn 0.
- Diện tích chưa biết được lưu dưới dạng NULL.
- Không tính giá trên m2 nếu diện tích không hợp lệ.
- Chỉ tính giá thuê trên m2 đối với giá theo phòng.

### 6.3. Tiền đặt cọc

- deposit_vnd không âm.
- deposit_months không âm.
- NULL biểu thị chưa có thông tin.
- Không tính tiền đặt cọc vào giá thuê hằng tháng.

### 6.4. Chi phí

fees_json lưu các khoản phí theo cấu trúc:

{
  "fee_code": {
    "amount": null,
    "unit": null,
    "status": "unknown"
  }
}

Các trạng thái:

- known: Đã biết.
- included: Đã bao gồm.
- free: Miễn phí.
- unknown: Chưa biết.
- not_applicable: Không áp dụng.

Không coi khoản phí chưa biết là miễn phí.

### 6.5. Vị trí

Phạm vi dữ liệu hiện tại:

- Đống Đa.
- Thanh Xuân.
- Cầu Giấy.

geo_confidence gồm:

- confirmed
- approximate
- area_only
- unknown

Không tự tạo tọa độ nếu nguồn không cung cấp
thông tin vị trí đủ tin cậy.

### 6.6. Chất lượng và trùng lặp

record_status gồm:

- accepted
- needs_review
- rejected

duplicate_status gồm:

- unique
- suspected
- confirmed
- unknown

TV2 sử dụng nhãn chất lượng và trùng lặp do TV1
cung cấp, không tự thực hiện lại thuật toán loại trùng.

Dữ liệu công bố phải tuân thủ quy tắc lựa chọn
tin đại diện của TV1.

### 6.7. Trạng thái tin đăng

listing_status gồm:

- expired
- unverified_available
- unknown

Không suy diễn tin đăng đã được cho thuê chỉ vì
tin không xuất hiện trong đợt dữ liệu tiếp theo.

## 7. Quản lý đợt nhập dữ liệu

Mỗi đợt nhập cần lưu:

- batch_id.
- schema_version.
- dataset_version.
- export_mode.
- data_origin.
- checksum.
- imported_at.
- import_status.
- total_rows.
- accepted_rows.
- rejected_rows.

Nguyên tắc:

1. Kiểm tra schema và checksum trước khi công bố.
2. Nhập lại cùng batch và checksum không tạo dữ liệu trùng.
3. Cùng batch nhưng checksum khác phải báo xung đột.
4. Batch mới phải giữ lại lịch sử dữ liệu trước đó.
5. Ghi nhận các lỗi nhập dữ liệu.
6. Dashboard chỉ sử dụng batch nhập thành công.

## 8. Tách biệt dữ liệu thực và dữ liệu giả lập

Dữ liệu thực sử dụng để phân tích thị trường
khi đã được phép tiếp nhận và sử dụng.

Dữ liệu giả lập sử dụng để kiểm thử:

- Quy trình nhập dữ liệu.
- Tính đúng đắn của KPI.
- Các trường hợp dữ liệu thiếu.
- Nhập lặp và cập nhật lịch sử.
- Hoạt động của dashboard.

Hai loại dữ liệu phải được lưu trữ tách biệt.

Không sử dụng dữ liệu giả lập để đưa ra kết luận
về thị trường phòng trọ thực tế.

## 9. Trạng thái bàn giao từ TV1

Ngày cập nhật: 29/11/2026.

- Phiên bản dữ liệu gốc: v20261129_1139.
- Batch nhập BI: v20261129_1139_bi_fix01.
- Nguồn dữ liệu: real.
- Cơ sở dữ liệu: Supabase PostgreSQL Cloud.
- Trạng thái nhập: succeeded.

| Chỉ tiêu | Số lượng |
|---|---:|
| Tin đăng công bố | 672 |
| Bản ghi nhập thành công | 672 |
| Bản ghi bị từ chối khi import | 0 |
| Đống Đa | 229 |
| Thanh Xuân | 210 |
| Cầu Giấy | 233 |
| Giá theo phòng | 650 |
| Giá theo người | 22 |
| Mixstay | 56 |
| Muaban | 74 |
| Phongtro123 | 542 |
| Tin nghi ngờ trùng | 66 |
| Thiếu phường | 80 |
| Thiếu ngày đăng | 56 |
| Thiếu diện tích | 1 |
| Thiếu đặt cọc | 637 |
| Thiếu toàn bộ phí | 340 |
| Thiếu toàn bộ tiện ích | 32 |
| Không có tiện ích được xác nhận | 36 |
| Vị trí area_only | 672 |

TV2 đã đối soát dữ liệu trực tiếp trên Supabase.

Một bản ghi có area_m2 bằng 0 được hiệu chỉnh
thành NULL trong batch BI riêng. Dữ liệu gốc TV1
được giữ nguyên.

Quyền chia sẻ dữ liệu phải được xác nhận riêng.
Kết quả kiểm thử kỹ thuật không thay thế phê duyệt
quyền sử dụng và công bố dữ liệu.

## 10. Tiêu chí nghiệm thu

- Xác định đầy đủ cấu trúc dữ liệu đầu vào.
- Thống nhất kiểu dữ liệu và đơn vị đo.
- Xác định quy tắc xử lý dữ liệu thiếu.
- Xác định quy tắc định danh và quản lý batch.
- Có khả năng kiểm tra dữ liệu bằng chương trình.
- Không trộn dữ liệu thực và dữ liệu giả lập.

## 11. Tài liệu tham chiếu

- ../ban_giao_tv1/dac_ta_du_lieu_v0_1.md
- ../ban_giao_tv1/huong_dan_chay_va_kiem_tra.md
- ../ban_giao_tv1/bao_cao_chat_luong_2026-11-25.md
- ../../data/manifest.json
- Nhiệm vụ chi tiết TV2 - CSDL và BI.

## 12. Các trường bổ sung trong Data Mart

mart_listings cung cấp 45 cột, gồm 36 cột gốc
của TV1 và 9 cột phục vụ phân tích BI.

| Tên trường | Ý nghĩa |
|---|---|
| data_origin | Phân biệt dữ liệu thực và giả lập |
| dataset_version | Phiên bản tập dữ liệu |
| elec_amount | Giá điện được trích từ fees_json |
| water_amount | Giá nước được trích từ fees_json |
| parking_status | Trạng thái phí gửi xe |
| known_fee_count | Số khoản phí có thông tin |
| known_amenity_count | Số tiện ích được xác nhận có |
| missing_amenities_info | Cờ thiếu toàn bộ thông tin tiện ích |
| rent_per_m2 | Giá thuê phòng trên mỗi m2 |

### 12.1. Quy tắc tính toán

- rent_per_m2 chỉ tính với price_basis = room,
  giá thuê hợp lệ và diện tích lớn hơn 0.
- known_fee_count đếm các khoản phí có trạng thái
  known, free hoặc included.
- known_amenity_count chỉ đếm giá trị true.
- missing_amenities_info = 1 khi không có tiện ích
  nào được xác định true hoặc false.
- Không đồng nhất NULL với false hoặc 0.
- elec_amount và water_amount cần được sử dụng
  cùng đơn vị trong fees_json.

### 12.2. Phân biệt chỉ số tiện ích

- Thiếu toàn bộ thông tin tiện ích: 32 tin.
- Không có tiện ích được xác nhận có: 36 tin.
- Có thông tin false nhưng không có true: 4 tin.

## 13. Hợp đồng Data Mart trên Supabase

| Data Mart | Phạm vi | Số dòng hiện tại |
|---|---|---:|
| mart_listings | Chi tiết tin đăng | 672 |
| mart_market_summary | Giá theo quận, loại phòng, đơn vị giá | 17 |
| mart_affordability | Tổng quan khả năng chi trả | 1 |
| mart_data_quality | Tổng quan chất lượng dữ liệu | 1 |
| mart_affordability_by_district | Khả năng chi trả theo quận và đơn vị giá | 6 |
| mart_data_quality_by_source | Chất lượng theo nguồn | 3 |

Số dòng trên tương ứng batch v20261129_1139_bi_fix01,
không phải số lượng cố định cho các batch tương lai.

## 14. Giao diện tích hợp

TV3 và TV4 có thể sử dụng:

- PostgreSQL Reader qua module cloud_database.py.
- Supabase REST API qua các public Data Mart
  khi quyền chia sẻ dữ liệu được phê duyệt.

Các endpoint REST:

- /rest/v1/mart_listings
- /rest/v1/mart_market_summary
- /rest/v1/mart_affordability
- /rest/v1/mart_data_quality
- /rest/v1/mart_affordability_by_district
- /rest/v1/mart_data_quality_by_source

Các thành viên chỉ được đọc dữ liệu.
Không sử dụng service_role hoặc tài khoản quản trị
trong mã nguồn ứng dụng.

## 15. Kết quả kiểm thử Cloud

- Import dữ liệu: 672/672 thành công.
- REST API: 6/6 PASS.
- Data Mart: 8/8 PASS.
- Kiểm tra cấu trúc API: đủ 36 cột gốc.
- Tổng số cột mart_listings: 45.
- Script setup_bi_cloud.sh: PASS trên máy hiện tại.
- Kiểm thử môi trường mới: chờ thực hiện.
- Kiểm tra quyền ghi REST API: cần xác nhận.

