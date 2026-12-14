# Bàn giao giao diện đọc Supabase và khung tích hợp Superset

Xem [cấu trúc mã nguồn hiện hành](../cau_truc_ma_nguon.md) sau đợt thu gọn.
Các số liệu kiểm thử bên dưới ghi nhận những mốc triển khai trước đó.

Ngày kiểm tra: **14/12/2026**. Mặc định portal đọc Supabase PostgreSQL từ `src/.env`
bằng tài khoản admin dùng chung theo lựa chọn của chủ dự án.

## Những luồng đã chuyển sang DB

| Luồng | Nguồn / hành vi hiện tại |
| --- | --- |
| Sidebar | `analytics.vw_available_batches`, sắp `batch_no DESC`; phiên mới chọn đợt mới nhất |
| Tin sạch | `analytics.vw_listing_by_batch`, luôn giới hạn batch đã công bố |
| Tab dữ liệu gốc | `analytics.vw_raw_observation`; nguồn/quận/từ khóa lọc trong SQL |
| Phân trang | ORDER BY observation_id, LIMIT/OFFSET tại PostgreSQL; API cũng hỗ trợ cursor |
| Chi tiết | Kiểm tra cả batch_id và observation_id; không đọc được bản ghi đợt khác/bị loại |
| Xuất CSV/JSON | Nút xuất đọc toàn bộ kết quả đã lọc, không giới hạn ở trang đang xem |
| AI nhận định riêng | Tính KPI từ DB theo bộ lọc riêng, mặc định toàn đợt; bấm Tạo nhận định để gọi Gemini |
| Chatbot | CSV của cả hai đợt, ChromaDB local và cosine top-8; xem [hướng dẫn chatbot](chatbot_csv_chroma.md) |
| D3 nhật ký nhập | `vw_import_batch_quality`, phạm vi toàn batch độc lập bộ lọc tin đăng |

Repository: `src/backend/bi/batch_repository.py`. Các truy vấn dùng tham số, transaction
read-only và kiểm tra đợt đã công bố. Giá trị raw giữ nguyên dạng chuỗi, không mất số 0
ở đầu. Tìm kiếm hỗ trợ không dấu và coi `%`/`_` người dùng nhập là ký tự thường.

Mỗi lần render xác nhận lại đợt ở database. Lỗi DB hiển thị thông báo và nút thử lại;
không trả số 0 thay lỗi, không chuyển sang CSV hay batch khác. Nếu đợt bị thu hồi công
bố, người xem cần chọn đợt mới. Đổi batch hoặc token phiên bản xóa bộ lọc raw, lựa chọn
dòng và trạng thái Superset. Hội thoại chat được giữ trong phiên. Cache nhận định có metadata/hash của batch.

## Cấu hình và chạy

Giữ nhóm `DB_*` đã điền trong `src/.env`. Tùy chọn:

```dotenv
PORTAL_DATA_SOURCE=database
GEMINI_API_KEY=<khoa-cua-ban>
GEMINI_MODEL=gemini-3.5-flash-lite
SUPERSET_URL=http://localhost:8089
SUPERSET_USERNAME=
SUPERSET_PASSWORD=
SUPERSET_ACCESS_TOKEN=
```

Ứng dụng tự đọc các biến dịch vụ từ file này. Khóa Gemini trên máy chủ không được điền
vào giá trị widget hoặc gửi cho component Superset. Ô khóa tùy chọn trong sidebar chỉ
dành cho giá trị người dùng nhập trong phiên đó. Thông tin DB và token dịch vụ Superset
không được gửi xuống component nhúng; component chỉ nhận guest token giới hạn dashboard.

Chạy từ thư mục `nhom11-65httt`:

```powershell
..\.venv\Scripts\python.exe -m streamlit run src/frontend/app.py
```

Chế độ CSV chỉ dùng khi chọn rõ `PORTAL_DATA_SOURCE=csv`. Đây là chế độ phát triển
riêng; lỗi kết nối ở chế độ database không bật chế độ này. Catalog tham chiếu được tích
hợp sẵn để portal DB không cần đọc thư mục dữ liệu cục bộ.

## Việc bàn giao cho thành viên Superset

Thực hiện theo [hướng dẫn bàn giao Superset đầy đủ](ban_giao_superset.md) để kết nối
Supabase, dựng 30 chart theo đợt và nhúng vào website.

Người dùng xác nhận hiện chưa có máy chủ Superset, nên nghiệm thu ở mức code/API giả lập.
Thành viên BI cần triển khai dịch vụ thật rồi điền URL và tài khoản dịch vụ trong `.env`.

1. Kết nối database bằng cấu hình admin hiện có, đăng ký bốn dataset P/A/Q/B trong
   [bàn giao view](superset_views_handover.md).
2. Xây dashboard từ các định nghĩa sẵn có, từ thư mục nhóm:

   ```powershell
   python src/backend/bi/superset/build_dashboards.py --mode cloud --batch-history --bootstrap --url <superset-url> --user <superset-admin>
   python src/backend/bi/superset/configure_embedding.py --url <superset-url> --user <superset-admin> --origin <portal-origin>
   ```

3. Dùng một dashboard `phongtro-market` với ba tab Giá thuê, Khả năng chi trả, Chất lượng dữ liệu.
   Ba anchor D1.01/D2.01/D3.01 trên P/A/Q giữ Big Number và `COUNT(DISTINCT listing_id)` dạng SQL.
   ID dashboard/dataset/chart/UUID được đọc qua API; không nhập cứng ID giữa môi trường.
4. Native filters `district`, `source_name`, `room_type` áp dụng P/A/Q; chart B excluded.
   Giữ SIMPLE/WHERE `data_origin=real`, D1/D2 thêm `price_basis=room`.
5. Bật Embedded và cấp quyền đọc metadata/CSRF/cấp guest token cho tài khoản dịch vụ.
   Kiểm tra allowed origins và CSP theo địa chỉ portal triển khai.
6. Giao diện đã gửi batch sidebar cho `SupersetSyncClient.prepare`. Guest RLS khóa
   `batch_id = '<batch đã xác nhận>' AND data_origin = 'real'` cho toàn dashboard.
   Bộ lọc Superset cập nhật biểu đồ trong đợt này.
7. Bridge xử lý nhúng dashboard, làm mới token và thông báo lỗi. Phần nhận định đọc
   Supabase và dùng bộ lọc riêng. Người dùng bấm **Tạo nhận định** để gửi KPI sang Gemini.
8. Nhận định AI tổng hợp cả đợt theo bộ lọc riêng; nhật ký nhập lấy từ repository cho toàn đợt.
   Cờ nghi trùng là `quality.suspected_duplicate_count` theo duplicate_status.

Kiểm tra lại dashboard thật, iframe, native filters, token hết hạn, origin và đối soát
biểu đồ–JSON sau khi dịch vụ được triển khai. Bộ kiểm thử giả lập không thay thế nghiệm
thu quyền guest/RLS trên cấu hình Superset thật của nhóm.

## Bằng chứng kiểm thử

- Bộ kiểm thử thường: **118 passed, 5 skipped** (5 ca live được chạy riêng).
- Supabase thật: **5 passed**, truy vấn chỉ đọc; số lượng clean/raw là 110/111 và 672/698.
- UI chạy thành công khi chặn toàn bộ file trong `data/`; đổi đợt 2 → 1, số raw 111 → 698.
- Unit/UI kiểm tra mất kết nối trước và sau khi tải, nút thử lại, không hiển thị số 0 giả,
  không fallback CSV, không tự chuyển batch khi batch bị thu hồi công bố.
- Phân trang không trùng trang, chi tiết không vượt batch, xuất toàn bộ kết quả đã lọc,
  raw filter không trở thành filter chatbot/nhận định mặc định.
- Superset giả lập qua HTTP thật trên localhost: đăng nhập, CSRF, metadata, guest RLS,
  lọc/xóa lọc, token hết hạn, tấn công đổi batch, lỗi query và audit toàn đợt.
Chạy lại từ thư mục nhóm bằng các lệnh sau.

```powershell
python -m pytest src/frontend/checks src/backend/bi/checks -q
$env:RUN_SUPABASE_INTEGRATION='1'
python -m pytest src/frontend/checks/test_database_portal_live.py -q
python scripts/check_portal_database.py
```

Lệnh cuối chỉ đọc DB và ghi bản xem trước cùng báo cáo vào `.runtime/reports/`.
Có thể chọn thư mục bằng `--output-dir`. Thêm `--gemini` sẽ gửi một yêu cầu
nhận định đến Google Gemini bằng cấu hình trong `src/.env`.

Hai lần kiểm tra Gemini trước đây lần lượt gặp HTTP 404 và lỗi kết nối/quá thời gian
chờ. Ngày 14/12/2026 đã chọn `gemini-3.5-flash-lite`, gọi thành công qua cả chatbot
và nhận định bằng dữ liệu kiểm thử tự tạo. Chatbot trả lời trong khoảng 0,9 giây,
nhận định trả đủ cấu trúc JSON trong khoảng 2,1 giây ở lần kiểm tra này.
Superset thật cần được kiểm tra sau khi
nhóm triển khai máy chủ. Chatbot đã chuyển sang CSV và ChromaDB local theo [thiết kế hỏi đáp](chatbot_csv_chroma.md).
