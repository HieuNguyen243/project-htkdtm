# Danh Sách Nhóm Và Phân Công Nhiệm Vụ

## 1. Thông Tin Chung

- **Tên nhóm:** Nhom11 - 65HTTT
- **Tên lớp học phần:** Hệ thống kinh doanh thông minh
- **Tên đề tài:** Xây dựng hệ thống phân tích, báo cáo thị trường cho thuê phòng trọ HN tích hợp AI
- **Giảng viên hướng dẫn:** Ths. Do Oanh Cuong

---

## 2. Danh Sách Thành Viên

| STT | Họ và Tên | Mã Sinh Viên | Lớp Sinh Hoạt | Vai Trò | Nhiệm Vụ Phân Công | Tỷ Lệ Đóng Góp (%) | Email |
| :-: | :--- | :-: | :-: | :--- | :--- | :-: | :--- |
| 1 | [Nguyễn Ngọc Hiếu] | [2351160519] | [65HTTT] | Nhóm trưởng | Thiết kế kiến trúc, phát triển bot thu thập dữ liệu | 30% | 2351160519@e.tlu.edu.vn |
| 2 | [Trần Thị Minh Thư] | [2351160556] | [65HTTT] | Thành viên | Thiết kế CSDL, Xây dựng biểu đồ Superset | 25% | 2351160556@e.tlu.edu.vn |
| 3 | [Hoàng Phương Thảo] | [2351160553] | [65HTTT] | Thành viên | Xây dựng chatbot, Tích hợp AI gemini phân tích thị trường | 25% | 2351160553@e.tlu.edu.vn |
| 4 | [Trịnh Khắc Hưng] | [2351160526] | [65HTTT] | Thành viên | Xây dựng giao diện  | 20% | 2351160526@e.tlu.edu.vn |

---

## 3. Cấu Trúc Mã Nguồn Trong Thư Mục Nhóm

Mã nguồn của nhóm phải được đặt trong thư mục này theo cấu trúc khuyến nghị:

```text
<tennhom-tenlop>/
├── danhsachnhom.md        # Tệp tin thông tin nhóm này
├── README.md              # (Tùy chọn) Hướng dẫn cài đặt và chạy mã nguồn của riêng nhóm
├── docs/                  # Tài liệu phân tích, thiết kế, báo cáo đồ án
│   └── baocao.pdf
└── src/                   # Mã nguồn của dự án
    ├── backend/
    └── frontend/
```

---

## 4. Hướng Dẫn Cài Đặt Và Thực Thi Mã Nguồn

### 4.1. Môi trường yêu cầu

- **Hệ điều hành:** Windows 10/11. Các lệnh dưới đây sử dụng PowerShell; khi chạy trên Linux, cần đổi lệnh tạo/kích hoạt môi trường ảo và cú pháp biến môi trường tương ứng.
- **Nền tảng thực thi:** Python 3.12, pip và Git.
- **Cơ sở dữ liệu:** PostgreSQL trên Supabase, có thông tin kết nối Session pooler và các đợt dữ liệu đã công bố. Cấu hình hiện tại của nhóm dùng tài khoản `postgres` chung cho migration, importer, backend và kết nối dữ liệu của Superset.
- **BI:** Docker Desktop đang chạy Linux containers và Docker Compose để triển khai Apache Superset 6.1.0. Compose tự tạo PostgreSQL 16 để lưu metadata của Superset.
- **Dịch vụ AI:** Gemini API Key để tạo nhận định và câu trả lời chatbot; mô hình được chọn qua `GEMINI_MODEL` trong cấu hình.
- **Kết nối Internet:** cần khi cài thư viện, tải Docker image, tải mô hình embedding lần đầu, kết nối Supabase và gọi Gemini.
- **Cổng sử dụng:** `8501` cho Streamlit và `8089` cho Superset trên máy cục bộ.

### 4.2. Các bước cài đặt và khởi chạy

#### Bước 1. Tạo môi trường Python và cài thư viện

Mở PowerShell tại thư mục gốc `project-htkdtm`, sau đó chạy:

```powershell
Set-Location nhom11-65httt
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r src/frontend/requirements.txt -r src/backend/bi/requirements.txt -r src/backend/bi/superset/requirements.txt
```

**Tất cả lệnh tiếp theo đều chạy từ thư mục `nhom11-65httt`**, với môi trường ảo đã kích hoạt. Nếu PowerShell chặn kích hoạt, dùng `.\.venv\Scripts\python.exe` thay cho `python` trong các lệnh bên dưới. Khi mở terminal mới, chuyển về thư mục nhóm và kích hoạt lại môi trường ảo.

`src/frontend/requirements.txt` đã tham chiếu bộ thư viện AI, bao gồm ChromaDB và Sentence Transformers.

#### Bước 2. Thiết lập cấu hình dùng chung

Tạo `src/.env` từ tệp mẫu nếu chưa có:

```powershell
if (-not (Test-Path src/.env)) {
    Copy-Item src/.env.example src/.env
}
```

Mở `src/.env` và điền thông tin của môi trường triển khai:

```dotenv
BI_ENV=cloud_admin
DB_HOST=<host-session-pooler>
DB_PORT=5432
DB_NAME=postgres
DB_USER=postgres.<project-ref>
DB_PASSWORD='dien_mat_khau_CSDL'
DB_SSLMODE=require

PORTAL_DATA_SOURCE=database
SUPERSET_URL=http://localhost:8089
SUPERSET_USERNAME=admin
SUPERSET_PASSWORD='dien_mat_khau_dang_nhap_Superset'
SUPERSET_ACCESS_TOKEN=

GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.5-flash-lite
CHATBOT_CHROMA_PATH=
CHATBOT_EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
CHATBOT_EMBEDDING_REVISION=e8f8c211226b894fcb81acc59f3b34ba3efd5f42
```

Lấy `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` từ **Connect → Session pooler** của project Supabase hoặc từ thành viên phụ trách CSDL. `DB_PASSWORD` là mật khẩu PostgreSQL, giữ nguyên dạng trong `.env`. Điền `GEMINI_API_KEY` nếu sử dụng chức năng sinh nội dung AI. Giá trị `GEMINI_MODEL` trên là mặc định trong mã nguồn, cần phù hợp quyền truy cập của API key được sử dụng.

Ứng dụng đọc biến môi trường của tiến trình trước, rồi mới đọc `src/.env`. Cấu hình chung hiện tại đặt tại tệp này. Không đưa `.env`, mật khẩu hoặc API key lên Git.

#### Bước 3. Kiểm tra hoặc khởi tạo dữ liệu trên Supabase

Thiết lập đường dẫn module và kiểm tra kết nối:

```powershell
$env:PYTHONPATH = (Resolve-Path src/backend).Path
$env:BI_ENV = 'cloud_admin'
python -m bi.importer.check_cloud_connection
```

Kết nối thành công hiển thị `CONNECTION SUCCESS`. Với CSDL chung đã được nhóm triển khai, kiểm tra hai đợt dữ liệu hiện có bằng:

```powershell
python -m bi.importer.real_batch_migration --verify-only
python scripts/check_portal_database.py
```

Lệnh kiểm tra portal đọc CSDL và ghi báo cáo vào `.runtime/reports/`; chỉ gọi Gemini khi thêm cờ `--gemini`.

**Nếu triển khai trên project Supabase mới**, trước khi chạy các lệnh kiểm tra dữ liệu trên, dùng SQL Editor với tài khoản quản trị để chạy lần lượt:

1. `src/database/supabase/001_create_schema.sql`.
2. `src/database/migrations/002_create_tables.sql`.
3. `src/database/migrations/003_constraints_indexes.sql`.
4. `src/database/migrations/005_extend_tv1_schema.sql`.

Sau đó tạo bộ view và nhập/công bố hai đợt dữ liệu đã bàn giao:

```powershell
python -m bi.importer.deploy_cloud_views
python -m bi.importer.real_batch_migration --validate-only
python -m bi.importer.real_batch_migration --publish
python -m bi.importer.real_batch_migration --verify-only
python scripts/check_portal_database.py
```

`deploy_cloud_views` bao gồm migration `006_batch_publication_metadata.sql`. Quy trình nhập kiểm tra checksum, nhập dữ liệu gốc và dữ liệu sạch, đối soát rồi công bố trong một transaction. Module này dành cho hai đợt đã duyệt trong `data/batches/catalog.json`; giữ nguyên CSV, manifest và inventory của các đợt đó.

Số liệu đối chiếu của bộ dữ liệu hiện tại:

| Đợt | Batch ID | Tin chuẩn hóa | Quan sát gốc trong phạm vi |
| --- | --- | ---: | ---: |
| Tháng 11/2026 | `batch_202611_01_real` | 672 | 698 |
| Tháng 12/2026 | `batch_202612_02_real` | 110 | 111 |

Chi tiết: [Kết nối CSDL chung](docs/bi/admin_connection.md) và [bàn giao dữ liệu Supabase](docs/bi/supabase_import_handover.md).

#### Bước 4. Triển khai Superset và dashboard nhúng

Nếu nhóm đã cung cấp máy chủ Superset được cấu hình đầy đủ, điền URL và thông tin đăng nhập của máy chủ đó vào `src/.env`, rồi chuyển sang bước 5.

Nếu chạy Superset cục bộ, bổ sung hai biến sau vào `src/.env`:

```dotenv
SUPERSET_SECRET_KEY=<chuoi-ngau-nhien-dai>
SUPERSET_DB_PASSWORD=<mat-khau-kho-metadata-Superset>
```

Tạo giá trị cho `SUPERSET_SECRET_KEY` bằng:

```powershell
python -c "import secrets; print(secrets.token_hex(48))"
```

`SUPERSET_DB_PASSWORD` dành cho CSDL metadata của Superset, còn `DB_PASSWORD` dành cho dữ liệu phòng trọ trên Supabase. Lưu các giá trị đã chọn vào cấu hình, sau đó chạy:

```powershell
docker compose --env-file src/.env -f src/backend/bi/docker-compose.cloud.yml up -d --build
docker exec phongtro_superset_app superset db upgrade
docker exec phongtro_superset_app superset init
docker exec -it phongtro_superset_app superset fab create-admin --username admin --firstname BI --lastname Admin --email admin@example.com
```

Lệnh tạo admin hỏi mật khẩu tương tác; nhập mật khẩu đã đặt trong `SUPERSET_PASSWORD`. Nếu tài khoản đã tồn tại thì dùng lại tài khoản đó. Chờ Superset sẵn sàng, rồi kiểm tra:

```powershell
Invoke-WebRequest http://localhost:8089/health
```

Khi endpoint trả `OK`, dựng dashboard từ các view theo đợt và bật nhúng:

```powershell
python src/backend/bi/superset/build_dashboards.py --mode cloud --batch-history --bootstrap --url http://localhost:8089 --user admin
python src/backend/bi/superset/configure_embedding.py --url http://localhost:8089 --user admin --origin http://localhost:8501 --origin http://127.0.0.1:8501
```

Hai script hỏi mật khẩu Superset nếu chưa có biến môi trường `SUPERSET_PASSWORD` trong tiến trình. Builder đọc `DB_*` từ `src/.env` để tạo kết nối Supabase. Kết quả là **một dashboard `phongtro-market`, gồm ba tab Giá thuê, Khả năng chi trả, Chất lượng dữ liệu và 30 chart/bảng**. Chạy lại builder có thể ghi lại cấu hình chart và bố cục đã chỉnh thủ công.

Truy cập dashboard tại [http://localhost:8089/superset/dashboard/phongtro-market/](http://localhost:8089/superset/dashboard/phongtro-market/). Website tự lấy UUID nhúng và guest token qua API. Khi triển khai ở địa chỉ khác, cập nhật `SUPERSET_URL`, origin cho phép nhúng và CSP trong `src/backend/bi/superset/superset_config.py` theo địa chỉ thực tế. Xem [hướng dẫn bàn giao Superset](docs/bi/ban_giao_superset.md).

#### Bước 5. Tạo chỉ mục cho chatbot

Chatbot hiện truy xuất CSV của cả hai đợt trong `data/batches/` bằng ChromaDB cục bộ, kể cả khi portal đọc dữ liệu từ Supabase. Lần đầu chạy, tải mô hình embedding và tạo chỉ mục:

```powershell
python scripts/build_chatbot_index.py --download-model
```

Kết quả với dữ liệu hiện tại là **782 vector**, mỗi bản ghi CSV tương ứng một vector. Chỉ mục mặc định lưu tại `.runtime/chroma/`; `CHATBOT_CHROMA_PATH` cho phép đổi nơi lưu. Giữ mô hình và revision nhất quán giữa lúc tạo chỉ mục và lúc chạy ứng dụng.

Khi mô hình đã có trong cache, cập nhật chỉ mục bằng:

```powershell
python scripts/build_chatbot_index.py
```

Xem thêm [hướng dẫn chatbot CSV và ChromaDB](docs/bi/chatbot_csv_chroma.md).

#### Bước 6. Khởi chạy và sử dụng giao diện

```powershell
python -m streamlit run src/frontend/app.py
```

Mở [http://localhost:8501](http://localhost:8501). Giao diện hiện tại gồm:

- **Sidebar:** chọn đợt dữ liệu đã công bố; phiên mới mặc định chọn đợt mới nhất.
- **Phân tích và nhận định thị trường:** dashboard Superset và phần tạo nhận định Gemini theo bộ lọc riêng.
- **Dữ liệu gốc:** lọc, phân trang, xem chi tiết và xuất CSV/JSON của đợt đang chọn.
- **Nút chatbot:** hỏi đáp dựa trên các tin CSV được truy xuất từ chỉ mục của hai đợt.

Để chạy thử bằng dữ liệu cục bộ, đặt `PORTAL_DATA_SOURCE=csv` trong `src/.env` rồi khởi động lại Streamlit. Chế độ này dùng catalog, manifest và CSV trong `data/batches/`. Dashboard nhúng vẫn cần Superset đã triển khai và kết nối được CSDL. Ở chế độ `database`, lỗi kết nối được báo trên giao diện và không tự chuyển sang CSV.

Nhấn `Ctrl+C` trong terminal để dừng Streamlit. Để dừng các dịch vụ BI cục bộ:

```powershell
docker compose --env-file src/.env -f src/backend/bi/docker-compose.cloud.yml stop
```

### 4.3. Thực thi phân hệ thu thập và ETL (khi cần)

Cài thêm thư viện bot:

```powershell
python -m pip install -r src/backend/bot/requirements.txt
```

Xử lý các CSV nguồn hiện có, lưu snapshot và kiểm tra kết quả:

```powershell
python src/backend/bot/pipeline.py --skip-scrape --snapshot
python src/backend/bot/pipeline.py --validate
```

Để thu thập lại từ các nguồn đã cấu hình rồi thực hiện ETL:

```powershell
python src/backend/bot/pipeline.py --snapshot
```

Pipeline tạo `data/listings.csv`, `data/listings_all.csv`, `data/records_to_review.csv`, `data/manifest.json` và snapshot tại `data/releases/<version>/`. Kết quả này **chưa tự trở thành đợt đã công bố trên portal**. Việc thêm đợt mới cần quy trình kiểm tra, nhập và công bố dữ liệu tương ứng.

Nếu sử dụng hạ tầng bot Playwright, cài trình duyệt bằng `python -m playwright install chromium`. Tham số và cách chạy từng nguồn xem tại [README bot](src/backend/bot/README.md).

### 4.4. Kiểm tra sau cài đặt và xử lý lỗi thường gặp

Kiểm tra gói dữ liệu mà không kết nối CSDL:

```powershell
python scripts/import_real_batches.py --validate-only
```

Chạy các bộ kiểm thử giao diện và BI:

```powershell
python -m pytest src/frontend/checks src/backend/bi/checks -q
```

Các ca tích hợp Supabase được bật riêng khi đã có cấu hình kết nối:

```powershell
$env:RUN_SUPABASE_INTEGRATION = '1'
python -m pytest src/frontend/checks/test_database_portal_live.py -q
Remove-Item Env:RUN_SUPABASE_INTEGRATION
```

| Hiện tượng | Cách xử lý |
| --- | --- |
| Thiếu module Python | Kiểm tra đang dùng Python trong `.venv` và đã cài các tệp requirements ở bước 1. |
| Không kết nối được CSDL | Kiểm tra `DB_*`, endpoint Session pooler, mật khẩu, SSL và biến môi trường có ghi đè `src/.env` hay không; chạy lại `check_cloud_connection`. |
| Không có đợt dữ liệu trên sidebar | Kiểm tra dữ liệu đã nhập thành công và có `published_at`; đối soát bằng `real_batch_migration --verify-only`. |
| Dashboard trống hoặc bị từ chối nhúng | Kiểm tra `/health`, tài khoản Superset, dashboard đã dựng, cấu hình Embedded/origin/CSP và quyền cấp guest token. |
| Chatbot báo chưa có mô hình hoặc chỉ mục | Chạy `build_chatbot_index.py --download-model` lần đầu; dùng cùng model/revision và tạo lại chỉ mục khi CSV thay đổi. |
| Gemini không trả lời hoặc không tạo nhận định | Kiểm tra `GEMINI_API_KEY`, quyền truy cập `GEMINI_MODEL`, hạn mức và kết nối Internet. |
| Cổng 8501 đang được dùng | Chọn cổng khác bằng `--server.port`, đồng thời cập nhật origin nhúng và CSP của Superset theo cổng mới. |
