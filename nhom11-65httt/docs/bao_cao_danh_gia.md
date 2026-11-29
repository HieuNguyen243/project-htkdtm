# Báo cáo Đánh giá Mô hình AI & Trợ lý Grounded RAG — Thành viên 3 (TV3)

**Nguồn dữ liệu đánh giá:** `nhom11-65httt/data/listings.csv` (`v20261129_1139`, `672` tin sạch từ TV1)  
**Tập mục tiêu phân tích giá & ML:** `650` tin có `price_basis = 'room'` (`649` tin có đủ `rent_vnd_month > 0` và `area_m2 > 0`; loại `1` tin `area_m2 = 0.0`)  
**Script tái lập toàn bộ kết quả:** `python nhom11-65httt/evaluation/run_tv3_evaluation.py`  
**Kết quả lưu trữ JSON:** `nhom11-65httt/evaluation/results/tv3_market_report.json`

---

## 1. Đánh giá Mô hình Định giá Tham chiếu (`RandomForestRegressor` vs Baseline)

- **Thiết lập:** Chia train/test `80/20` (`train = 519`, `test = 130`, `random_state = 42`). Đặc trưng gồm `area_m2`, `district`, `ward`, `room_type`, và 8 tiện ích cùng cờ `*_known` từ `amenities_json`.
- **Baseline đối chứng:** Dự báo bằng giá thuê trung vị theo nhóm `(district, room_type)`.

| Mô hình | MAE (VNĐ/tháng) | RMSE (VNĐ/tháng) | R² | Nhận xét |
|---|---:|---:|---:|---|
| **Baseline (Trung vị Quận × Loại phòng)** | `1,030,000` | `1,268,539` | `0.0824` | Chỉ giải thích ~8.2% biến thiên giá |
| **RandomForestRegressor (`n=300`)** | **`814,316`** | **`1,064,162`** | **`0.3543`** | Giảm MAE ~**20.9%** so với baseline (`R²` tăng `+0.2719`) |

- **Yếu tố tác động giá nổi bật (Permutation Importance):** `area_m2` dẫn đầu tuyệt đối, tiếp theo là trạng thái khai báo tiện ích (`kitchen_known`, `private_bathroom_known`, `washer_known`), `room_type` và `district`. Do dữ liệu tin đăng trên web thiếu thông số tầng lầu, ngõ hẻm cụ thể và nội thất chi tiết, `R² = 0.3543` là mức hợp lý và trung thực trên dữ liệu thực tế.

---

## 2. Phát hiện Giá Bất thường (5-Fold Out-of-Fold Residuals)

- **Phương pháp:** Dự báo out-of-fold 5-fold (`cross_val_predict`) trên `649` tin hợp lệ, tính độ lệch `(actual - predicted) / predicted`.
- **Kết quả:**
  - Giá thấp bất thường (`<= -20%`): **`140` tin** (`potential_bargain`).
  - Giá cao bất thường (`>= +25%`): **`96` tin** (`potential_overpriced`).
  - Mỗi tin đều gắn danh sách cảnh báo chất lượng (`duplicate_status`, `POSSIBLE_DUPLICATE`, `GEO_AREA_ONLY`, `MISSING_POSTED_AT`, `MISSING_FEE_INFO`) để người đọc không kết luận vội là "phòng rẻ tốt".

---

## 3. Phân cụm Phân khúc Thị trường (`K-Means Clustering`)

- **Xử lý ngoại lai trước phân cụm:** Lọc `1` tin ghi sai diện tích (`phongtro123:693204`, `area_m2 = 1.0`, giá `5.200.000 đ`), còn **`648` tin** (`area_m2 >= 5.0`).
- **So sánh `k = 3` và `k = 4` (StandardScaler trên 4 biến: `rent_vnd_month`, `area_m2`, `rent_per_m2`, `known_amenities`):**
  - `k = 3`: **Silhouette = `0.2987`**, kích thước cụm cân đối (`314`, `71`, `263` tin) → **Được chọn**.
  - `k = 4`: Silhouette = `0.2573` (`min_cluster_size = 58`).
- **3 phân khúc sau sắp xếp theo trung vị giá thuê:**
  1. **Phân khúc 1 — Bình dân tiết kiệm:** `314` tin (`48.5%`), trung vị **`2,800,000 đ`**, diện tích trung vị `20.0 m²`, đơn giá `133,333 đ/m²`.
  2. **Phân khúc 2 — Diện tích rộng (Đơn giá/m² thấp):** `71` tin (`11.0%`), trung vị **`4,500,000 đ`**, diện tích trung vị `40.0 m²`, đơn giá `109,091 đ/m²`.
  3. **Phân khúc 3 — Studio / Nhiều tiện nghi (Đơn giá/m² cao):** `263` tin (`40.6%`), trung vị **`4,800,000 đ`**, diện tích trung vị `25.0 m²`, đơn giá `189,286 đ/m²` (số tiện ích khai báo TB `4.69`).

---

## 4. Đánh giá Tầng Grounded RAG & Kiểm thử (`tests/test_ai_market.py`)

- Tầng Retrieval lọc lát cắt theo quận, loại phòng, ngưỡng giá, nguồn tin và xếp hạng bằng `TfidfVectorizer` + `cosine_similarity`, truyền KPI + Top tin thật (`listing_id`) vào Gemini (`gemini-2.5-flash`).
- Khi `GEMINI_API_KEY` trống hoặc lỗi mạng, hệ thống tự chuyển về chế độ `fallback` thống kê chính xác theo lát cắt (ví dụ tập `studio_mini` `104` tin trả đúng trung vị `4,800,000 đ` và tỷ lệ thực tế).
- Kiểm thử tự động `py -3.11 -m unittest nhom11-65httt/tests/test_ai_market.py -v` đạt **100% pass**.

*(Ghi chú tham khảo: Hệ thống gợi ý xếp hạng có trọng số cũ trước đây dùng Baseline giá tăng dần và `NDCG@5`, vẫn vượt `12/12` test trong `tests/test_recommender.py`, nhưng không còn là luồng chính của sản phẩm BI & AI).*
