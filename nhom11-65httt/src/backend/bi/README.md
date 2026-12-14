# PHONG TRO BI – Hệ thống phân tích thị trường phòng trọ

## 1. Giới thiệu

Phân hệ CSDL và BI thuộc dự án Hệ thống phân tích thị trường phòng trọ hỗ trợ sinh viên lựa chọn nơi ở của nhóm 11 – 65HTTT.

Hệ thống sử dụng PostgreSQL để lưu trữ dữ liệu, Python để kiểm tra và nhập liệu, Apache Superset để trực quan hóa và phân tích dữ liệu.

## 2. Công nghệ sử dụng

- PostgreSQL 16
- Apache Superset 6.1.0
- Python 3.12
- Docker và Docker Compose
- SQL, Bash và CSS

## 3. Yêu cầu môi trường

- Git
- Docker Desktop đang hoạt động
- Python 3.12
- Git Bash đối với Windows

## 4. Hướng dẫn cài đặt

### Bước 1. Clone repository

```bash
git clone -b nhom11-65httt https://github.com/HieuNguyen243/project-htkdtm.git
cd project-htkdtm/nhom11-65httt/src/backend/bi
```

### Bước 2. Cấu hình môi trường

```bash
cp .env.example .env
```

Mở file `.env` và thiết lập các mật khẩu:

- POSTGRES_PASSWORD: Mật khẩu quản trị PostgreSQL.
- DB_PASSWORD: Mật khẩu tài khoản bi_importer.
- BI_READER_PASSWORD: Mật khẩu tài khoản bi_reader.
- SUPERSET_DB_PASSWORD: Mật khẩu database metadata.
- SUPERSET_PASSWORD: Mật khẩu đăng nhập Superset.
- SUPERSET_SECRET_KEY: Khóa bảo mật ngẫu nhiên.

Tạo Secret Key bằng lệnh:

```bash
py -3.12 -c "import secrets; print(secrets.token_hex(48))"
```

Không đưa file `.env` lên GitHub.

### Bước 3. Triển khai hệ thống

```bash
bash setup_bi.sh
```

Trong lần cài đặt đầu tiên, chọn `y` khi được hỏi có tạo tài khoản admin hay không.

Tạo tài khoản admin với mật khẩu đã cấu hình. Khi chạy lại trên môi trường đã có tài khoản, chọn `n`.

Nhập mật khẩu Superset và BI Reader nếu chương trình yêu cầu.

### Bước 4. Truy cập hệ thống

- Superset: http://localhost:8089
- PostgreSQL: localhost:5433
- Database: phongtro_bi_demo

## 5. Danh sách Dashboard

| Dashboard | Đường dẫn |
|---|---|
| Phân tích giá thuê | http://localhost:8089/superset/dashboard/phongtro-market/ |
| Khả năng chi trả | http://localhost:8089/superset/dashboard/phongtro-affordability/ |
| Chất lượng dữ liệu | http://localhost:8089/superset/dashboard/phongtro-quality/ |

Hệ thống gồm 5 Dataset, 30 Chart và 3 Dashboard.

## 6. Dữ liệu kiểm thử

Hai bộ dữ liệu B001 và B002 là dữ liệu giả lập phục vụ kiểm thử chức năng.

Dữ liệu giả lập không đại diện cho thị trường phòng trọ thực tế.

## 7. Cập nhật Dashboard

```bash
python superset/build_dashboards.py --url http://localhost:8089 --user admin --bootstrap
```

## 8. Dừng hệ thống

```bash
docker compose --env-file .env -f docker-compose.yml -f docker-compose.superset.yml stop
```

Lệnh này dừng container nhưng giữ nguyên dữ liệu trong volume.

## 9. Bảo mật

- Không commit mật khẩu, Secret Key và file .env.
- Không commit bản export Superset chưa được kiểm tra.
- Tài khoản bi_reader chỉ được đọc dữ liệu phân tích.
- Tài khoản bi_importer phục vụ nhập liệu.
- Dashboard yêu cầu xác thực và phân quyền phù hợp.

## 10. Trạng thái kiểm thử

Script triển khai đã chạy thành công trên môi trường phát triển Windows.

Cần tiếp tục kiểm thử cài đặt từ bản clone mới và tích hợp dữ liệu thực tế trước khi bàn giao chính thức.
## Tài liệu phân hệ BI

- [Hướng dẫn cài đặt](../../../docs/bi/installation.md)
- [Báo cáo kiểm thử](../../../docs/bi/test_report.md)
- [Tài liệu bàn giao](../../../docs/bi/handover.md)
- [Hợp đồng dữ liệu](../../../docs/bi/data_contract.md)
- [Danh mục KPI](../../../docs/bi/kpi_catalog.md)

Phiên bản hiện tại sử dụng dữ liệu SYNTHETIC DEMO.
Người dùng nhập mật khẩu Superset khi script yêu cầu.
---

## Triển khai BI với Supabase Cloud

### 1. Công nghệ sử dụng

- PostgreSQL trên Supabase.
- Apache Superset 6.1.0.
- Python 3.12.
- Docker Compose.
- Psycopg 3.

### 2. Chuẩn bị môi trường

Yêu cầu:
- Python 3.12.
- Docker Desktop.
- Git.
- Kết nối Internet.

### 3. Cấu hình Supabase Reader

    cp .env.reader.example .env.reader

Điền BI_DB_PASSWORD bằng mật khẩu Reader
được cung cấp riêng bởi TV2.

Không commit file .env.reader lên GitHub.

### 4. Cài đặt thư viện

    python -m pip install -r requirements.txt
    python -m pip install -r superset/requirements.txt

### 5. Kiểm tra kết nối

    python -c "from cloud_database import fetch_mart; print(len(fetch_mart('mart_listings')))"

Kết quả tại batch v20261129_1139_bi_fix01: 672.

### 6. Triển khai Superset Cloud

File docker-compose.cloud.yml gồm hai service:

- superset_meta: PostgreSQL lưu metadata Superset.
- superset_bi: Apache Superset.

Không cần tạo database phòng trọ local.
Không cần import lại dữ liệu CSV.

Script setup_bi_cloud.sh đang trong giai đoạn
hoàn thiện và kiểm thử triển khai tự động.

### 7. Xây dựng Dashboard

Sau khi Superset đã chạy và có tài khoản Admin:

    python superset/build_dashboards.py --url http://localhost:8089 --mode cloud --bootstrap

### 8. Truy cập Dashboard

- Superset: http://localhost:8089
- D1: /superset/dashboard/phongtro-market/
- D2: /superset/dashboard/phongtro-affordability/
- D3: /superset/dashboard/phongtro-quality/

### 9. Kết nối dành cho AI và Web

Sử dụng module cloud_database.py.

Các Data Mart được hỗ trợ:

- mart_listings
- mart_market_summary
- mart_affordability
- mart_data_quality

TV3 và TV4 tự tích hợp module vào phân hệ tương ứng.

### 10. Tài liệu liên quan

- docs/bi/SUPABASE_HANDOVER.md
- docs/bi/CLOUD_TEST_REPORT.md

### 11. Bảo mật

- Không commit mật khẩu và API Key.
- Không sử dụng tài khoản Admin cho AI hoặc Web.
- BI Reader chỉ được đọc dữ liệu được cấp quyền.
- Không công khai dữ liệu thực tế khi chưa được phép.


## Trien khai BI voi Supabase Cloud

### Yeu cau

- Docker Desktop va Docker Compose.
- Python 3.12.
- Thong tin ket noi Supabase Reader do TV2 cung cap.

### Cai dat

Tu thu muc src/backend/bi:

    cp .env.example .env
    cp .env.reader.example .env.reader

Cau hinh mat khau Superset trong .env.
Cau hinh BI_DB_PASSWORD trong .env.reader.

Sau do chay:

    bash setup_bi_cloud.sh

Script tu dong:

- Cai dat thu vien Python.
- Kiem tra ket noi 6 Data Mart.
- Khoi dong Superset va metadata database.
- Khoi tao tai khoan Admin neu chua co.
- Tao hoac cap nhat 3 Dashboard BI.

Khong can tao PostgreSQL phong tro Local.
Khong can import lai CSV tren tung may.

### Dashboard

- http://localhost:8089/superset/dashboard/phongtro-market/
- http://localhost:8089/superset/dashboard/phongtro-affordability/
- http://localhost:8089/superset/dashboard/phongtro-quality/

### Pham vi KPI

D1 va D2 phan tich gia thue theo phong (room).
D3 danh gia chat luong toan bo du lieu.

Batch hien tai gom 672 tin:
- 650 tin thue theo phong.
- 22 tin thue theo nguoi.

### Bao mat

Khong commit cac file .env chua thong tin ket noi.
Khong cong khai du lieu khi chua duoc phep.
TV3 va TV4 su dung ket noi Reader phia may chu.

## Khôi phục an toàn bằng Superset instance mới

Không khởi động lại instance cũ nếu chưa tìm được `SUPERSET_SECRET_KEY` đã mã hóa
metadata của nó. Script yêu cầu chọn instance rõ ràng để tránh vô tình dùng lại
volume cũ:

- `bash setup_bi_cloud.sh --fresh`: tạo Superset mới tại `http://localhost:8091`,
  dùng container `phongtro_superset_fresh_app` và volume
  `phongtro_superset_fresh_metadata`. Instance cũ ở cổng 8089 và volume
  `phongtro_superset_metadata` không bị thay đổi. Mặc định chế độ này cần các view
  batch `vw_batch_market_price`, `vw_batch_affordability` và
  `vw_batch_listing_quality` đã được triển khai, có dữ liệu công bố.
- `bash setup_bi_cloud.sh --fresh --legacy-views`: chế độ tương thích rõ ràng khi
  chỉ có các view cũ `vw_market_price`, `vw_affordability` và
  `vw_listing_quality`. Chế độ này không cung cấp lịch sử batch.
- `bash setup_bi_cloud.sh --reuse-existing`: chỉ dùng khi chủ động muốn kết nối lại
  volume metadata cũ; lệnh này không sửa được lỗi key giải mã.

Trước khi chạy, cấu hình `.env` và `.env.reader` bằng thông tin riêng của máy.
Không đưa mật khẩu, database URI, Supabase key hay `SUPERSET_SECRET_KEY` thật lên
GitHub. Nếu kiểm tra view thất bại, script dừng trước khi tạo hoặc khởi động
container; cần triển khai/kiểm tra migration và dữ liệu Supabase trước, không xóa
volume để bỏ qua lỗi.

### Công bố batch hiện có cho giao diện

Trạng thái đã đối soát: batch `v20261129_1139_bi_fix01` có 672 snapshot, 672
listing duy nhất và 672 dòng accepted/representative. Với tài khoản quản trị dự
án Supabase, thực hiện theo thứ tự:

1. Chạy `src/database/supabase/010_batch_publication_and_raw.sql` trong SQL Editor.
   Migration này tạo metadata và view batch nhưng không tự công bố dữ liệu.
2. Chạy `src/database/supabase/011_publish_verified_batch_v20261129_1139_bi_fix01.sql`.
   Script này chỉ công bố batch đã đối soát ở trên; nó sẽ rollback nếu metadata,
   snapshot hoặc số dòng hiển thị không khớp 672.
3. Kiểm tra `analytics.vw_available_batches` có batch trên và
   `analytics.vw_listing_by_batch` trả 672 dòng.
4. Chạy lại `bash setup_bi_cloud.sh --fresh` để chuyển Superset instance mới sang
   dataset theo batch. Không dùng `--legacy-views` cho lần chạy này.

Không chạy bước 2 trước bước 1. Hai file SQL là thao tác trên database dùng chung;
chỉ tài khoản quản trị nên thực hiện và không gửi thông tin xác thực vào GitHub.

