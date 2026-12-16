# Cổng Báo Cáo Phân Tích Thị Trường Phòng Trọ Sinh Viên (BI & AI) — Phân Hệ Streamlit (TV4)

**Học phần:** Hệ Thống Kinh Doanh Thông Minh (HTKDTM) — Lớp 65HTTT  
**Giảng viên hướng dẫn:** ThS. Đỗ Oanh Cường  
**Thành viên phụ trách:** Trịnh Khắc Hưng (MSV: `2351160526` — TV4: Giao diện Streamlit & Trải nghiệm tích hợp)  
**Nhánh làm việc:** `feature/hungw-frontend-streamlit`  
**Phiên bản:** `3.0.0-market-reports` (100% Read-only, 0 CRUD)

## Giao diện báo cáo hiện tại

Website có hai tab và cửa sổ chatbot ở góc dưới bên phải.

- **Phân tích và nhận định thị trường** nhúng một dashboard Superset `phongtro-market`.
  Ba góc Giá thuê, Khả năng chi trả và Chất lượng dữ liệu được tổ chức thành ba tab
  bên trong dashboard. Người xem chuyển góc phân tích trực tiếp trong Superset.
- **Dữ liệu gốc** đọc Supabase theo đợt, có bộ lọc, phân trang, xem chi tiết và xuất CSV/JSON.
- **Nhận định AI** tính KPI từ Supabase theo bộ lọc riêng và gọi Gemini khi bấm tạo nhận định.
- **Chatbot** truy xuất CSV của hai đợt qua ChromaDB local, lấy 8 chunk gần nhất theo cosine.

Sidebar chọn đợt đã công bố, phiên mới chọn đợt mới nhất. Đổi đợt cập nhật guest token
cho dashboard tổng hợp. Bộ lọc Superset áp dụng các chart P/A/Q, các chart nhật ký B
có phạm vi toàn đợt. Nhận định AI có bộ lọc và mẫu tính KPI riêng.

Cấu hình trong `src/.env` gồm `DB_*`, `SUPERSET_URL`, thông tin đăng nhập Superset,
`GEMINI_API_KEY` và `GEMINI_MODEL`. Mô hình Gemini hiện dùng `gemini-3.5-flash-lite`.

Chạy từ thư mục nhóm sau khi cài dependency.

```powershell
python -m pip install -r src/frontend/requirements.txt
python -m streamlit run src/frontend/app.py
```

### Nhúng dashboard tổng hợp

```powershell
python src/backend/bi/superset/build_dashboards.py --mode cloud --batch-history --bootstrap --url http://localhost:8089 --user admin
python src/backend/bi/superset/configure_embedding.py --url http://localhost:8089 --user admin --origin http://localhost:8501 --origin http://127.0.0.1:8501
```

Script tạo một dashboard, ba tab và 30 chart, đồng thời hỗ trợ chuyển từ bộ ba
Dashboard trước đây. Website lấy embedded UUID qua API, dùng guest token giới hạn đợt.
Mã nhúng giữ `hideTab=false` để điều hướng nằm trong dashboard.

Chi tiết xem [bàn giao Superset](../../docs/bi/ban_giao_superset.md),
[hướng dẫn chatbot](../../docs/bi/chatbot_csv_chroma.md) và
[cấu trúc mã nguồn hiện hành](../../docs/cau_truc_ma_nguon.md).
Các mục kiến trúc và phân công phía dưới lưu thông tin bàn giao ban đầu của nhóm.

---

## 1. Kiến Trúc & Cấu Trúc Thư Mục `src/frontend/`

Ứng dụng đóng vai trò **Presentation Layer / Integration Portal**, tập trung vào báo cáo thị trường và kết nối dữ liệu của các thành viên:
- **TV1 (Nguyễn Ngọc Hiếu):** 672 tin sạch (36 cột chuẩn), bóc tách biểu phí lồng, 4 mã tọa độ, danh mục cờ chất lượng in hoa.
- **TV2 (Trần Thị Minh Thư):** 3 Dashboard Apache Superset BI (`phongtro-market`, `phongtro-affordability`, `phongtro-quality`) và 4 View Data Mart Supabase (`mart_listings`, `mart_market_summary`, `mart_affordability`, `mart_data_quality`).
- **TV3 (Hoàng Phương Thảo):** Mô hình Machine Learning định lượng thị trường (`RandomForestRegressor`, `K-Means`) và Trợ lý AI Grounded RAG + Google Gemini API trong `src/backend/ai/`.
- **TV4 (Trịnh Khắc Hưng):** Xây dựng Cổng Báo cáo Phân tích Streamlit 2 tab và cửa sổ hỏi đáp nổi, quản lý kết nối Superset, SupabaseProvider kèm offline fallback an toàn, và nhận định Gemini có số liệu đối chiếu.

```text
src/frontend/
├── app.py                      # Điểm chạy chính (2 tab và chatbot nổi)
├── config.py                   # Cấu hình 36 cột schema, danh mục động, Superset & Supabase & Gemini
├── requirements.txt            # Thư viện phụ thuộc
├── providers/
│   ├── collection_history.py   # Đọc quan sát gốc và lịch sử snapshot, giữ giá trị tại nguồn
│   ├── base.py                 # Nạp CSV 36 cột, validate schema
│   ├── supabase_provider.py    # Dual-source adapter kết nối 4 view Supabase Data Mart + offline fallback listings.csv
│   ├── market_report.py        # Thống kê có phạm vi và nhận định Gemini theo yêu cầu
│   └── ai_service.py           # Adapter cho chatbot và các dịch vụ AI TV3
└── ui/
    ├── bi_view.py              # Tab 1: Dashboard Superset (8089) + nhận định Gemini
    ├── ai_market_view.py       # Màn hình ML cũ, không gắn vào điều hướng hiện tại
    ├── rag_chat_view.py        # Cửa sổ hỏi đáp nổi: RAG + Gemini, tóm tắt và tin dẫn chứng
    ├── data_explorer_view.py   # Tab 2: Lọc, xem và tải dữ liệu gốc theo đợt/nguồn/khu vực
    ├── theme.py                # Giao diện và kiểu dáng Streamlit
    └── components.py           # Hàm định dạng: phí lồng TV1, 3 trạng thái tiện ích, 4 geo_confidence, 9 cờ chất lượng
```

---

## 2. Danh Sách 5 Lỗi Kỹ Thuật Đã Được Khắc Phục Triệt Để

| STT | Vấn đề ban đầu | Giải pháp kỹ thuật đã triển khai (TV4) |
|---|---|---|
| **1** | Lệch cấu trúc `fees_json` — luôn hiện `"Chưa có dữ liệu"` với 332/672 tin có phí | Viết lại `format_fees_breakdown` parse chuẩn nested JSON của TV1 (`electricity`, `water`, `service`, `parking`, `internet` chứa `amount`, `unit`, `status in ("known", "free", "included")`). |
| **2** | Lệch bộ mã `geo_confidence` & `quality_flags_json` | Map đủ 4 mã `geo_confidence` chuẩn TV1 (`confirmed`, `approximate`, `area_only`, `unknown`) và toàn bộ 9 mã IN HOA trong `data/reference/quality_flag_catalog.csv`. |
| **3** | Hàm `count_missing_fields` đếm sai | Cập nhật logic: đếm thiếu phí khi **không** có phí nào `known/free/included`; thiếu tiện ích khi toàn bộ 8 key là `None`; coi `area_only/unknown` là thiếu tọa độ điểm. |
| **4** | Chưa kết nối Supabase Data Mart của TV2 | Xây dựng mới `SupabaseProvider` kết nối PostgREST API đọc 4 bảng/view mart (`mart_listings`, `mart_market_summary`, `mart_affordability`, `mart_data_quality`) kèm cơ chế offline fallback tự động về `data/listings.csv`. |
| **5** | Lệch Schema kiểm tra & dữ liệu mẫu 23 cột | Thêm `record_status`, `is_representative`, `duplicate_status` vào `REQUIRED_LISTING_COLUMNS` (chuẩn đủ 36 cột TV1), cập nhật `sample_listings.csv` và đọc động danh mục từ `room_types.csv`, `amenity_catalog.csv`. |

---

## 3. Hướng Dẫn Khởi Chạy Ứng Dụng

### Lịch sử dữ liệu gốc ở tab 2

Tab này đọc các tệp gốc trong `data/batches/<đợt đang chọn>/raw/`.
Bộ đọc lịch sử còn hỗ trợ kho cũ và snapshot, nhưng giao diện chính luôn giới hạn
trong đợt sidebar đang chọn. Không thay thế dữ liệu
gốc bằng `listings.csv` hoặc `listings_all.csv`. Các giá trị chuỗi, giá tại nguồn,
mã có số 0 ở đầu và nội dung mô tả được giữ nguyên. Số bản ghi gốc có thể lớn hơn
số tin sạch trên báo cáo vì còn tin trùng, lịch sử hoặc bị loại sau ETL.

Mã đợt gốc (`collection_run_id` hoặc `run_id`) được ưu tiên nếu có trong tệp nguồn.
Với các tệp cũ không có mã này, nhóm theo đúng thời điểm `collected_at`; các cách
ghi múi giờ khác nhau nhưng cùng một thời điểm được gộp. Không gộp các lần thu
thập khác nhau trong cùng ngày và không dùng thời gian chạy ETL để tạo đợt giả.
Thời gian không hợp lệ/không có múi giờ được đưa vào nhóm **Chưa rõ đợt**.

Một mã tin xuất hiện tại hai thời điểm vẫn được giữ thành hai quan sát. Các bản
sao nguyên vẹn giữa tệp hiện tại và snapshot được gộp để không tăng số lượng;
bản ghi trùng vốn có trong một tệp nguồn vẫn được giữ. Bộ lọc nguồn/khu vực phụ
thuộc đợt đang chọn, tự bỏ các lựa chọn không còn hợp lệ. Đổi bộ lọc trở về trang 1,
và đổi trang/bộ lọc không giữ lựa chọn dòng cũ khi dữ liệu đã thay đổi.

Chọn một dòng trong bảng để xem nội dung, tệp nguồn, số hàng CSV và mọi trường
gốc. CSV xuất các dòng khớp bộ lọc với schema hợp nhất và bảo vệ ô có thể bị bảng
tính xem là công thức. JSON giữ nguyên giá trị gốc, kèm đợt, tệp và hàng CSV.
Không có thao tác sửa/xóa bản ghi trên giao diện.

Bốn tệp nguồn tháng 11 được giữ trong `data/batches/november_2026_01/raw/`
và được kiểm tra bằng checksum trong manifest của đợt. Thời điểm lưu bản sao
không phải đợt thu thập mới. Pipeline với `--snapshot` tiếp tục lưu nguyên byte các tệp nguồn
vào `data/releases/<version>/raw/`, kèm checksum trong `raw_files` của manifest.
Scheduler đã gọi pipeline với snapshot. Nếu chạy thủ công, dùng:

```powershell
python nhom11-65httt/src/backend/bot/pipeline.py --snapshot
```

Tùy chọn trên chạy thu thập rồi ETL. Thêm `--skip-scrape` nếu chỉ xử lý tệp đã có.
Chạy nhiều lần trong cùng phút sẽ tạo phiên bản khác thay vì ghi đè snapshot.
Các đợt cũ đã bị ghi đè và không có bản lưu gốc không thể khôi phục từ dữ liệu hiện tại.

### Phạm vi dữ liệu của chatbot

Prompt hệ thống và các mẫu phản hồi ngắn nằm trong
[`src/backend/ai/chat_policy.py`](../backend/ai/chat_policy.py).
Trả lời thông thường ưu tiên 1–3 câu, tối đa 100 từ. Khi không thể xử lý, phản hồi
cố định tối đa 2 câu/50 từ, nêu đúng giới hạn và một bước tiếp theo; các mẫu này
chạy ngay trong mã, không phụ thuộc Gemini đang hoạt động.

- Ngoài phạm vi: nhắc lại ba khu vực và các chỉ số chatbot hỗ trợ, không đổ ra KPI không liên quan.
- Thiếu dữ liệu/không có kết quả: nói rõ tình trạng, đề nghị thử lại hoặc nới điều kiện.
- Chưa có kết quả mô hình: không tạo sai số/dự báo bằng 0; gợi ý hỏi thống kê giá hoặc số tin.
- Không có lịch sử/không đo được nhu cầu: không suy luận xu hướng hoặc nhu cầu thực tế từ tin đăng.
- Không xác minh được còn phòng/liên hệ: hướng đến liên kết nguồn.
- Thiếu khóa, lỗi xác thực, hết hạn mức, timeout, lỗi mạng, phản hồi rỗng/bị chặn:
  dùng mã lỗi nội bộ ổn định, không hiển thị API key, stack trace hay đường dẫn máy.

Nếu vẫn tính được chỉ số người dùng hỏi từ dữ liệu cục bộ, chatbot trả chỉ số đó
và ghi rõ nguồn thay vì đưa một bản thống kê dài. Các trường hợp không thể trả lời
có dữ liệu căn cứ sẽ nhận thông báo ngắn. Gemini được gọi một lần với timeout
12 giây, khóa nằm trong header, prompt nằm trong `systemInstruction`; câu hỏi,
lịch sử và tài liệu truy xuất được truyền như dữ liệu. Mô hình trong cấu hình
giao diện cũng được áp dụng cho chatbot.

Lỗi chỉ mục không làm mất khả năng hỏi thống kê; lỗi bất ngờ được chặn tại widget,
giữ hội thoại và cho phép hỏi tiếp. Mỗi nguồn dữ liệu thiếu trường để thống kê
không được xem như giá trị 0. Các thử nghiệm lỗi dùng API giả lập; cần khóa thật
để kiểm tra chất lượng sinh câu trả lời và kết nối Gemini trong triển khai.

Chatbot trên cổng báo cáo chỉ tính KPI và truy xuất dẫn chứng trong các tin sạch
của đợt đang chọn ở sidebar. Không truy vấn chỉ mục toàn cục khi đã có phạm vi đợt.
Đổi đợt bắt đầu hội thoại mới. Điều kiện nêu trong câu hỏi hoặc kế thừa từ câu hỏi
tiếp nối tiếp tục thu hẹp dữ liệu trong đợt đó. Mặc định thống kê giá theo phòng;
giá theo người được tách riêng. Mã xử lý chỉ mục toàn cục vẫn phục vụ API cũ khi
không truyền `batch_id`, nhưng không tham gia luồng giao diện chính.

Nếu Gemini không khả dụng, chatbot vẫn trả KPI và các tin liên quan từ chỉ
mục. Khi không có tin sạch thỏa điều kiện thống kê, chatbot nói rõ điều đó và
phân biệt các tin tham khảo với kết quả thỏa điều kiện.

Yêu cầu **Python >= 3.10**.

```bash
# 1. Cài đặt các thư viện phụ thuộc (nếu chưa có)
pip install -r nhom11-65httt/src/frontend/requirements.txt

# 2. Khởi chạy giao diện Streamlit
streamlit run nhom11-65httt/src/frontend/app.py
```
