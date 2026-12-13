# Cổng Báo Cáo Phân Tích Thị Trường Phòng Trọ Sinh Viên (BI & AI) — Phân Hệ Streamlit (TV4)

**Học phần:** Hệ Thống Kinh Doanh Thông Minh (HTKDTM) — Lớp 65HTTT  
**Giảng viên hướng dẫn:** ThS. Đỗ Oanh Cường  
**Thành viên phụ trách:** Trịnh Khắc Hưng (MSV: `2351160526` — TV4: Giao diện Streamlit & Trải nghiệm tích hợp)  
**Nhánh làm việc:** `feature/hungw-frontend-streamlit`  
**Phiên bản:** `3.0.0-market-reports` (100% Read-only, 0 CRUD)

## Giao diện báo cáo hiện tại

- **Tab 1 — Báo cáo & nhận định AI:** nhúng tự động ba dashboard Apache Superset
  (`phongtro-market`, `phongtro-affordability`, `phongtro-quality`), phía dưới là nhận định
  thị trường được tạo qua Gemini API theo bộ lọc riêng hoặc tự động sau khi lọc Superset. Không vẽ biểu đồ thay thế
  bằng Streamlit và không huấn luyện mô hình ML khi mở trang.
- **Tab 2 — Dữ liệu thu thập:** tra cứu bản ghi gốc qua các đợt, lọc kết hợp theo
  đợt thu thập, nguồn và khu vực; tìm kiếm, phân trang, chọn dòng xem toàn bộ trường
  gốc và tải kết quả đã lọc dưới dạng CSV/JSON.
- Chatbot nổi ở góc phải phía dưới tiếp tục sử dụng luồng hỏi đáp hiện có.

Sidebar chọn đợt thật dùng chung cho Superset, AI, chatbot và tab dữ liệu gốc.
Phiên mới mặc định đợt 2 tháng 12; đợt 1 tháng 11 được giữ nguyên để tra cứu.
Chi tiết dữ liệu, kiểm tra và triển khai PostgreSQL/Superset:
[Đợt dữ liệu thật](../../docs/real_collection_batches.md).

Khi mới mở một dashboard, người dùng có thể dùng bộ lọc riêng theo khu vực,
loại phòng, nguồn và cơ sở giá, sau đó nhấn **Tạo nhận định**. Ngay khi người dùng
áp dụng bộ lọc gốc của Superset, giao diện chuyển sang **nhận định tự động theo
Superset**. Chế độ này tiếp tục sau khi xóa bộ lọc: AI phân tích toàn bộ phạm vi
mặc định của dashboard. Chuyển dashboard bắt đầu một phiên bộ lọc mới.

Embedded SDK 0.3.0 lắng nghe `observeDataMask`, đối chiếu thêm `getDataMask` và
gom thay đổi trong 850 ms. Nhãn hiển thị hoặc sự kiện giống nhau không kích hoạt
phân tích lại. Nhận định dùng số liệu được truy vấn từ **chính dataset Superset**,
giữ điều kiện mặc định (`data_origin`, `price_basis`) của biểu đồ tổng số tin,
và áp dụng đồng thời các điều kiện lọc. Truy vấn dùng cùng guest token với iframe
để giữ quyền dữ liệu/RLS. Không dùng CSV thay thế nếu truy vấn Superset thất bại.

Hiện hỗ trợ các native select filter của ba dashboard: khu vực, nguồn, loại phòng,
bao gồm chọn nhiều giá trị, chọn loại trừ và xóa lựa chọn. Các kiểu lọc/phạm vi tùy
chỉnh chưa hỗ trợ sẽ dừng nhận định kèm thông báo. Các biểu đồ nhật ký batch bị
loại khỏi phạm vi native filter vẫn giữ phạm vi riêng, được ghi trong dữ liệu căn cứ.
Truy vấn đạt giới hạn 10.000 tin sẽ yêu cầu thu hẹp phạm vi thay vì phân tích dữ liệu
bị cắt. Chỉ số không có trường dữ liệu để tính được ghi `null`, không thay bằng 0.

Chỉ gửi thống kê tổng hợp đến Gemini, không gửi mô tả tin đăng. Kết quả được lưu
trong phiên theo báo cáo, số liệu, bộ lọc và mô hình; thay đổi phạm vi sẽ không hiện
nhận định cũ. Cùng phạm vi được dùng lại kết quả đã lưu. Lỗi Gemini không tự lặp
lượt gọi khi giao diện render lại; người dùng có thể nhấn nút để thử lại.
Có thể tạo lại hoặc tải nhận định và số liệu dưới dạng Markdown.
Lỗi kết nối, hết hạn mức, thiếu khóa hoặc phản hồi không đầy đủ được thông báo riêng;
không hiển thị nhận định giả thay cho kết quả Gemini.

Thiết lập biến môi trường `SUPERSET_URL`, `GEMINI_API_KEY`, `GEMINI_MODEL` hoặc nhập
trong **Cấu hình dịch vụ** ở thanh bên. Không lưu khóa vào mã nguồn. Mô hình mặc định
là `gemini-2.5-flash`; có thể đổi theo mô hình tài khoản đang được cấp quyền.

Khởi chạy từ thư mục nhóm để áp dụng giao diện sáng trong `.streamlit/config.toml`:

```powershell
cd nhom11-65httt
..\.venv\Scripts\python.exe -m streamlit run src/frontend/app.py
```

Superset cần chạy riêng và cho phép nhúng từ origin của giao diện. Với cấu hình
hiện tại, origin được phép là `http://localhost:8501` và `http://127.0.0.1:8501`.
Khi chưa cấu hình Embedded SDK, cổng báo cáo thông báo thiếu kết nối; không nhúng
iframe không được giới hạn đúng đợt đang chọn ở sidebar.
Kiểm tra `/health` chỉ xác nhận máy chủ phản hồi, không xác nhận quyền xem dashboard.

### Bật đồng bộ bộ lọc Superset → Gemini

1. Triển khai lại cấu hình `src/backend/bi/superset/superset_config.py` vào Superset
   6.1.0 và khởi động lại dịch vụ. Cấu hình bật `EMBEDDED_SUPERSET`, guest role
   `Gamma`, guest JWT secret riêng suy ra từ deployment secret và TTL 300 giây.
   Có thể cung cấp `GUEST_TOKEN_JWT_SECRET` riêng ở môi trường triển khai.
2. Trong môi trường máy chủ Streamlit, thiết lập `SUPERSET_USERNAME` và
   `SUPERSET_PASSWORD` cho tài khoản dịch vụ có quyền đọc ba dashboard/dataset,
   đọc CSRF token và `can_grant_guest_token`. Có thể dùng `SUPERSET_ACCESS_TOKEN`
   thay thế; token này phải còn hiệu lực. Mật khẩu/access token không được gửi
   xuống trình duyệt. Chỉ guest token ngắn hạn, giới hạn dashboard được truyền
   cho Embedded SDK và được làm mới khi hết hạn.
3. Bật chế độ Embed một lần cho ba dashboard bằng tài khoản có quyền cấu hình:

   ```powershell
   .\.venv\Scripts\python.exe nhom11-65httt/src/backend/bi/superset/configure_embedding.py --url http://localhost:8089 --user admin
   ```

   Script hỏi mật khẩu nếu chưa có `SUPERSET_PASSWORD`; giữ các origin đã cấu
   hình và thêm `localhost:8501`, `127.0.0.1:8501`. Có thể truyền `--origin`
   nhiều lần để chọn origin triển khai. Các origin khác còn phải được cho phép
   trong CSP `frame-ancestors` của Superset.
4. Khởi động lại Streamlit với các biến môi trường trên. Khi lọc dashboard,
   phần nhận định hiển thị trạng thái đồng bộ và tự gọi Gemini khi có API key.

Tệp `src/frontend/.env.example` liệt kê tên biến; ứng dụng không tự đọc tệp này.
SDK được lưu trong `components/superset_bridge/vendor`, không tải từ CDN lúc chạy.

Tham khảo API chính thức dùng trong tích hợp:
[Superset Embedded SDK 6.1.0](https://github.com/apache/superset/blob/6.1.0/superset-embedded-sdk/src/index.ts),
[cơ chế phát DataMask](https://github.com/apache/superset/blob/6.1.0/superset-frontend/src/embedded/index.tsx).

Kiểm thử tab báo cáo, số liệu tổng hợp và các lỗi API (từ thư mục gốc kho mã):

```powershell
.\.venv\Scripts\python.exe -m pytest nhom11-65httt/src/frontend/checks -q
node nhom11-65httt/src/frontend/checks/test_filter_controller.cjs
```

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

Bản sao 4 tệp nguồn hiện có được giữ trong `data/collections/existing_sources_*/raw/`
và có manifest checksum. `archived_at` là thời điểm lưu bản sao, không phải đợt
thu thập mới. Pipeline với `--snapshot` tiếp tục lưu nguyên byte các tệp nguồn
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
