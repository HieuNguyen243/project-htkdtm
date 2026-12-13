# Đợt dữ liệu thật và đồng bộ cổng báo cáo

Cổng báo cáo dùng `data/batches/catalog.json`. Chỉ đợt `ready`, `data_origin=real`
được chọn. Phiên truy cập mới mặc định đợt có số thứ tự lớn nhất; phiên đang mở
giữ lựa chọn của người dùng. Các tệp mô phỏng không tham gia luồng ứng dụng.

| Đợt | Bản ghi gốc | Tin chuẩn hóa | Phạm vi |
| --- | ---: | ---: | --- |
| 1 · Tháng 11/2026 | 698 | 672 | Bộ dữ liệu cũ thu thập tháng 11, giữ nguyên nguồn |
| 2 · Tháng 12/2026 | 111 | 110 | Ngày đăng 01/12 đến 13/12/2026 lúc 16:18:19, UTC+7 |

Đợt 2 có 17 tin Phongtro123 và 94 tin MuaBan; ETL bỏ một bản trùng xác nhận.
106 tin sạch có giá theo phòng, 4 tin theo người, được phân tích riêng.
Quét trang công khai theo giới hạn phân trang; đây là mẫu thu thập, không phải
toàn bộ tin tháng 12 hoặc phép đo trực tiếp nhu cầu thuê. 56 tin MixStay thiếu
ngày đăng xác thực và 149 tin Phongtro123 ngoài khoảng được giữ trong `incoming/`,
không đưa vào báo cáo. Nhật ký JSONL ghi URL, thời điểm, ngày đăng, hash HTML
và lý do loại; `crawl_report.json` tổng hợp phạm vi và lỗi từng nguồn.

Đợt 1 giữ nguyên byte của bốn tệp nguồn tháng 11. Trong bản chuẩn hóa dành cho
đợt 1, một diện tích không dương được đổi thành giá trị thiếu và gắn `MISSING_AREA`;
manifest lưu mã tin, giá trị gốc và thay đổi. Tệp cũ tại `data/` không bị sửa.

## Một lựa chọn cho toàn bộ giao diện

- Sidebar chọn đợt → `BatchProvider` đọc đúng CSV và xác minh checksum của dữ liệu
  sạch, dữ liệu gốc; không chuyển sang Data Mart toàn cục khi lỗi.
- Tab 2 chỉ đọc `raw/` trong đợt đang chọn, tiếp tục lọc nguồn/khu vực và xuất CSV/JSON.
- Gemini nhận thống kê của đúng đợt, kèm `batch_id`, nhãn, khoảng ngày đăng và
  giới hạn thu thập. Đổi đợt tự tạo nhận định khi có API key; lần mở đầu vẫn có
  thể dùng bộ lọc riêng và nút Tạo nhận định. Cache phân biệt từng đợt/phạm vi/mô hình.
- Chatbot tính KPI và tìm dẫn chứng trong tin chuẩn hóa của đúng đợt. Đổi đợt
  xóa hội thoại cũ để tránh kế thừa số liệu/phạm vi từ đợt trước.
- Superset dùng cùng ba dashboard, các view `analytics.vw_batch_market_price`,
  `vw_batch_affordability`, `vw_batch_listing_quality`. Các view này dựa trên
  `vw_listing_by_batch`, giữ mọi snapshot của batch nhập thành công.
- Guest token có RLS `batch_id = '<đợt được chọn>' AND data_origin = 'real'`,
  áp dụng cả biểu đồ nhật ký batch. Truy vấn cho AI cũng có điều kiện batch và
  dùng chính guest token. Xóa native filter không xóa RLS của đợt.
- Đổi đợt tạo component/guest token mới; token và query cache không dùng chéo đợt.
  Khi người dùng lọc nguồn/khu vực/loại phòng trong Superset, AI tự phân tích
  phạm vi đó. Lỗi truy vấn dừng nhận định tự động và thông báo rõ.

Không hiển thị iframe thông thường khi thiếu kết nối Embedded, vì iframe đó
không bảo đảm đúng đợt. Các view/mart cũ vẫn giữ cách đọc `vw_listing_current`;
luồng batch không làm các mart cũ cộng trùng lịch sử.

## Chuẩn bị và kiểm tra

Từ thư mục `nhom11-65httt`, dùng Python của môi trường dự án:

```powershell
# Các lệnh prepare chạy lại không ghi đè đợt đã đăng ký.
python scripts/prepare_real_batches.py
python scripts/prepare_real_batches.py --include-december
python scripts/import_real_batches.py --validate-only
```

Đợt 2 đã được cào và chuẩn bị. Collector từ chối ghi đè một thư mục đã có
manifest. Khi tạo đợt thu thập mới, chọn thư mục output khác; không thay ngày
đăng bằng ngày thu thập hoặc ngày cập nhật. Việc cào chạy ngay theo lệnh,
chưa tạo lịch thu thập định kỳ.

## Đưa lên PostgreSQL và Superset

Cần máy chủ PostgreSQL đã có schema/migrations của dự án và máy chủ Superset.
Không có tệp chứa thông tin xác thực thật trong môi trường hiện tại. Chưa nhập
hai đợt vào PostgreSQL hoặc kiểm tra Superset/Gemini trực tiếp.

1. Cấu hình `src/backend/bi/.env.cloud` cho role `bi_importer`,
   `.env.cloud.admin` cho role quản trị và `.env.reader` cho role `bi_reader`.
   Theo đúng tên biến trong các tệp `.example`; không commit mật khẩu.
2. Nhập cả hai đợt (xác minh tất cả CSV trước khi kết nối):

```powershell
$env:BI_ENV = 'cloud'
python scripts/import_real_batches.py
```

3. Triển khai view theo thứ tự phụ thuộc; giao dịch cập nhật view là nguyên khối:

```powershell
$env:PYTHONPATH = (Resolve-Path src/backend).Path
$env:BI_ENV = 'cloud_admin'
python -m bi.importer.deploy_cloud_views
```

4. Xây dựng lại ba dashboard hiện có trên các view lịch sử thật, bật Embed:

```powershell
python src/backend/bi/superset/build_dashboards.py --mode cloud --batch-history --bootstrap --url http://localhost:8089 --user admin
python src/backend/bi/superset/configure_embedding.py --url http://localhost:8089 --user admin
```

5. Chạy Superset với `src/backend/bi/superset/superset_config.py`. Cấp cho role
   guest quyền đọc các dataset lịch sử và nhật ký batch. Tài khoản dịch vụ cần
   quyền đọc cấu hình dashboard/dataset và cấp guest token. Trên máy chủ giao diện,
   đặt `SUPERSET_URL`, `SUPERSET_USERNAME`, `SUPERSET_PASSWORD` (hoặc access token),
   `GEMINI_API_KEY`, `GEMINI_MODEL`. Guest token ngắn hạn được gửi xuống SDK;
   thông tin tài khoản dịch vụ ở máy chủ.

```powershell
python -m streamlit run src/frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

Kiểm tra tích hợp trên máy chủ thật: chọn đợt 2 → tổng tin theo phòng 106;
chọn đợt 1 → 650. Lọc khu vực/nguồn, đối chiếu số mẫu AI; xóa bộ lọc vẫn giữ
đợt đang chọn. Tab 2 phải có lần lượt 111 và 698 bản ghi trước khi lọc.
Số tin trên biểu đồ khác số bản ghi gốc do ETL và cơ sở giá của dashboard.
