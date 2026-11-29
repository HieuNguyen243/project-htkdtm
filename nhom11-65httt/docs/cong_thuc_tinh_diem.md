# Công thức tính điểm

Điểm tổng thuộc [0, 100]:

`Score = 100 × Σ(w_i × s_i)`

Trọng số mặc định: chi phí 0.35, vị trí 0.25, tiện ích 0.20, độ mới 0.10, độ đầy đủ 0.10. Trọng số được chuẩn hóa tổng bằng 1.

- Chi phí: `s_cost = clamp(1 - C/B, 0, 1)` với C là giá thuê cùng đơn vị và B là ngân sách.
- Vị trí: `s_location = clamp(1 - d/R, 0, 1)` với d là khoảng cách km, R là bán kính tham chiếu.
- Tiện ích: số tiện ích mong muốn đã xác nhận có / tổng tiện ích mong muốn.
- Độ mới: `clamp(1 - age_days/T, 0, 1)`.
- Độ đầy đủ: số trường áp dụng đã biết / tổng trường áp dụng được cấu hình.

Nếu toàn bộ yêu cầu không sử dụng một tiêu chí (ví dụ không có tiện ích mong muốn), tiêu chí đó được tắt cho cả lượt truy vấn và các trọng số còn lại được chuẩn hóa một lần. Không chuẩn hóa riêng theo từng phòng. Dữ liệu thiếu ở tiêu chí đang hoạt động nhận 0 điểm và cảnh báo, tránh việc một phòng thiếu dữ liệu lại được lợi.

## Ví dụ đối chiếu
Với B=3.000.000đ/tháng/phòng, R=2km, T=30 ngày, ngày tham chiếu 2026-11-29:
- A: giá 2.400.000, cách 0,4km, 2/2 tiện ích, tin 3 ngày, đầy đủ dữ liệu. Điểm = 66.
- B: giá 1.800.000, cách 1,6km, 1/2 tiện ích, tin 3 ngày, đầy đủ dữ liệu. Điểm = 48.

## Phá hòa
Sắp xếp theo điểm giảm dần, sau đó `listing_id` tăng dần. Không dùng thứ tự đầu vào làm tiêu chí.
