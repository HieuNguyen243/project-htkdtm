# Báo cáo giao việc & tái cấu trúc AI (ML + RAG/Gemini) — Thành viên 3 (TV3)

**Người phụ trách:** Hoàng Phương Thảo (TV3 — Phân tích AI & RAG/Gemini Chatbot trên dữ liệu BI)  
**Ngày cập nhật:** 29/11/2026  
**Nguồn dữ liệu sử dụng:**
- **Làm NGAY (giai đoạn TV2 đang dựng Supabase):** Đọc trực tiếp tệp dữ liệu SẠCH [`nhom11-65httt/data/listings.csv`](../../data/listings.csv) (`672` tin đã qua ETL của TV1 — **không dùng raw `*_rooms.csv` và không dùng `listings_all.csv`**).
- **Khi TV2 hoàn tất Supabase:** Đọc qua lớp `DataRepository` dùng chung từ **`mart_listings`** và các view tổng hợp `mart_market_summary`, `mart_affordability`, `mart_data_quality` (giữ `data/listings.csv` làm fallback offline).  
**Thư mục phụ trách:** `src/backend/recommender/` *(hoặc mở rộng thành `src/backend/ai/`)*, `evaluation/`, `config/`, `tests/`, `docs/`

---

## 1. Tại sao TV3 cần thay đổi nhiều nhất (theo yêu cầu giảng viên)

- Ở bản cũ, TV3 chỉ xây một công thức tính tổng có trọng số (`0.35*cost + 0.25*location + ...`) phục vụ **lọc và xếp hạng tìm phòng trọ cho người thuê** (không dùng mô hình ML và không có AI phân tích/hỏi đáp dữ liệu).
- Theo yêu cầu mới của giảng viên môn **Kinh doanh thông minh**: hệ thống là **Báo cáo & Phân tích thị trường bằng công cụ BI và AI** (không phải web tìm trọ hay CRUD). Do đó TV3 chuyển trọng tâm sang **2 năng lực AI thực sự chạy trên 672 tin thật**:
  1. **Machine Learning khai phá & định lượng thị trường** (định giá tham chiếu, phát hiện giá bất thường, phân cụm phân khúc, yếu tố đẩy giá).
  2. **AI RAG Chatbot + Gemini API** (hỏi đáp tự nhiên và tóm tắt báo cáo thị trường có trích dẫn số liệu thật từ Data Mart / `listings.csv`, không bịa số).

---

## 2. Cơ chế chạy song song KHÔNG PHẢI ĐỢI TV2

Để TV3 làm việc được ngay mà khi TV2 xong Supabase chỉ cần gắn key là chạy chung:
- **Tuyệt đối KHÔNG đọc raw data (`phongtro123_rooms.csv`, `muaban_rooms.csv`, `mixstay_rooms.csv`)** vì raw data chưa khử trùng và chưa chuẩn hóa 36 cột.
- **Dùng đúng tệp sạch `data/listings.csv` (`672` dòng, `36` cột)** thông qua 1 hàm/class trung gian `DataRepository`:
  - TV3 viết mọi hàm phân tích AI nhận đầu vào là `DataFrame` / `list[dict]` chuẩn 36 cột (đồng thời tách riêng `price_basis == 'room'` gồm **`650`** tin khi phân tích giá/m² & train model).
  - Trong giai đoạn chưa có Supabase, `DataRepository` đọc `data/listings.csv` và tính bảng KPI tổng hợp bằng Pandas đúng công thức của TV2. Khi TV2 gửi `SUPABASE_URL` + `SUPABASE_ANON_KEY`, `DataRepository` tự đổi sang đọc `mart_listings` và `mart_*` trên Supabase — **TV3 không phải sửa 1 dòng code AI nào.**

---

## 3. Ba đầu việc cụ thể TV3 cần triển khai mới & sửa đổi

### Hạng mục 1: AI Phân tích thị trường (`scikit-learn` trên 650 tin `price_basis = 'room'`)

1. **Mô hình Định giá tham chiếu & Phát hiện tin giá bất thường (Regression + Anomaly Detection):**
   - Dùng `RandomForestRegressor` hoặc `GradientBoostingRegressor` (`scikit-learn`) dự báo giá thuê (`rent_vnd_month`) từ các đặc trưng đã chuẩn hóa: `district`, `ward` (nhóm top/other), `room_type`, `area_m2`, và các biến nhị phân từ `amenities_json` (điều hòa, thang máy/nóng lạnh, khép kín, máy giặt...).
   - Đánh giá minh bạch bằng chia tập hoặc cross-validation: ghi rõ **`MAE`**, **`RMSE`**, **`R²`** (so sánh với baseline chỉ đoán theo trung vị từng quận/loại phòng).
   - Tính phần dư (`residual = actual_rent - predicted_rent`): lọc ra bảng **Top phòng "giá hời bất thường"** (thực tế thấp hơn dự báo > 20–25%) và **Top phòng "giá cao bất thường"** (thực tế cao hơn dự báo > 25–30%) kèm cảnh báo dữ liệu cần kiểm chứng (`POSSIBLE_DUPLICATE`, thiếu phí...).
   - Xuất hàm `estimate_fair_price(features)` phục vụ hộp mô phỏng định giá AI trên giao diện TV4.

2. **Phân tích yếu tố tác động giá (Feature Importance / Price Drivers):**
   - Trích xuất độ quan trọng của từng thuộc tính (`area_m2`, `district`, `room_type`, các tiện ích) để trả lời trực tiếp câu hỏi BI: *Yếu tố nào tác động mạnh nhất tới mặt bằng giá thuê 3 quận?*

3. **Phân cụm phân khúc thị trường (`K-Means Clustering`):**
   - Chuẩn hóa các biến (`rent_vnd_month`, `area_m2`, `rent_per_m2`, số lượng tiện ích đã biết) và phân 650 tin thành `3–4` phân khúc rõ ràng (ví dụ: *Bình dân diện tích nhỏ*, *Trung cấp khép kín*, *Studio/Cao cấp*), đánh giá bằng **`Silhouette Score`** để phục vụ biểu đồ phân khúc trên UI TV4.

### Hạng mục 2: Trợ lý AI RAG Chatbot + Tích hợp Gemini API (`src/backend/ai/rag_chatbot.py`)

Xây dựng theo kiến trúc **Grounded RAG (Truy xuất dữ liệu thật trước → Giao Gemini diễn giải sau)** để bảo đảm **AI không bịa con số hay bịa mã tin**:

1. **Tầng Retrieval & Aggregation (không phụ thuộc LLM):**
   - Khi nhận câu hỏi tiếng Việt (ví dụ: *"Giá trung vị phòng studio ở Cầu Giấy bao nhiêu?"*, *"Quận nào có nhiều lựa chọn dưới 3 triệu nhất?"*, *"Nhận xét chất lượng dữ liệu nguồn Mua Bán?"*):
     - Tự động tổng hợp bảng KPI thật cho lát cắt tương ứng (từ `mart_market_summary` / `mart_affordability` / `mart_data_quality` hoặc Pandas aggregation trên `listings.csv` khi offline).
     - Dùng **TF-IDF + Cosine Similarity** (kèm lọc quận/loại phòng/mức giá nếu câu hỏi có nêu) truy xuất Top 5–8 tin đăng thật tiêu biểu nhất kèm `listing_id`, giá, diện tích, tiện ích, cờ chất lượng.
2. **Tầng Generation qua Gemini API (với Fallback an toàn):**
   - Dùng SDK `google-genai` gọi Gemini (ví dụ `gemini-2.5-flash`), truyền toàn bộ bảng KPI + Top tin thật vừa truy xuất làm context và yêu cầu prompt **chỉ trả lời dựa trên số liệu được cấp, bắt buộc kèm `cỡ mẫu (n)` và trích dẫn `listing_id`**.
   - **Bắt buộc có chế độ Fallback nội bộ:** Nếu chưa nhập `GEMINI_API_KEY`, hết quota hoặc mất mạng lúc bảo vệ, hệ thống tự trả lời mạch lạc từ mẫu định dạng + bảng số liệu + Top tin truy xuất từ tầng RAG, **không crash ứng dụng**.
   - **Bảo mật:** Đọc `GEMINI_API_KEY` từ biến môi trường / `st.secrets` / tham số truyền từ UI, tuyệt đối không ghi key vào code hay đẩy lên Git.
3. **Chức năng "Sinh tóm tắt báo cáo điều hành (Executive Summary)":**
   - Viết 1 hàm `summarize_slice(filtered_df, kpi_dict, api_key=None)` cho Tab BI của TV4 để tự động sinh 3–5 gạch đầu dòng nhận định thị trường theo bộ lọc người dùng đang chọn.

### Hạng mục 3: Dọn dẹp & xử lý các điểm lệch kỹ thuật cũ (nếu giữ module `recommender/` làm phần phụ)

- Đổi `"room_type": "studio"` → `"studio_mini"` trong `fixtures/sample_listings.json` và `sample_preferences.json`.
- Trong `scoring.py` & `filters.py` (nếu còn giữ tab tham khảo): tự động gán `weights["location"] = 0.0` khi tập dữ liệu chỉ có `geo_confidence = 'area_only'`; sửa `completeness_fields` theo tên cột TV1 và chỉ tính đủ `amenities` khi có ít nhất 1 giá trị khác `None`; bọc `json.loads` an toàn khi chuỗi rỗng.

---

## 4. Kiểm thử & đánh giá mới của TV3 (`evaluation/` & `tests/`)

1. Viết kiểm thử định lượng cho ML trên tập `650` tin `price_basis='room'` (lưu báo cáo `MAE`, `RMSE`, `R²`, `Silhouette Score` vào `docs/bao_cao_danh_gia.md`).
2. Viết test kiểm tra tầng **Grounded RAG**:
   - Đảm bảo câu trả lời RAG/Fallback luôn khớp đúng số liệu thống kê thực từ `listings.csv` (không trộn `person` vào `room`).
   - Kiểm tra an toàn khi `GEMINI_API_KEY` rỗng hoặc lỗi mạng -> chạy mượt chế độ fallback.
3. Bảo đảm đầu ra các hàm phân tích (`run_market_analytics`, `estimate_fair_price`, `ask_rag_assistant`, `summarize_slice`) khớp sạch sẽ với UI của TV4.
