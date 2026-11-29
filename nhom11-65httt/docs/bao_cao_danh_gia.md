# Kế hoạch đánh giá thuật toán

## Baseline
Dùng cùng tập dữ liệu và cùng bộ lọc điều kiện cứng; baseline sắp xếp các phòng đủ điều kiện theo giá thuê tăng dần, hòa điểm theo listing_id. Không so sánh trên các tập ứng viên khác nhau.

## Chỉ số
- Hard constraint violation rate: số kết quả vi phạm điều kiện cứng / số kết quả đề xuất. Mục tiêu 0.
- NDCG@5: chỉ tính khi có nhãn liên quan độc lập 0–3. Gain = 2^relevance - 1; discount = log2(rank + 1). Nếu IDCG=0, NDCG không xác định và phải báo số hồ sơ bị loại khỏi trung bình.
- Coverage: tỷ lệ hồ sơ có ít nhất một kết quả.
- Mean result count: số kết quả trung bình mỗi hồ sơ.
- Runtime: đo cùng máy, cùng dữ liệu, cùng cấu hình.

## Thiết kế dữ liệu đánh giá
Tạo 8–12 hồ sơ đa dạng: ngân sách thấp, ưu tiên gần trường, ưu tiên tiện ích, ở ghép, nhiều điều kiện bắt buộc, không có kết quả. Dữ liệu giả lập phải được đánh dấu riêng, không trộn với dữ liệu thực.

Nhãn liên quan 0–3 cần do người đánh giá gán độc lập dựa trên tiêu chí đã thống nhất, không xem điểm thuật toán trước khi gán. Nếu có thể, hai người gán một phần dữ liệu để kiểm tra độ nhất quán.

## Kiểm thử bổ sung cần thực hiện
Giá bằng ngân sách / vượt ngân sách; giá thiếu; sai đơn vị giá; tiện ích bắt buộc false/null; tọa độ thiếu hoặc không đủ chính xác; thay đổi trọng số; dữ liệu thiếu không được làm tăng trọng số phòng; danh sách rỗng; ít hơn top_k; cùng điểm; thay đổi thứ tự đầu vào; cùng as_of phải cho kết quả lặp lại.
