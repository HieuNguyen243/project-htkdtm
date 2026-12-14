# Thiết kế cơ sở dữ liệu Supabase và chuyển hệ thống từ CSV sang PostgreSQL

Ngày lập: **13/12/2026** · Dự án: **Observatory – Phân tích thị trường phòng trọ Hà Nội**.

Tài liệu này mô tả kiến trúc cần triển khai, nguồn dữ liệu và cách thay nguồn đọc
của ứng dụng hiện tại. Các mục ghi **cần bổ sung** là thiết kế đề xuất, chưa phải
chức năng đã được lập trình hoặc đối tượng đã tạo trên Supabase. Việc tạo tài liệu
không thực hiện migration hay thay đổi cấu hình đang chạy.

## 1. Mục tiêu và nguyên tắc

Supabase PostgreSQL sẽ là cơ sở dữ liệu chính cho dữ liệu tin đăng, lịch sử các đợt
thu thập và dữ liệu phân tích. Apache Superset kết nối PostgreSQL để tạo biểu đồ;
giao diện nhúng các dashboard và dùng Gemini để diễn giải số liệu.

Hệ thống phục vụ **thu thập, báo cáo và phân tích thị trường**, không phải website
tìm phòng hoặc xác nhận còn phòng. Số tin đăng phản ánh mẫu nguồn cung chào thuê,
không trực tiếp đo nhu cầu thuê hay giao dịch thực tế.

Các nguyên tắc:

- Một đợt có một `batch_id` thống nhất trong database, Superset, AI, chatbot và giao diện.
- Giữ nguyên dữ liệu gốc; lưu kết quả chuẩn hóa riêng và bảo toàn lịch sử.
- Chỉ công bố đợt sau khi cả dữ liệu gốc và dữ liệu sạch được kiểm tra thành công.
- Phiên truy cập mới mặc định dùng đợt công bố mới nhất. Sidebar cho phép chọn đợt cũ.
- Lỗi database phải được thông báo; không tự chuyển sang CSV hoặc đợt khác.
- CSV tiếp tục phục vụ nhập dữ liệu ban đầu, lưu trữ và xuất báo cáo; ứng dụng sau
  chuyển đổi không phụ thuộc CSV trong các luồng đọc thông thường.

## 2. Dữ liệu lấy từ đâu?

### 2.1. Nguồn thu thập

Phạm vi hiện tại: **Thanh Xuân, Đống Đa, Cầu Giấy – Hà Nội**.

| Nguồn | Địa chỉ | Vai trò |
| --- | --- | --- |
| Phongtro123 | https://phongtro123.com | Thu thập nội dung, giá, diện tích, khu vực, ngày đăng và liên kết tin |
| MuaBan | https://muaban.net | Thu thập tin cho thuê phòng thuộc phạm vi đã chọn |
| MixStay | https://mixstay.vn | Thu thập tin phòng; chỉ xếp vào kỳ theo ngày đăng khi có bằng chứng ngày đăng |
| Kho cũ của dự án | Các CSV tháng 11 và tệp lịch sử đã lưu | Nhập một lần để giữ lịch sử; không coi là lần cào mới |

Crawler sử dụng trang công khai, tuân thủ robots và giới hạn tần suất của bộ thu
thập hiện có; ghi lại URL, thời điểm thu thập, bằng chứng ngày đăng và kết quả xử lý.
Tin không thuộc phạm vi hoặc thiếu ngày đăng cần được phân loại rõ.

### 2.2. Hai đợt hiện có để chuyển vào database

| Đợt | Batch ID | Thư mục nguồn | Bản ghi gốc trong phạm vi | Tin sạch |
| --- | --- | --- | ---: | ---: |
| Đợt 1 · Tháng 11/2026 | `batch_202611_01_real` | `data/batches/november_2026_01/` | 698 | 672 |
| Đợt 2 · Tháng 12/2026 | `batch_202612_02_real` | `data/batches/december_2026_02/` | 111 | 110 |

Đợt 1 là bộ dữ liệu **thu thập tháng 11**; không khẳng định mọi tin đều có ngày đăng
trong tháng 11. Đợt 2 yêu cầu ngày đăng từ **01/12/2026 đến 13/12/2026 lúc
16:18:19, UTC+7**, là mốc chốt khi bắt đầu lần cào đó.

Đợt 2 gồm 17 bản ghi Phongtro123 và 94 bản ghi MuaBan. ETL loại một bản phụ trùng,
còn 110 tin sạch: **106 tin giá theo phòng, 4 tin giá theo người**. Giá của hai nhóm
phải được thống kê riêng.

56 tin MixStay thiếu ngày đăng xác thực và 149 tin Phongtro123 ngoài khoảng thời
gian được lưu ở `incoming/`; không thuộc 111 bản ghi dùng làm dữ liệu gốc chính
thức của đợt 2. Các trường hợp không phân tích được có nhật ký riêng. Dữ liệu thu
thập có giới hạn phân trang, không đại diện toàn bộ thị trường tháng 12.

### 2.3. Ý nghĩa các tệp khi nhập ban đầu

| Tệp | Đích đến trong database |
| --- | --- |
| `raw/*_rooms.csv`, tệp lịch sử trong `raw/` | Bảng quan sát gốc mới `raw.source_observation` |
| `incoming/*_excluded.csv` | Cùng bảng quan sát gốc nhưng mang trạng thái loại, hoặc kho kiểm tra riêng |
| `incoming/*_events.jsonl`, báo cáo từng nguồn | Bảng nhật ký nguồn đề xuất `audit.crawl_source_run` và kho bằng chứng |
| `listings.csv` | Nhập qua staging, sau đó `core.listing` và `core.listing_snapshot` |
| `listings_all.csv`, `records_to_review.csv` | Lưu để đối chiếu toàn bộ kết quả ETL; mở rộng importer nếu cần nhập cả tin bị loại/chờ kiểm tra |
| `manifest.json`, `catalog.json` | Metadata, checksum, thứ tự và nhãn đợt trong `audit.ingest_batch` |

Không tạo thêm tin bằng cách sửa ngày đăng, sao chép tin cũ sang kỳ mới hoặc lấy
thời gian thu thập thay ngày đăng. `posted_at`, `collected_at` và `imported_at`
là ba thời điểm khác nhau.

## 3. Kiến trúc tổng thể

```mermaid
flowchart TD
    SOURCES["Phongtro123 · MuaBan · MixStay"] --> CRAWLER["Crawler + kiểm tra phạm vi"]
    CRAWLER --> RAW["Supabase: raw.source_observation"]
    RAW --> ETL["Chuẩn hóa · kiểm tra · phát hiện trùng"]
    ETL --> CORE["Supabase: core.listing + core.listing_snapshot"]
    CRAWLER --> AUDIT["Supabase: audit – đợt và nhật ký"]
    ETL --> AUDIT
    CORE --> VIEWS["Supabase: analytics – view theo batch_id"]
    AUDIT --> VIEWS
    VIEWS --> SUPERSET["Apache Superset"]
    SUPERSET --> EMBED["Tab 1: dashboard nhúng"]
    SUPERSET --> MATCHED["Truy vấn cùng guest token và bộ lọc"]
    MATCHED --> CONTEXT["AnalysisContext: đợt, bộ lọc và thống kê"]
    CONTEXT --> GEMINI["Gemini: phân tích thống kê tổng hợp"]
    GEMINI --> INSIGHT["Nhận định dưới dashboard"]
    RAW --> BACKEND["Backend giao diện: truy vấn có batch_id"]
    VIEWS --> BACKEND
    BACKEND --> TAB2["Tab 2: dữ liệu gốc"]
    BACKEND --> CHAT["Chatbot theo đợt và điều kiện trong câu hỏi"]
    VIEWS --> DEFAULT["Thống kê mặc định hoặc bộ lọc riêng trong đợt"]
    DEFAULT --> CONTEXT
    AUDIT --> SIDEBAR["Sidebar: danh sách đợt đã công bố"]
    SIDEBAR -. "Phạm vi dùng chung" .-> BACKEND
    SIDEBAR -. "Guest token RLS theo đợt" .-> SUPERSET
```

Trên ứng dụng Streamlit hiện tại, lớp Python chạy phía máy chủ chính là backend
giao diện; chưa cần thêm một dịch vụ API riêng chỉ để thực hiện chuyển đổi này.

Superset có **database metadata riêng** để lưu cấu hình dashboard, chart, tài khoản
và kết nối. Database metadata đó khác với database nghiệp vụ phòng trọ trên
Supabase. Cấu hình hiện có dùng PostgreSQL `superset_meta` cho metadata; kết nối
đọc Supabase được thêm trong mục Databases của Superset.

## 4. Kiến trúc database

### 4.1. Bốn schema nghiệp vụ

| Schema | Mục đích | Đối tượng |
| --- | --- | --- |
| `raw` | Giữ dữ liệu đầu vào và nguồn gốc | Có `staging_listing`; cần thêm `source_observation` |
| `core` | Dữ liệu chuẩn hóa và lịch sử | Có `listing`, `listing_snapshot` |
| `audit` | Quản lý đợt, trạng thái, lỗi, độ phủ nguồn | Có `ingest_batch`, `import_issue`; cần bổ sung metadata và nhật ký crawler |
| `analytics` | View phục vụ báo cáo và đọc dữ liệu | Có các view theo batch; cần thêm view danh sách đợt và dữ liệu gốc |

### 4.2. Quan hệ chính

```mermaid
erDiagram
    INGEST_BATCH ||--o{ SOURCE_OBSERVATION : contains
    INGEST_BATCH ||--o{ STAGING_LISTING : validates
    INGEST_BATCH ||--o{ LISTING_SNAPSHOT : contains
    INGEST_BATCH ||--o{ IMPORT_ISSUE : records
    INGEST_BATCH ||--o{ CRAWL_SOURCE_RUN : tracks
    LISTING ||--o{ LISTING_SNAPSHOT : has
```

`SOURCE_OBSERVATION` và `CRAWL_SOURCE_RUN` là hai bảng cần bổ sung. Một tin có thể
xuất hiện ở nhiều đợt nhưng chỉ có một định danh trong `core.listing`. Bảng snapshot
giữ trạng thái của tin ở từng đợt. Bản ghi gốc bị loại vẫn có thể tồn tại mà không
có tin tương ứng trong bảng core.

### 4.3. Các bảng đã có trong mã nguồn

**`audit.ingest_batch` – quản lý đợt nhập**

Khóa chính: `batch_id`. Các trường đã có: `schema_version`, `dataset_version`,
`export_mode`, `data_origin`, `checksum`, `import_status`, `imported_at`,
`total_rows`, `accepted_rows`, `rejected_rows`.

Trạng thái hiện hỗ trợ: `pending`, `processing`, `succeeded`, `failed`.
`total_rows` của importer hiện là số dòng CSV chuẩn hóa đưa vào nhập, không phải
tổng số bản ghi crawler đã gặp.

**`raw.staging_listing` – staging của bộ nhập**

Khóa chính: `staging_id`; khóa ngoại: `batch_id`; duy nhất `(batch_id, row_number)`.
`raw_data JSONB` giữ dòng đầu vào của importer, kèm `validation_status` và
`created_at`.

**Điểm cần phân biệt:** importer hiện đọc `listings.csv`, nên staging đang lưu
dòng của CSV đã chuẩn hóa. Chỉ nhập bảng này chưa đủ để thay tab dữ liệu gốc,
vốn đang đọc các tệp crawler nguyên bản có cả tin trùng và nội dung tại nguồn.

**`core.listing` – định danh tin đăng**

Khóa chính: `listing_id`, theo quy tắc `source_name:source_record_key`.
Duy nhất `(source_name, source_record_key)`. Có `first_seen_at` và `created_at`.

**`core.listing_snapshot` – trạng thái tin theo từng đợt**

Khóa chính: `snapshot_id`; khóa ngoại: `listing_id`, `batch_id`;
duy nhất `(listing_id, batch_id)`. Các nhóm trường:

| Nhóm | Trường tiêu biểu |
| --- | --- |
| Truy vết | `source_url`, `raw_ref`, `run_id`, `content_hash`, `public_code` |
| Thời gian | `collected_at`, `posted_at`, `posted_date`, `expires_on` |
| Nội dung | `title`, `description_clean`, `room_type` |
| Giá và diện tích | `rent_vnd_month`, `area_m2`, `price_basis`, `deposit_vnd`, `deposit_months` |
| Phí và tiện ích | `fees_json`, `amenities_json` |
| Địa điểm | `district`, `ward`, `address_clean`, `latitude`, `longitude`, `geo_confidence` |
| Số lượng tại nguồn | `max_occupants`, `available_rooms` |
| Chất lượng | `record_status`, `listing_status`, `duplicate_status`, `duplicate_group_id`, `is_representative`, `quality_flags_json` |

`available_rooms` chỉ là thông tin do nguồn đăng, không phải xác minh của hệ thống.
Nếu cần lưu nhiều quan sát trong cùng đợt, giữ chúng ở bảng raw; snapshot là kết
quả đã chọn sau ETL theo khóa duy nhất hiện tại.

**`audit.import_issue` – lỗi và cảnh báo**

Có `issue_id`, `batch_id`, `row_number`, `listing_id`, `field_name`, `error_code`,
`error_message`, `severity`, `created_at`. Dùng để truy vết lỗi nhập và kiểm tra
chất lượng, thay vì bỏ dòng lỗi mà không ghi nhận.

### 4.4. Metadata cần bổ sung cho đợt

Mở rộng `audit.ingest_batch` bằng migration mới; không sửa lịch sử migration đã
áp dụng trên database đang chạy.

| Trường đề xuất | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `batch_no` | INTEGER, duy nhất | Thứ tự đợt dùng để xác định đợt mới nhất |
| `label` | TEXT | Nhãn sidebar, ví dụ Đợt 2 · Tháng 12/2026 |
| `publication_from`, `publication_through` | TIMESTAMPTZ, cho phép NULL | Khoảng ngày đăng của tập dữ liệu; đợt 1 không áp đặt khoảng chưa được xác minh |
| `collection_started_at`, `collection_finished_at` | TIMESTAMPTZ | Thời gian thực hiện thu thập |
| `raw_in_scope_count`, `raw_excluded_count` | INTEGER | Số quan sát gốc trong phạm vi và bị loại |
| `coverage_note` | TEXT | Giới hạn phân trang, nguồn không lấy được, kỳ chưa đầy đủ |
| `published_at` | TIMESTAMPTZ, mặc định NULL | Mốc công bố khi cả raw và core đã sẵn sàng |
| `raw_checksum` | TEXT | Checksum gói dữ liệu gốc để phát hiện nhập nhầm/ghi đè |

Điều kiện một đợt xuất hiện trên sidebar: `data_origin='real'`,
`import_status='succeeded'`, `published_at IS NOT NULL` và có dữ liệu sạch.
Sắp xếp theo `batch_no DESC`; không chọn theo `MAX(batch_id)` dạng chuỗi hoặc
theo thời điểm import lại một đợt cũ.

### 4.5. Bảng cần thêm: `raw.source_observation`

Mỗi dòng là một quan sát nguyên bản từ crawler hoặc từ kho raw cũ.

| Trường đề xuất | Ý nghĩa |
| --- | --- |
| `observation_id BIGINT` | Khóa chính tăng tự động, phục vụ phân trang ổn định |
| `batch_id TEXT` | Khóa ngoại tới `audit.ingest_batch` |
| `observation_key TEXT` | Khóa nhập chống lặp, duy nhất trong mỗi đợt |
| `listing_id TEXT NULL` | Mã tin nếu phân tích được; không bắt buộc tham chiếu core |
| `source_name`, `source_url`, `district` | Cột phục vụ lọc và truy vết |
| `collected_at`, `posted_at` | Thời điểm thực; cho phép NULL nếu dữ liệu cũ không xác định được |
| `raw_data JSONB NOT NULL` | Toàn bộ trường gốc; giữ chuỗi, số 0 ở đầu và văn bản giá |
| `eligibility_status TEXT` | Ví dụ `eligible`, `outside_publication_window`, `unknown_publication_date`, `parse_rejected` |
| `eligibility_basis TEXT` | Căn cứ xếp đợt: `verified_publication` hoặc `legacy_collection` |
| `exclusion_reason TEXT` | Lý do loại nếu có |
| `publication_evidence`, `source_html_sha256` | Bằng chứng ngày đăng và hash HTML nếu có |
| `source_artifact`, `source_row_number` | Tệp/hàng nguồn khi di chuyển dữ liệu cũ |
| `payload_hash`, `created_at` | Kiểm tra đầu vào và thời điểm lưu database |

Tạo khóa chống lặp từ định danh quan sát ổn định. Với CSV cũ có thể dùng hash của
`batch_id + tên tệp logic + số hàng gốc`, kiểm tra thêm `payload_hash` để phát hiện
nội dung thay đổi. Không đặt UNIQUE theo `listing_id` hoặc hash nội dung đơn thuần:
như vậy sẽ làm mất các lần quan sát khác nhau hoặc các dòng trùng vốn có.

Đợt 1 nhập 698 dòng gốc vào nhóm trong phạm vi với căn cứ `legacy_collection`.
Đợt 2 nhập 111 dòng đủ điều kiện ngày đăng vào nhóm `eligible`; các bản ghi loại
có trạng thái riêng và không góp vào số liệu báo cáo. Tab 2 mặc định chỉ hiển thị
nhóm trong phạm vi; nếu thêm chế độ kiểm tra tin bị loại phải ghi nhãn rõ.

### 4.6. Nhật ký nguồn và lưu nhận định

**Cần bổ sung `audit.crawl_source_run`** nếu muốn lưu báo cáo crawler hoàn toàn
trong database: `batch_id`, nguồn, thời điểm bắt đầu/kết thúc, trạng thái, số trang,
số URL chi tiết, số tin đủ điều kiện, số bị loại và thông tin lỗi. Bằng chứng HTML
lớn có thể lưu ở kho lưu trữ riêng, database giữ khóa truy cập và checksum.

**Tùy chọn sau:** bảng lưu nhận định AI với `batch_id`, dashboard, bộ lọc chuẩn hóa,
hash dữ liệu, model, phiên bản prompt, kết quả và thời điểm tạo. Không bắt buộc có
bảng này để chuyển khỏi CSV; cache trong phiên hiện tại vẫn có thể tiếp tục dùng.

### 4.7. View, ràng buộc và index

Các view theo đợt đã có tệp SQL trong `src/database/views/`:

| View | Công dụng |
| --- | --- |
| `analytics.vw_listing_by_batch` | Tin accepted, đại diện, thuộc đợt import thành công |
| `analytics.vw_batch_market_price` | Phân tích giá theo từng đợt |
| `analytics.vw_batch_affordability` | Khả năng đáp ứng ngân sách theo từng đợt |
| `analytics.vw_batch_listing_quality` | Chất lượng dữ liệu theo từng đợt |
| `analytics.vw_import_batch_quality` | Chất lượng nhập batch |

**Cần thêm** `analytics.vw_available_batches` để cấp danh sách đợt đã công bố,
và `analytics.vw_raw_observation` để backend đọc dữ liệu gốc qua role chỉ đọc.
Các view cho ứng dụng phải loại đợt chưa công bố. View theo batch hiện mới kiểm
tra import thành công; cần bổ sung điều kiện công bố trước khi chuyển nguồn.

Không dùng `vw_listing_current` để lấy đợt 1: view đó chọn snapshot mới nhất
của từng tin trên nhiều batch. Các mart cũ dựa trên view này không thay thế cho
truy vấn lịch sử có điều kiện `batch_id`.

Ràng buộc hiện có cần giữ: định danh nguồn duy nhất; snapshot duy nhất theo đợt;
giá/diện tích dương nếu có; cọc không âm; JSON đúng kiểu; tọa độ hợp lệ; cơ sở giá
`room/person/unknown`; giá trị thiếu là NULL. Chuẩn hóa thời gian có múi giờ và
hiển thị theo UTC+7.

Index bổ sung nên bám truy vấn thực tế:

- Batch đã công bố theo `batch_no`.
- Snapshot theo `(batch_id, record_status, is_representative)` và `(batch_id, district, source_name)`.
- Quan sát gốc theo `(batch_id, eligibility_status, observation_id)`; bổ sung nguồn/khu vực khi đo thấy cần.
- Nhật ký theo `(batch_id, source_name)`.

## 5. Cách xây dựng trên Supabase

### 5.1. Khởi tạo và chọn kết nối

Tạo/chọn project Supabase; lấy thông tin kết nối trong mục **Connect** của project.
Database nghiệp vụ cloud trong cấu hình dự án là `postgres`. Dùng SSL.
Với backend chạy lâu dài, chọn direct connection nếu mạng hỗ trợ; dùng session
pooler khi cần tương thích mạng IPv4. Không tự thay host/username giữa các chế
độ. [Tài liệu kết nối Supabase](https://supabase.com/docs/guides/database/connecting-to-postgres).

### 5.2. Tạo schema và phân quyền đúng môi trường cloud

Thực hiện bằng tài khoản quản trị, trong SQL Editor hoặc công cụ migration:

1. Chuẩn bị owner/role phù hợp. `migrations/001_create_schema.sql` hiện có
   `AUTHORIZATION bi_admin`; phải tạo role và cấp quyền phù hợp trước, hoặc
   xây migration cloud dùng owner quản trị hiện có. Không chạy nguyên tệp khi
   chưa xử lý phụ thuộc này.
2. Tạo bốn schema, bảng theo `002_create_tables.sql`, ràng buộc/index theo
   `003_constraints_indexes.sql`, các cột mở rộng theo `005_extend_tv1_schema.sql`.
3. Dùng bản quyền cloud `src/database/supabase/004_create_roles.sql`; không dùng
   nguyên bản local `migrations/004_create_roles.sql` vì bản local ghi cố định
   database `phongtro_bi_demo`.
4. Viết migration mới cho metadata batch, `raw.source_observation`, nhật ký và
   các view đọc mới. Cấp lại quyền hiện có/default privileges cho đúng owner tạo
   đối tượng; importer cần quyền đọc/ghi bảng mới, reader chỉ đọc view cần thiết.
5. Triển khai view theo thứ tự phụ thuộc: `vw_listing_by_batch` trước các view
   `vw_batch_*`. Bổ sung điều kiện chỉ đọc đợt đã công bố.

Không cần mở các bảng raw/core ra Supabase Data API để dùng Superset. Superset
và backend có thể kết nối PostgreSQL trực tiếp bằng tài khoản giới hạn quyền.

### 5.3. Các kết nối và quyền

| Thành phần | Tài khoản | Quyền |
| --- | --- | --- |
| Migration/quản trị | Role quản trị của project | Tạo schema, bảng, view, phân quyền |
| Crawler/ETL/importer | `bi_importer` | Đọc/ghi raw, core, audit cần thiết; không dùng để phục vụ trình duyệt |
| Superset | `bi_reader` | SELECT các view phân tích |
| Backend giao diện | Role đọc riêng hoặc `bi_reader` đã cấp các view cần thiết | SELECT danh sách đợt, dữ liệu sạch, dữ liệu gốc |
| Trình duyệt | Không có mật khẩu PostgreSQL | Nhận kết quả từ backend và guest token Superset giới hạn phạm vi |

Gemini API key và thông tin tài khoản dịch vụ Superset giữ ở máy chủ. Guest RLS
của Superset giới hạn dữ liệu dashboard; nó không tự giới hạn các truy vấn
PostgreSQL khác của backend. Backend vẫn phải kiểm tra đợt được phép và truyền
`batch_id` trong mọi truy vấn.

Nếu chọn REST thay cho PostgreSQL trực tiếp, phải thiết kế exposed schema,
GRANT và policy/RLS rõ ràng. Các API view cũ đang thu hồi quyền `anon` và
`authenticated`, nên có anon key không đồng nghĩa đọc được dữ liệu. View cũng
cần được xét quyền riêng; không mặc định cho rằng RLS bảng nền bảo vệ mọi view.
[Tài liệu RLS và view của Supabase](https://supabase.com/docs/guides/database/postgres/row-level-security).

### 5.4. Các tệp cấu hình hiện có

| Vị trí | Cấu hình |
| --- | --- |
| `src/backend/bi/.env.cloud.admin` | `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` cho quản trị |
| `src/backend/bi/.env.cloud` | Cùng nhóm `DB_*`, dùng role importer |
| `src/backend/bi/.env.reader` | `BI_DB_HOST`, `BI_DB_PORT`, `BI_DB_NAME`, `BI_DB_USER`, `BI_DB_PASSWORD`, `BI_DB_SSLMODE` |
| Môi trường máy chủ giao diện | `SUPERSET_URL`, tài khoản/token Superset, `GEMINI_API_KEY`, `GEMINI_MODEL` |

Giá trị thật lấy từ project đã chọn, không lấy project ref trong tệp example làm
mặc định. Bộ importer hiện đọc tệp `.env` theo `BI_ENV`; backend mới cần đọc
nhóm cấu hình reader rõ ràng. Không chỉ thêm biến vào `.env.example` rồi coi là
ứng dụng đã tự đọc được.

## 6. Nhập dữ liệu ban đầu và công bố đợt

Thứ tự thực hiện cho mỗi đợt:

1. Kiểm tra manifest, schema, checksum và mã đợt của toàn bộ gói nguồn.
2. Tạo metadata batch với `published_at=NULL`; lưu thông tin phạm vi và thứ tự.
3. Nhập quan sát gốc và bản ghi loại vào bảng raw mới; giữ nguyên trường dữ liệu.
4. Nhập dữ liệu sạch qua validator, staging và core. Lưu lỗi vào audit.
5. Đối chiếu số lượng, trùng lặp, ngày đăng, cơ sở giá và phạm vi nguồn/khu vực.
6. Chỉ khi tất cả đạt yêu cầu, hoàn tất công bố bằng cập nhật `published_at` trong
   giao dịch. Đợt mới được phép xuất hiện trên sidebar từ thời điểm này.

Giai đoạn di chuyển được phép dùng CSV làm đầu vào. Script hiện có
`scripts/import_real_batches.py` chỉ nhập CSV sạch qua importer; **cần mở rộng
để nhập raw, metadata và công bố đợt**. Nó chưa thay thế toàn bộ quy trình trên.
Importer hiện cũng từ chối batch đã tồn tại nhưng chưa `succeeded`; vì vậy cần
sửa phần điều phối để phối hợp với dòng metadata tạo sẵn, thay vì tạo một batch
`pending` thủ công rồi gọi nguyên importer cũ và kỳ vọng nó tiếp tục được.
Importer hiện không tự retry một batch failed; cần quy trình sửa lỗi/retry được
thiết kế rõ, tránh xóa lịch sử hoặc chạy nhập lại tùy tiện.

Chạy lại cùng dữ liệu phải không nhân bản. Cùng mã đợt nhưng khác checksum cần
báo xung đột. Hai đợt khác nhau có thể cùng chứa một listing_id; đó là lịch sử
quan sát hợp lệ.

Đối soát sau nhập:

| Chỉ số | Đợt 1 | Đợt 2 |
| --- | ---: | ---: |
| Quan sát gốc trong phạm vi | 698 | 111 |
| Snapshot sạch accepted, đại diện | 672 | 110 |
| Tin sạch giá theo phòng | 650 | 106 |
| Tin sạch giá theo người | 22 | 4 |

Tổng snapshot sạch của hai đợt là 782; số định danh trong `core.listing` có thể
thấp hơn vì một tin có thể xuất hiện ở cả hai đợt. Không đối chiếu 782 với số
listing duy nhất và coi phần chênh là mất dữ liệu.

## 7. Kết nối Superset với Supabase

DB/ETL cung cấp view đã công bố và quyền đọc. **Một người phụ trách Superset** thực hiện toàn bộ các bước kết nối, cấu hình, nhúng, cấp token, đồng bộ bộ lọc và xác nhận trên dashboard thật. Sản phẩm bàn giao và ca nghiệm thu nằm trong [tài liệu giao việc Superset](giao_viec_superset_chi_so_bieu_do_va_tich_hop.md).

1. Khởi chạy Superset và database metadata của nó bằng cấu hình triển khai.
2. Tạo kết nối PostgreSQL tới Supabase bằng `bi_reader`, bật SSL và kiểm tra SELECT.
3. Đăng ký các dataset `analytics.vw_batch_market_price`,
   `analytics.vw_batch_affordability`, `analytics.vw_batch_listing_quality`,
   `analytics.vw_import_batch_quality`.
4. Dùng ba dashboard hiện có; mọi dataset cần giữ `batch_id` và `data_origin`.
5. Bật Embedded, cấu hình origin giao diện, quyền guest và tài khoản cấp token.

Backend cấp guest token cho đúng dashboard và đợt, với điều kiện dạng:

```sql
batch_id = '<batch_id đã xác thực>' AND data_origin = 'real'
```

Điều kiện này phải áp dụng cả biểu đồ thống kê chất lượng nhập batch. Xóa native
filter chỉ bỏ điều kiện khu vực/nguồn/loại phòng, không bỏ giới hạn đợt.
Không gửi tài khoản dịch vụ hoặc mật khẩu database xuống iframe.
[Tài liệu Embedded SDK của Apache Superset](https://github.com/apache/superset/blob/master/superset-embedded-sdk/README.md).

Các lệnh **đã có** để dùng sau khi chuẩn bị database và cấu hình, chạy từ thư mục
`nhom11-65httt` với Python của môi trường dự án:

```powershell
# Kiểm tra gói CSV sạch trước khi nhập.
python scripts/import_real_batches.py --validate-only

# Nhập phần dữ liệu sạch hiện được importer hỗ trợ.
$env:BI_ENV = 'cloud'
python scripts/import_real_batches.py

# Triển khai các view có sẵn, chưa bao gồm đối tượng đề xuất trong tài liệu này.
$env:PYTHONPATH = (Resolve-Path src/backend).Path
$env:BI_ENV = 'cloud_admin'
python -m bi.importer.deploy_cloud_views

# Xây dashboard dùng các view lịch sử theo batch và bật nhúng.
python src/backend/bi/superset/build_dashboards.py --mode cloud --batch-history --bootstrap --url http://localhost:8089 --user admin
python src/backend/bi/superset/configure_embedding.py --url http://localhost:8089 --user admin
```

Các lệnh trên chưa tạo bảng raw mới hoặc chuyển provider của giao diện sang DB.
`setup_bi_cloud.sh` hiện chưa truyền `--batch-history` khi xây dashboard, nên cần
cập nhật script đó hoặc chạy rõ lệnh xây dashboard theo batch như trên.

## 8. Thay nguồn CSV của ứng dụng như thế nào?

### 8.1. Những điểm đang đọc tệp và phần cần thay

| Luồng | Hiện tại | Sau chuyển đổi |
| --- | --- | --- |
| Danh sách đợt | `ai/collection_batches.py`: đọc `data/batches/catalog.json` | Query `analytics.vw_available_batches` |
| Dữ liệu sạch | `providers/batch_provider.py`: đọc `listings.csv` đúng đợt | Provider truy vấn `analytics.vw_listing_by_batch WHERE batch_id = ...` và chỉ nhận đợt công bố |
| Tab dữ liệu gốc | `ui/data_explorer_view.py` + `providers/collection_history.py`: đọc thư mục `raw/` | Repository truy vấn `analytics.vw_raw_observation` theo batch/nguồn/khu vực |
| AI với bộ lọc riêng | Tổng hợp rows từ BatchProvider | Tổng hợp đúng rows lấy từ Supabase |
| AI theo Superset | `providers/superset_sync.py`: query dataset bằng guest token | Tiếp tục cơ chế này; dataset Superset lấy từ Supabase |
| Chatbot | `MarketAiService(rows)` nhận rows đọc từ CSV | Nhận rows hoặc repository đọc DB đã giới hạn batch; không đọc corpus CSV toàn cục |
| Xuất CSV/JSON | Xuất các quan sát đọc từ tệp | Xuất kết quả truy vấn DB đã lọc |

**Chỉ cấu hình Supabase URL/password chưa làm ứng dụng bỏ CSV.**
`BatchProvider` hiện chủ động tắt kết nối Supabase khi khởi tạo để giữ đúng tập
dữ liệu cục bộ. `SupabaseProvider` cũ có thể đọc mart toàn cục và fallback CSV;
không nên thay trực tiếp bằng provider đó rồi coi là đã hỗ trợ lịch sử từng đợt.

### 8.2. Lớp truy cập dữ liệu đề xuất

Cần xây repository PostgreSQL cho giao diện, ví dụ `DatabaseBatchRepository`,
và provider tương thích các hàm thống kê hiện tại. Các hàm cần có:

```python
list_available_batches()                 # Các đợt thật đã công bố, mới nhất trước
get_batch(batch_id)                      # Metadata và xác minh đợt được phép đọc
get_listings(batch_id, filters=None)      # Tin sạch trong đúng đợt
count_raw(batch_id, filters=None)         # Tổng quan sát gốc khớp bộ lọc
get_raw_page(batch_id, filters, cursor)   # Một trang, thứ tự ổn định
get_raw_detail(batch_id, observation_id)  # Không lấy chi tiết vượt phạm vi đợt
```

Đây là hợp đồng cần triển khai, chưa phải danh sách API đang có. Truy vấn luôn
dùng tham số, ví dụ qua psycopg:

```python
cursor.execute(
    """SELECT * FROM analytics.vw_listing_by_batch
       WHERE batch_id = %s AND data_origin = 'real'
       ORDER BY listing_id""",
    (selected_batch_id,),
)
```

Repository phải xác nhận đợt đã công bố trước truy vấn này. Kết quả được chuẩn
hóa kiểu dữ liệu qua các hàm đang dùng, để lớp thống kê/AI không cần viết lại
toàn bộ. Không nối trực tiếp chuỗi người dùng vào SQL.

Phân trang, lọc nguồn/khu vực và tìm kiếm dữ liệu gốc thực hiện tại database;
không tải toàn bộ lịch sử về Pandas rồi mới phân trang. Xuất dữ liệu lấy đầy đủ
các dòng khớp bộ lọc, không chỉ trang đang hiển thị.

### 8.3. Thay đổi trong `app.py`

1. Khởi tạo repository và kiểm tra kết nối bằng role reader.
2. Lấy danh sách đợt từ database, chọn đợt đầu tiên khi phiên mới chưa có lựa chọn.
3. Lưu `selected_batch_id` dùng chung; đọc metadata và tin sạch của đợt này.
4. Truyền cùng metadata xuống dashboard/AI/chatbot. Truyền repository và batch_id
   cho tab dữ liệu gốc thay cho đường dẫn thư mục.
5. Khi đổi đợt, xóa lựa chọn dòng, bộ lọc không hợp lệ, ngữ cảnh chat cũ và trạng
   thái bridge Superset; tạo guest token và component mới.
6. Hiển thị trạng thái kết nối Supabase và thời điểm công bố dữ liệu; không ghi
   “đang dùng Supabase” nếu thực tế vẫn đọc CSV.

### 8.4. Cache và lỗi kết nối

Cache phải phân biệt ít nhất `batch_id`, phiên bản/hash dữ liệu và điều kiện lọc.
Nhận định AI cần thêm model, prompt version và dashboard vào khóa cache.
Với đợt công bố bất biến, có thể cache dữ liệu đợt lâu hơn danh sách đợt.
Khi công bố đợt mới, danh sách đợt phải hết hạn hoặc được làm mới.

Khi mất kết nối, thông báo “Không kết nối được cơ sở dữ liệu” và cho phép thử
lại; không hiển thị số 0 như kết quả truy vấn thành công. Nếu giữ cache để đọc
tạm phải ghi rõ đó là dữ liệu đã lưu và thời điểm lấy. Chế độ CSV, nếu cần cho
phát triển, phải được chọn tường minh, không tự bật trong môi trường sử dụng DB.

## 9. Đồng bộ AI và chatbot sau khi dùng database

**Mở trang hoặc đổi đợt.** Phiên mới chọn đợt đã công bố mới nhất. Khi người dùng chọn đợt khác, sidebar chuyển mã đợt đó cho các phần của ứng dụng. Nhận định tự dùng tập mặc định của dashboard trong đợt đang xem. Ví dụ, D1 đợt 2 có 106 tin giá theo phòng, còn tab 2 có 111 quan sát gốc. Trước lần lọc Superset đầu tiên, người dùng có thể áp dụng bộ lọc riêng cho nhận định.

**Áp dụng hoặc xóa bộ lọc.** Người phụ trách Superset tiếp nhận DataMask, truy vấn với quyền guest và bộ điều kiện thực tế của biểu đồ, sau đó gửi thống kê dưới dạng JSON. AI tự chuyển sang phân tích phạm vi này. Xóa hết bộ lọc trả về tập mặc định của dashboard trong cùng đợt và vẫn giữ chế độ tự động. Đổi đợt hoặc dashboard sẽ đặt lại chế độ và loại bỏ phản hồi đang chờ của phạm vi cũ.

**Điểm bàn giao.** Cùng một hợp đồng JSON được dùng cho phạm vi mặc định, bộ lọc riêng và bộ lọc Superset. Người phụ trách AI kiểm tra và diễn giải thống kê đã nhận. Khi truy vấn lỗi, trả trạng thái lỗi cho đúng phạm vi thay vì thay thế bằng thống kê toàn đợt. Kiểu dữ liệu, ví dụ và cách xử lý lỗi được quy định trong [tài liệu AI và hợp đồng JSON](giao_viec_ai_gemini_chatbot_va_hop_dong_du_lieu.md).

**Chatbot:** đọc dữ liệu sạch/dẫn chứng trong đợt sidebar đang chọn, rồi áp dụng
điều kiện trong câu hỏi. Đợt là phạm vi chung; bộ lọc nguồn/khu vực riêng của
tab 2 hoặc Superset không mặc nhiên trở thành bộ lọc chatbot. Nếu muốn hành vi
đó cần truyền thêm ngữ cảnh rõ ràng. Không kế thừa hội thoại của đợt khác.

## 10. Cập nhật các đợt tiếp theo và báo cáo tuần/tháng

Sau khi di chuyển xong dữ liệu ban đầu, crawler nên ghi quan sát vào raw qua
backend/importer; ETL đọc raw trong database để tạo snapshot. Không cần ghi CSV
rồi đọc lại để phục vụ giao diện. CSV vẫn có thể được xuất làm bản lưu.

Mỗi lần thu thập tạo một batch mới theo quy tắc đã cấu hình. Chỉ công bố sau khi
đạt kiểm tra; một đợt đang chạy hoặc thất bại không thay đợt mặc định hiện có.
Sau khi công bố, Superset truy vấn được dữ liệu mới; phiên web mới chọn đợt mới,
phiên đang xem đợt cũ giữ lựa chọn cho đến khi người dùng đổi/làm mới theo thiết kế.

Báo cáo theo tuần/tháng cần ghi rõ thống kê theo **ngày đăng** hay **thời điểm quan
sát**. Một tin xuất hiện ở nhiều tuần không được cộng thành nhiều tin duy nhất
trong tháng mà không nêu định nghĩa chỉ số. So sánh đợt 1 với đợt 2 cũng phải lưu
ý khác biệt nguồn, độ phủ và cách xác định kỳ; không kết luận chắc chắn về xu
hướng toàn thị trường chỉ từ chênh lệch số tin của hai mẫu.

Lịch chạy định kỳ là bước triển khai riêng; tài liệu này không tự tạo scheduler
hoặc giả định tác vụ thu thập hằng tuần đã được bật.

## 11. Lộ trình và điều kiện hoàn tất chuyển nguồn

| Bước | Kết quả cần có |
| --- | --- |
| 1. Chuẩn bị Supabase | Kết nối SSL, schema, quyền importer/reader hoạt động |
| 2. Bổ sung schema | Metadata công bố đợt, quan sát raw, các view đọc theo batch |
| 3. Di chuyển đợt 1 và 2 | Đủ raw, snapshot, metadata, checksum; không nhân bản khi chạy lại |
| 4. Kết nối Superset | Dataset đọc Supabase, guest token giới hạn đúng đợt |
| 5. Thay repository/provider | Sidebar, raw tab, AI và chatbot đọc DB, không còn đọc CSV trong luồng chính |
| 6. Kiểm tra và đưa vào dùng | Đối soát số liệu, thử mất kết nối, kiểm tra quyền, xác nhận không fallback CSV |

Tiêu chí nghiệm thu:

- Sidebar mặc định đợt 2; đợt processing/failed/chưa công bố không xuất hiện.
- Chọn đợt 1/2 lần lượt thấy 698/111 quan sát gốc trước khi lọc.
- Dữ liệu sạch lần lượt 672/110; biểu đồ theo phòng lần lượt có mẫu 650/106.
- Bộ lọc khu vực/nguồn trên tab 2 được thực thi tại DB và không vượt đợt.
- AI theo bộ lọc Superset có cùng cỡ mẫu và phạm vi với query tham chiếu.
- Xóa native filter vẫn giữ đợt đang chọn; đổi đợt không giữ token/ngữ cảnh chat cũ.
- Mất kết nối Supabase/Superset không tạo kết quả giả hoặc tự quay về CSV.
- Trong môi trường kiểm thử, bỏ quyền đọc thư mục dữ liệu CSV mà portal vẫn chạy
  được từ DB; xuất CSV vẫn hoạt động vì đó là kết quả truy vấn.
- Tài khoản reader không ghi được dữ liệu và trình duyệt không nhận bí mật máy chủ.

## 12. Đối chiếu với mã hiện có

| Phần | Trạng thái tại ngày lập tài liệu |
| --- | --- |
| Schema raw/core/audit/analytics và importer CSV sạch | Đã có mã nguồn |
| Hai gói dữ liệu thật, manifest, catalog cục bộ | Đã chuẩn bị |
| Sidebar theo đợt, AI/chatbot giữ phạm vi đợt | Đã có, hiện dùng provider CSV |
| View theo batch và mã Superset guest token RLS | Đã có mã nguồn; cần triển khai/kiểm thử trên máy chủ thật |
| Bảng quan sát crawler gốc và metadata công bố trong DB | Cần bổ sung |
| Import raw và catalog vào DB | Cần bổ sung |
| Provider DB thay CSV cho toàn bộ portal | Cần bổ sung |
| Kết nối Supabase/Superset/Gemini thật trong môi trường hiện tại | Chưa xác nhận; cần cấu hình dịch vụ và thông tin truy cập |

Các tệp để bắt đầu triển khai:

- Schema: `src/database/migrations/`, quyền cloud: `src/database/supabase/004_create_roles.sql`.
- View: `src/database/views/`.
- Nhập và kiểm tra: `scripts/import_real_batches.py`, `src/backend/bi/importer/`.
- Dữ liệu hiện tại: `data/batches/catalog.json`, các thư mục đợt tương ứng.
- Chỗ thay nguồn: `src/frontend/app.py`, `providers/batch_provider.py`,
  `providers/collection_history.py`, `ui/data_explorer_view.py` trong `src/frontend/`.
- Superset → AI: `src/frontend/providers/superset_sync.py` và `ui/bi_view.py`.
- Thu thập/ETL: `src/backend/bot/collect_month_batch.py`, `pipeline.py`.
- Tài liệu dữ liệu đã thu thập: [Đợt dữ liệu thật](real_collection_batches.md).
