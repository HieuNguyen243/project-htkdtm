# Bàn giao Superset và tích hợp website

Tài liệu dành cho thành viên phụ trách Superset, cập nhật ngày **14/12/2026**.
Thực hiện các lệnh từ thư mục **`nhom11-65httt`**. Mục tiêu bàn giao là một dashboard `phongtro-market` với ba tab Superset,
30 thành phần biểu đồ/bảng và khả năng nhúng đúng đợt được chọn trên website.

## 1. Dữ liệu và các thành phần đã có

Supabase đã có hai đợt dữ liệu thật được đối soát và công bố. Các dịch vụ dùng chung
kết nối quản trị PostgreSQL đã cấu hình trong `src/.env` theo lựa chọn của nhóm.

| Đợt | `batch_id` | Tin chuẩn hóa | Quan sát gốc | Tin giá theo phòng |
| --- | --- | ---: | ---: | ---: |
| 1 | `batch_202611_01_real` | 672 | 698 | 650 |
| 2 | `batch_202612_02_real` | 110 | 111 | 106 |

Website mở phiên mới ở đợt 2, lấy danh sách từ `analytics.vw_available_batches`
theo `batch_no DESC`. Khi người dùng đổi đợt, backend website cấp guest token mới
cho dashboard tổng hợp. Ba tab bên trong Superset dùng lại cho mọi đợt.
Website nhúng một dashboard. Người xem chuyển góc phân tích ngay trong iframe bằng
các tab **Giá thuê**, **Khả năng chi trả**, **Chất lượng dữ liệu**.

| Thành phần | Phần việc của thành viên Superset |
| --- | --- |
| Supabase | Dùng kết nối PostgreSQL và bốn view phân tích đã chuẩn bị |
| Superset | Tạo kết nối, dataset, chart, dashboard và cấu hình Embedded |
| Website | Điền cấu hình Superset trên máy chủ, kiểm tra biểu đồ nhúng và chuyển đợt |
| Nhận định AI | Đọc Supabase, có bộ lọc riêng, người dùng bấm tạo nhận định |
| Chatbot | Tra cứu CSV của cả hai đợt qua ChromaDB local |

Bộ lọc quận/nguồn/loại phòng trong Superset cập nhật biểu đồ. Phạm vi nhận định AI
được xác định bởi đợt trên sidebar và bộ lọc ở phần nhận định.

Bộ view, các định nghĩa chart và giao thức API đã có kiểm thử SQL/giả lập. Nhóm
hiện cần triển khai máy chủ Superset và nghiệm thu nhúng trên dịch vụ thật.

## 2. Chuẩn bị cấu hình

Lấy thông tin kết nối project từ người phụ trách CSDL hoặc file `src/.env` trên máy
chủ. Các giá trị dưới đây là chỗ điền cấu hình.

```dotenv
BI_ENV=cloud_admin
DB_HOST=<host-session-pooler>
DB_PORT=5432
DB_NAME=postgres
DB_USER=postgres.<project-ref>
DB_PASSWORD='<mat-khau-database>'
DB_SSLMODE=require

PORTAL_DATA_SOURCE=database
SUPERSET_URL=http://localhost:8089
SUPERSET_USERNAME=admin
SUPERSET_PASSWORD='<mat-khau-dang-nhap-Superset>'
```

`DB_PASSWORD` dùng cho kết nối Supabase. `SUPERSET_PASSWORD` dùng đăng nhập Superset.
Giữ mật khẩu PostgreSQL nguyên dạng trong `.env`. Khi tự điền URI, mã hóa các ký tự
đặc biệt trong phần username/password bằng percent-encoding.

Để lấy đúng endpoint, mở project Supabase, chọn **Connect → Session pooler** và sao
chép host, port, database, username. Session pooler dùng cổng 5432 và username dạng
`postgres.<project-ref>`, phù hợp kết nối công cụ BI qua IPv4. Dùng `sslmode=require`
cho kết nối của dự án. [Hướng dẫn kết nối Supabase](https://supabase.com/docs/guides/database/connecting-to-postgres)

Website đọc cấu hình Superset từ biến môi trường của tiến trình, sau đó từ `src/.env`.
Các script tạo dashboard và bật Embedded nhận `--url`, `--user`, rồi hỏi mật khẩu
qua dòng lệnh. Chúng cũng nhận `SUPERSET_PASSWORD` từ môi trường tiến trình.

### Khi nhóm đã có máy chủ Superset

Kiểm tra URL từ máy chạy website và trình duyệt của người xem. Cùng một
`SUPERSET_URL` đang được backend dùng để gọi API và trình duyệt dùng để tải iframe.
Chọn địa chỉ truy cập được từ cả hai nơi.

### Khi nhóm khởi tạo Superset bằng Docker của dự án

Dockerfile hiện dùng `apache/superset:6.1.0` và có driver PostgreSQL `psycopg2-binary`.
Thêm hai giá trị vào `src/.env` trước khi chạy Compose.

```dotenv
SUPERSET_SECRET_KEY=<chuoi-ngau-nhien-dai-cho-Superset>
SUPERSET_DB_PASSWORD=<mat-khau-kho-metadata-Superset>
```

`SUPERSET_DB_PASSWORD` dành cho kho metadata lưu chart/dashboard của Superset.
Có thể tạo chuỗi ngẫu nhiên bằng lệnh sau và lưu kết quả vào cấu hình máy chủ.

```powershell
python -c "import secrets; print(secrets.token_hex(48))"
```

Khởi động và khởi tạo dịch vụ.

```powershell
docker compose --env-file src/.env -f src/backend/bi/docker-compose.cloud.yml up -d --build
docker exec phongtro_superset_app superset db upgrade
docker exec phongtro_superset_app superset init
docker exec -it phongtro_superset_app superset fab create-admin --username admin --firstname BI --lastname Admin --email admin@example.com
```

Lệnh tạo admin hỏi mật khẩu tương tác. Với tài khoản đã tồn tại, dùng tài khoản đó
để đăng nhập. Kiểm tra sức khỏe dịch vụ và mở giao diện.

```powershell
Invoke-WebRequest http://localhost:8089/health
```

Compose hiện ánh xạ `127.0.0.1:8089` trên máy chạy Docker. Với triển khai dùng chung
qua mạng, người triển khai cung cấp URL Superset cho nhóm và cập nhật origin nhúng
ở mục 7 theo địa chỉ website thực tế.

## 3. Kết nối Superset với Supabase

Trong Superset, mở **Settings → Database Connections → + Database**, chọn PostgreSQL.
Tên menu có thể khác nhẹ theo phiên bản. Điền các trường theo `DB_*` đã chuẩn bị.

| Trường | Giá trị |
| --- | --- |
| Display name | `PhongTro BI Cloud` |
| Host | `DB_HOST` |
| Port | `DB_PORT`, hiện là 5432 |
| Database | `postgres` |
| Username | `DB_USER` |
| Password | `DB_PASSWORD` |
| SSL | Bật, tương ứng `sslmode=require` |

Nếu dùng ô SQLAlchemy URI, cấu trúc kết nối là

```text
postgresql+psycopg2://postgres.<project-ref>:<password-url-encoded>@<pooler-host>:5432/postgres?sslmode=require
```

Bấm **Test Connection**, rồi lưu kết nối. Trong SQL Lab, chọn kết nối vừa tạo và chạy

```sql
SELECT current_database(), current_user;

SELECT batch_id, batch_no, label, dataset_version, published_at
FROM analytics.vw_available_batches
ORDER BY batch_no DESC;
```

Kết quả cần có database `postgres` và hai mã đợt ở mục 1. Trên session pooler,
`DB_USER` có hậu tố project, còn `current_user` trong PostgreSQL là `postgres`.

Chi tiết cấu hình admin được ghi trong [hướng dẫn kết nối chung](admin_connection.md).
Thông tin kết nối thật được lưu trong cấu hình máy chủ và chia sẻ trực tiếp trong nhóm.

## 4. Đăng ký bốn dataset

Mở **Data → Datasets → + Dataset**. Chọn database `PhongTro BI Cloud`, schema
`analytics`, lần lượt đăng ký bốn view sau.

| Mã | View | Đơn vị dữ liệu | Dashboard |
| --- | --- | --- | --- |
| P | `vw_batch_market_price` | Một tin chuẩn hóa trong một đợt | D1, giá thuê |
| A | `vw_batch_affordability` | Một tin chuẩn hóa trong một đợt | D2, khả năng chi trả |
| Q | `vw_batch_listing_quality` | Một tin chuẩn hóa trong một đợt | D3, chất lượng dữ liệu |
| B | `vw_import_batch_quality` | Một dòng tổng hợp nhập liệu trong một đợt | D3, nhật ký nhập |

Kiểm tra metadata có `batch_id`, `data_origin`, `dataset_version`. Với P/A/Q,
kiểm tra thêm `listing_id`, `district`, `source_name`, `room_type`, `price_basis`,
`rent_vnd_month`, `area_m2`. Với dataset đã tồn tại, dùng chức năng đồng bộ cột
trong màn hình chỉnh sửa dataset để nhận metadata view mới.

`vw_available_batches` và `vw_listing_by_batch` phục vụ backend và đối soát. Bộ
30 chart phía dưới dùng P/A/Q/B. SQL nguồn và danh mục metric đầy đủ có trong
[bàn giao view](superset_views_handover.md).

Các view hiện có chỉ trả các đợt thật đã nhập thành công và được công bố.
Nếu cần phục hồi view, trao đổi với thành viên CSDL và dùng bundle
[`010_deploy_superset_views.sql`](../../src/database/supabase/010_deploy_superset_views.sql).

## 5. Tạo dashboard và biểu đồ

### Cách dựng bằng script có sẵn

Chuẩn bị Python có các dependency BI và requests. Với môi trường ở thư mục gốc repo,
có thể dùng `..\.venv\Scripts\python.exe` thay cho `python` trong các lệnh dưới.

```powershell
python -m pip install -r src/backend/bi/requirements.txt -r src/backend/bi/superset/requirements.txt
python src/backend/bi/superset/build_dashboards.py --mode cloud --batch-history --bootstrap --url http://localhost:8089 --user admin
```

Nhập mật khẩu Superset khi được hỏi. Cờ `--mode cloud --batch-history` chọn các view
theo đợt với `data_origin='real'`. `--bootstrap` tạo kết nối `PhongTro BI Cloud` và
dataset còn thiếu, sử dụng `DB_*` trong `src/.env` cho kết nối mới.

Script tạo hoặc cập nhật dashboard `phongtro-market` với ba tab và 30 chart.
Tên chart giữ mã D1/D2/D3 để phân biệt các chỉ số trùng tên giữa các tab. Khi chạy lại sau
khi đã chỉnh biểu đồ thủ công, script có thể ghi lại cấu hình chart và bố cục.
Với kết nối database đã tồn tại, chỉnh credentials của kết nối đó trong Superset.

### Chuyển từ bộ ba dashboard cũ

Script dùng lại ID của `phongtro-market`, đưa các chart của hai dashboard
`phongtro-affordability` và `phongtro-quality` vào hai tab tương ứng. Khi tìm được
chart cũ theo quyền sở hữu và tên, script dùng lại ID, đổi tên có tiền tố D1/D2/D3
và bổ sung liên kết với dashboard tổng hợp. Các dashboard khác đang dùng chung
chart tiếp tục được giữ trong danh sách liên kết của chart.

Sau khi dashboard tổng hợp đã lưu đầy đủ và published, script chuyển hai dashboard
cũ còn lại sang draft. Nếu triển khai gián đoạn, có thể chạy lại cùng lệnh để tiếp
tục. Khi dựng mới, kết quả có một dashboard, ba tab, 30 chart. Bật lại cấu hình
Embedded theo mục 7 để nhận UUID của dashboard tổng hợp.

### Các điều kiện cần giữ khi tự dựng hoặc chỉnh chart

| Tab trong dashboard `phongtro-market` | Mã nhóm | Dataset chính | Bộ lọc cố định |
| --- | --- | --- | --- |
| Giá thuê | D1 | P | `data_origin IN ['real']`, `price_basis IN ['room']` |
| Khả năng chi trả | D2 | A | `data_origin IN ['real']`, `price_basis IN ['room']` |
| Chất lượng dữ liệu | D3 | Q và B | `data_origin IN ['real']` |

Đặt Time range thành **No filter**. Mỗi chart đọc dữ liệu từng tin trong view để
Superset tính aggregate sau khi áp dụng bộ lọc. Dashboard dùng chung giữ phạm vi
`batch_id` do guest token của website cấp khi nhúng. Khi xem trực tiếp ở Superset
để đối soát, áp dụng tạm `batch_id` của đợt cần kiểm tra rồi bỏ điều kiện tạm trước
khi lưu dashboard dùng chung.

Trong Superset Edit Dashboard, thêm một thành phần **Tabs** và đặt tên ba tab
như bảng trên. Kéo 10 chart tương ứng vào từng tab. Giữ Time range là **No filter**
và publish dashboard với slug `phongtro-market`.

Giữ một chart **Big Number Total** ở mỗi tab, với metric SQL chính xác

```sql
COUNT(DISTINCT listing_id)
```

Đó là chart tổng số tin D1.01, D2.01, D3.01 trên dataset P, A, Q tương ứng. Cấu hình
metric là **Custom SQL**, `expressionType=SQL`. Điều kiện chart này dùng kiểu
**SIMPLE / WHERE** cho `data_origin` và `price_basis` theo bảng trên. Backend đọc
ba chart tổng và metadata của đủ bốn dataset để xác thực dashboard trước khi cấp
token nhúng. Giữ `batch_id` và `data_origin` trên cả P/A/Q/B.

### Danh mục 30 thành phần

| Mã | Thành phần | Dataset và cấu hình chính |
| --- | --- | --- |
| D1.01 | Tổng tin thuê theo phòng | P, `COUNT(DISTINCT listing_id)` |
| D1.02 | Tin có giá hợp lệ | P, `SUM(valid_price)` |
| D1.03 | Giá thuê phòng trung vị | P, `PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY rent_vnd_month)` |
| D1.04 | P25 giá thuê | P, percentile 0.25 của giá |
| D1.05 | P75 giá thuê | P, percentile 0.75 của giá |
| D1.06 | Giá/m² trung vị | P, percentile 0.5 của `rent_per_m2` |
| D1.07 | Giá theo quận | P, median giá theo `district` |
| D1.08 | Phân bố giá | P, số tin theo `price_range_label`, `valid_price=1`, sort `price_range_order` |
| D1.09 | Giá/m² theo quận | P, median `rent_per_m2` theo `district` |
| D1.10 | Danh sách phòng | P, mã tin, quận, loại, giá, diện tích, đơn giá, nguồn |
| D2.01 | Tổng tin thuê theo phòng | A, `COUNT(DISTINCT listing_id)` |
| D2.02 | Tin có giá hợp lệ | A, `SUM(valid_price)` |
| D2.03 | Tin phù hợp 3 triệu | A, `SUM(affordable_3m)` |
| D2.04 | Tỷ lệ phù hợp 3 triệu | A, `1.0*SUM(affordable_3m)/NULLIF(SUM(valid_price),0)` |
| D2.05 | Độ phủ giá | A, `1.0*SUM(valid_price)/NULLIF(COUNT(*),0)` |
| D2.06 | Thiếu giá | A, `COUNT(*) FILTER (WHERE rent_vnd_month IS NULL)` |
| D2.07 | So sánh ngân sách | A, tỷ lệ phù hợp cho ngưỡng 2/3/4/5 triệu |
| D2.08 | Phù hợp ngân sách 3 triệu | A, donut số tin theo `affordable_3m_label`, `valid_price=1` |
| D2.09 | Khả năng chi trả theo quận | A, tỷ lệ phù hợp 3 triệu theo `district` |
| D2.10 | Phòng phù hợp | A, bảng tin với `affordable_3m=1` |
| D3.01 | Tổng tin trong đợt | Q, `COUNT(DISTINCT listing_id)` |
| D3.02 | Thiếu giá | Q, `SUM(missing_price)` |
| D3.03 | Nghi trùng | Q, `SUM(suspected_duplicate)` |
| D3.04 | Tỷ lệ nhập thành công | B, `1.0*SUM(accepted_rows)/NULLIF(SUM(total_rows),0)` |
| D3.05 | Lỗi nhập liệu | B, `SUM(error_count)` |
| D3.06 | Tỷ lệ thiếu dữ liệu | Q, trung bình từng cột cờ thiếu giá, diện tích, địa chỉ, quận, phí |
| D3.07 | Chất lượng vị trí | Q, số tin theo `geo_confidence_label` |
| D3.08 | Độ mới theo nguồn | Q, `AVG(freshness_hours)` theo `source_name` |
| D3.09 | Kết quả nhập batch | B, `SUM(accepted_rows)`, `SUM(rejected_rows)` theo `batch_id` |
| D3.10 | Nhật ký nhập liệu | B, batch, phiên bản, trạng thái, số dòng, tỷ lệ, lỗi, ngày nhập |

Với D3.06, tạo năm metric riêng `AVG(missing_price)`, `AVG(missing_area)`,
`AVG(missing_address)`, `AVG(missing_district)`, `AVG(missing_fee_info)`.

Các tỷ lệ 0–1 dùng format `.2%`. Cột B `acceptance_rate` đã là 0–100, có thể dùng
`acceptance_ratio` 0–1 để định dạng `.2%`. Giá tính VND/phòng/tháng ở D1/D2.
Giá/m² là median các đơn giá trong view. Hiển thị tỷ lệ/median NULL bằng trạng thái
chưa có dữ liệu. Với D3.08, đặt cache timeout tối đa 300 giây và hiển thị mốc
`freshness_measured_at` khi giải thích độ mới.

Script hiện dùng các mã nhóm `price_range`, `affordable_3m`, `geo_confidence`.
Sau khi dựng, có thể chuyển sang cột `_label` tương ứng để hiển thị tiếng Việt.
Đối chiếu [danh mục metric chi tiết](superset_views_handover.md) khi chỉnh định dạng.

## 6. Bộ lọc theo đợt và bộ lọc trong dashboard

Tạo ba native filter kiểu **Select**, cho phép chọn nhiều giá trị.

| Nhãn | Cột | Phạm vi |
| --- | --- | --- |
| Khu vực | `district` | Các chart P/A/Q |
| Nguồn | `source_name` | Các chart P/A/Q |
| Loại phòng | `room_type` | Các chart P/A/Q |

Đặt nguồn lấy giá trị của native filter là dataset P. Đặt scope trên toàn dashboard,
kiểm tra các chart A và Q nhận được filter theo các cột cùng tên.
Loại D3.04, D3.05, D3.09, D3.10 khỏi phạm vi ba native filter này và ghi
caption **Nhật ký nhập liệu của toàn đợt đang chọn**. Dữ liệu B phản ánh lần nhập
toàn đợt. Tổng nhập sạch của B là 672/110, còn số quan sát gốc là 698/111.

Trong một filter, nhiều giá trị có quan hệ IN. Giữa các filter là AND. Đổi bộ lọc
và xóa bộ lọc vẫn giữ điều kiện đợt từ guest token. Khi kiểm tra trực tiếp bằng
tài khoản quản trị trên Superset, dùng điều kiện đợt tạm để đối soát từng đợt.

## 7. Bật Embedded và kết nối website

### Cấu hình Superset

File [`superset_config.py`](../../src/backend/bi/superset/superset_config.py) đã có
`EMBEDDED_SUPERSET=True`, guest token 300 giây, `GUEST_ROLE_NAME='Gamma'` và CSP
cho website local. Với dịch vụ Superset có sẵn, đưa các thiết lập tương ứng vào
cấu hình đang được dịch vụ đó sử dụng rồi khởi động lại.
`GUEST_TOKEN_JWT_AUDIENCE` phải trùng URL Superset mà website dùng trong
`SUPERSET_URL` (gồm scheme, hostname và port); không dùng địa chỉ nội bộ của
container như `http://0.0.0.0:8080/`.

`Gamma` ở đây là vai trò xem dashboard của cơ chế guest trên Superset. Kiểm tra
vai trò này có quyền xem các dataset cần dùng. Tài khoản quản trị Superset dùng
để dựng dashboard và cấp guest token. Kết nối PostgreSQL tiếp tục dùng tài khoản
quản trị Supabase đã chuẩn bị ở mục 2.

Tài khoản gọi API cần quyền đọc dashboard/chart/dataset, lấy CSRF token và cấp
guest token, gồm `can_grant_guest_token`. Embedded SDK nhận guest token do backend
cấp, tài nguyên trong token là UUID dashboard và điều kiện RLS xác định phạm vi
dữ liệu. [Tài liệu Embedded SDK của Superset 6.1.0](https://github.com/apache/superset/blob/6.1.0/superset-embedded-sdk/README.md)

Trong menu dashboard, mở cấu hình Embed và thêm origin của website, gồm scheme,
hostname và port. Với website local, dùng cả `http://localhost:8501` và
`http://127.0.0.1:8501`. Đồng thời cập nhật `frame-ancestors` trong
`TALISMAN_CONFIG` theo các origin thực tế được phép nhúng.

Bật Embedded cho dashboard tổng hợp bằng lệnh

```powershell
python src/backend/bi/superset/configure_embedding.py --url http://localhost:8089 --user admin --origin http://localhost:8501 --origin http://127.0.0.1:8501
```

Script hỏi mật khẩu Superset, thêm origin vào cấu hình Embedded hiện có và in
một embedded UUID của `phongtro-market`. Origin cho phép ở dashboard và `frame-ancestors`
trong cấu hình dịch vụ cần cùng bao phủ địa chỉ website. Đối với website HTTPS,
cấu hình URL Superset HTTPS để trình duyệt tải được iframe.

### Cấu hình trên website

Điền `SUPERSET_URL`, `SUPERSET_USERNAME`, `SUPERSET_PASSWORD` vào `src/.env` trên
máy chạy Streamlit. Có thể dùng `SUPERSET_ACCESS_TOKEN` thay thông tin đăng nhập
khi nhóm đã có cơ chế cấp và làm mới access token.

Backend tự đọc ID chart/dataset và embedded UUID qua API của slug
`phongtro-market`. Các tab bên trong dashboard dùng chung embedded UUID này. Thành viên Superset cung cấp URL và xác nhận cấu hình nhúng đã hoàn tất.
Website dùng component [`superset_bridge`](../../src/frontend/components/superset_bridge/__init__.py)
và Embedded SDK để đưa dashboard vào tab **Phân tích và nhận định thị trường**.

Ví dụ điều kiện RLS mà backend gửi cho guest token khi sidebar chọn đợt 2

```sql
batch_id = 'batch_202612_02_real' AND data_origin = 'real'
```

Điều kiện này áp dụng cho cả dataset B trên D3. Các view P/A/Q/B đều có `batch_id`.
Backend kiểm tra mã đợt, cấp lại token khi chuyển đợt và xử lý yêu cầu làm mới token.
Mật khẩu database và tài khoản quản trị Superset được giữ trên máy chủ. Component
nhúng nhận guest token giới hạn dashboard và đợt.

Chạy website từ thư mục nhóm bằng lệnh

```powershell
python -m streamlit run src/frontend/app.py
```

Mở website, chuyển lần lượt ba tab bên trong Superset và hai đợt trên sidebar để
nghiệm thu. Website hiển thị dashboard tổng hợp và phần nhận định AI phía dưới.
Mã Embedded SDK giữ `hideTab=false` để các tab của Superset hiển thị. Bridge phụ trách
nhúng và làm mới guest token. Bộ lọc nhận định AI hoạt động độc lập với bộ lọc Superset.

## 8. Đối soát và nghiệm thu

Chạy [`superset_reference_queries.sql`](../../src/database/validation/superset_reference_queries.sql)
trong SQL Lab. File đang chọn đợt 2. Thay nhất quán mã đợt để chạy đối soát đợt 1.

| Chỉ số | Đợt 1 | Đợt 2 |
| --- | ---: | ---: |
| D3.01, tổng tin chuẩn hóa | 672 | 110 |
| D1.01/D2.01, số tin giá theo phòng | 650 | 106 |
| D1.03, trung vị giá phòng | 3.800.000 | 3.500.000 |
| D1.04, P25 | 2.800.000 | 2.800.000 |
| D1.05, P75 | 4.800.000 | 4.387.500 |
| D1.06, trung vị giá/m² | 153.333,33 | 143.428,57 |
| Mẫu giá/m² | 649 | 106 |
| Số tin không quá 2/3/4/5 triệu | 66 / 217 / 371 / 536 | 13 / 42 / 72 / 92 |
| D3.03, nghi trùng | 66 | 10 |
| B, nhập tổng/chấp nhận | 672 / 672 | 110 / 110 |

Các mốc này đã đối soát trên Supabase. Khi lọc thêm, dùng SQL với cùng WHERE để
tính lại kết quả mong đợi. Tỷ lệ ngân sách dùng mẫu số `SUM(valid_price)` trong
phạm vi đang xem.

| Ca | Thao tác | Điều kiện đạt |
| --- | --- | --- |
| AT01 | Mở phiên website mới | Sidebar chọn đợt mới nhất đã công bố |
| AT02 | Chuyển ba tab Superset, đợt 2 | Cùng một iframe/UUID, chart đếm D1.01/D2.01/D3.01 hiện 106/106/110 tin |
| AT03 | Đổi sidebar sang đợt 1 | Chart đếm chuyển thành 650/650/672 tin |
| AT04 | Chọn Cầu Giấy rồi thêm một nguồn | P/A/Q khớp SQL cùng đợt và cùng filter |
| AT05 | Xóa toàn bộ native filter | Dashboard trở về toàn đợt đang chọn |
| AT06 | Lọc quận trên D3 | Chart Q đổi theo filter, B giữ tổng nhập toàn đợt |
| AT07 | Chuyển tab và thay filter Superset | KPI, bộ lọc và nhận định AI giữ phạm vi riêng |
| AT08 | Thay filter nhận định AI | Biểu đồ Superset giữ filter hiện tại |
| AT09 | Để trang mở hơn 5 phút | Token được làm mới, dashboard tiếp tục tải được |
| AT10 | Kiểm tra iframe trên trình duyệt | Một dashboard có ba tab, đúng đợt, guest token áp dụng P/A/Q/B |
| AT11 | Thử phạm vi cho kết quả rỗng | Số đếm và trạng thái không dữ liệu hiển thị đúng, median/tỷ lệ NULL |
| AT12 | Chạy lại builder, rồi mở website triển khai | Một dashboard tổng hợp, 30 chart giữ ID; browser/backend truy cập được Superset, origin hợp lệ |

## 9. Lỗi thường gặp

| Triệu chứng | Kiểm tra |
| --- | --- |
| Kết nối database thất bại | Host/username từ Connect, mật khẩu PostgreSQL, SSL, kết nối mạng từ máy/container Superset |
| Thiếu driver PostgreSQL | Dùng Dockerfile có `psycopg2-binary` hoặc bổ sung driver cho bản Superset đang chạy |
| Builder báo thiếu dataset | Database phải tên `PhongTro BI Cloud`, schema `analytics`; dùng cờ cloud và batch-history |
| Chart trả 0 tin cho cả hai đợt | Time range, điều kiện `data_origin`, cơ sở giá, batch tạm còn lưu trên chart |
| Tổng tin D1 là 110 thay vì 106 ở đợt 2 | Kiểm tra điều kiện `price_basis='room'` trên mọi chart D1/D2 |
| Website báo thiếu dataset/biểu đồ tổng | Dashboard phải có đủ P/A/Q/B và ba Big Number Total dùng Custom SQL `COUNT(DISTINCT listing_id)` trên P/A/Q |
| Website báo dataset không khớp | Kiểm tra slug, schema và các view `vw_batch_*` cùng cột `batch_id` |
| Iframe trắng hoặc bị từ chối | Embedded bật, UUID tồn tại, allowed origins, CSP `frame-ancestors`, scheme HTTP/HTTPS và quyền xem dataset của guest |
| API trả 401/403 | Tài khoản Superset, access token còn hạn, quyền đọc metadata/CSRF/cấp guest token |
| Tỷ lệ hiển thị lớn gấp 100 | Phân biệt `acceptance_ratio` 0–1 và `acceptance_rate` 0–100 |
| Lọc quận làm đổi nhật ký nhập | Exclude các chart B khỏi native filter quận/nguồn/loại phòng |
| Chuyển đợt vẫn thấy số cũ | Kiểm tra guest token mới, RLS batch, điều kiện batch cố định trong chart và cache |

## 10. Thành phần cần bàn giao lại cho nhóm

- URL Superset truy cập được từ website và browser, phiên bản dịch vụ đang dùng.
- Kết nối `PhongTro BI Cloud` đã Test Connection thành công và bốn dataset đã có.
- Slug `phongtro-market`, một embedded UUID và dashboard đã published với ba tab.
- Danh sách origin cho phép nhúng, cấu hình CSP đã áp dụng và tài khoản đã điền
  trong cấu hình máy chủ.
- Ảnh hoặc bảng kết quả AT01–AT12, đặc biệt chuyển tab, số đếm hai đợt và nhật ký B khi lọc quận.
- Bản export dashboard nếu nhóm cần sao lưu cấu hình, lưu qua kênh nội bộ phù hợp.

Tài liệu liên quan gồm [hợp đồng view và metric](superset_views_handover.md),
[đối soát dữ liệu nhập](supabase_import_handover.md) và
[khung tích hợp portal](portal_database_integration.md).
