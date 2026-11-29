# Đặc tả thuật toán gợi ý phòng trọ (Thành viên 3)

## 1. Phạm vi
Module nhận danh sách tin phòng trọ đã được thành viên 1 chuẩn hóa và hồ sơ nhu cầu do thành viên 4 gửi. Module không thu thập dữ liệu, không khử trùng lặp, không quản lý database, không dự đoán giá và không xây dựng giao diện.

## 2. Luồng xử lý
1. Kiểm tra đầu vào và tham số.
2. Lọc điều kiện cứng: ngân sách, đơn vị giá, loại phòng, sức chứa, tiện ích bắt buộc, bán kính, cờ chất lượng/trùng lặp từ nguồn.
3. Chấm điểm đa tiêu chí cho các tin đủ điều kiện.
4. Sắp xếp giảm dần theo điểm; nếu bằng điểm, `listing_id` tăng dần.
5. Trả về top_k, giải thích, cảnh báo và danh sách bị loại.

## 3. API
`recommend(listings: list[dict], preferences: dict, config: dict | None) -> dict`

### Preferences tối thiểu
- `budget_vnd`: số dương.
- `budget_basis`: `room` hoặc `person`, mặc định `room`.
- `cost_mode`: MVP dùng `rent_only`.
- `required_amenities`: tiện ích bắt buộc.
- `desired_amenities`: tiện ích mong muốn.
- `top_k`: số nguyên dương, tối đa theo config.
- `as_of`: ngày tham chiếu ISO `YYYY-MM-DD` để kết quả tái lập.

### Listing
- `listing_id`, `price_vnd`, `price_basis`, `room_type`, `capacity`.
- `distance_km` chỉ dùng nếu tọa độ có độ chính xác phù hợp.
- `amenities`: map tên tiện ích sang `true`, `false` hoặc `null` (chưa rõ).
- `observed_at`, `area_m2`, `address`.
- `is_duplicate`, `quality_status` là nhãn do bước dữ liệu cung cấp.

## 4. Quy tắc dữ liệu thiếu
- Giá thiếu hoặc sai đơn vị: không qua lọc ngân sách.
- Tiện ích bắt buộc `null`: không qua lọc; giải thích là chưa rõ, không kết luận là không có.
- Khoảng cách thiếu khi bật bán kính: không qua lọc.
- Tiện ích mong muốn chưa rõ: không được tính là có.
- Phí chưa biết không được coi bằng 0. MVP chỉ xếp hạng theo tiền thuê.
- Không tự chia giá phòng cho sức chứa để suy ra giá/người.

## 5. Giới hạn
Khoảng cách là khoảng cách địa lý theo dữ liệu đầu vào, không phải thời gian di chuyển. Điểm số không phải xác suất phòng còn trống.
