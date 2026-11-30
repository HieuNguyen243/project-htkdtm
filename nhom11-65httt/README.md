
# HỆ THỐNG PHÂN TÍCH THỊ TRƯỜNG PHÒNG TRỌ HỖ TRỢ SINH VIÊN LỰA CHỌN NƠI Ở

![Python](https://img.shields.io/badge/Python-3.12-blue)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-blue)
![Supabase](https://img.shields.io/badge/Supabase-Database-green)
![Streamlit](https://img.shields.io/badge/Streamlit-Frontend-red)
![Superset](https://img.shields.io/badge/Apache%20Superset-BI-orange)
![Machine Learning](https://img.shields.io/badge/Machine%20Learning-AI-purple)
![Docker](https://img.shields.io/badge/Docker-Deployment-blue)

---

## 1. Thông tin dự án

| Thông tin | Nội dung |
|---|---|
| Trường | Trường Đại học Thủy Lợi |
| Khoa | Công nghệ thông tin |
| Học phần | Hệ thống Kinh doanh thông minh |
| Giảng viên hướng dẫn | ThS. Đỗ Oanh Cường |
| Nhóm thực hiện | Nhóm 11 – 65HTTT |
| Tên đề tài | Hệ thống phân tích thị trường phòng trọ hỗ trợ sinh viên lựa chọn nơi ở |
| Nhánh phát triển | `nhom11-65httt` |

## 2. Giới thiệu đề tài

Việc tìm kiếm phòng trọ phù hợp với ngân sách, vị trí và nhu cầu sinh hoạt là một trong những khó khăn phổ biến của sinh viên tại Hà Nội.

Thông tin phòng trọ trên các nền tảng trực tuyến thường phân tán, thiếu đồng nhất về giá thuê, diện tích, tiện ích và vị trí. Điều này khiến sinh viên mất nhiều thời gian tìm kiếm, so sánh và đánh giá các lựa chọn.

Dự án xây dựng hệ thống tích hợp Data Engineering, Business Intelligence và Artificial Intelligence nhằm:

- Thu thập và chuẩn hóa dữ liệu phòng trọ từ nhiều nguồn.
- Xây dựng cơ sở dữ liệu tập trung phục vụ các phân hệ.
- Phân tích thị trường giá thuê và khả năng chi trả của sinh viên.
- Hỗ trợ gợi ý và so sánh phòng trọ.
- Ứng dụng Machine Learning trong phân tích thị trường.
- Hỗ trợ khai thác thông tin thông qua trợ lý AI.
- Trực quan hóa kết quả trên cổng báo cáo Streamlit.

Hệ thống được phát triển theo hướng hỗ trợ phân tích và ra quyết định, không thực hiện giao dịch thuê phòng trực tiếp.

## 3. Thành viên và phân công nhiệm vụ

| STT | Thành viên | Vai trò | Nhiệm vụ chính |
|---|---|---|---|
| 1 | Nguyễn Ngọc Hiếu | Data Engineering | Thu thập dữ liệu, xây dựng bot, ETL, chuẩn hóa, kiểm tra chất lượng và bàn giao dữ liệu |
| 2 | Trần Thị Minh Thư | Database & BI | Thiết kế PostgreSQL, triển khai Supabase, xây dựng Data Mart, Dashboard BI và kiểm thử dữ liệu |
| 3 | Hoàng Phương Thảo | AI & Machine Learning | Thuật toán gợi ý, dự đoán giá, phân cụm thị trường, phát hiện bất thường và trợ lý AI |
| 4 | Trịnh Khắc Hưng | Frontend & Integration | Xây dựng giao diện Streamlit, kết nối các phân hệ và tích hợp trải nghiệm người dùng |

## 4. Kiến trúc tổng thể hệ thống

Hệ thống được tổ chức thành các phân hệ độc lập, sử dụng dữ liệu chuẩn hóa và kết nối thông qua cơ sở dữ liệu, Data Mart và các thành phần tích hợp.

```mermaid
flowchart TD
    A[Phongtro123] --> D[Bot thu thập dữ liệu - TV1]
    B[MuaBan] --> D
    C[MixStay] --> D

    D --> E[ETL - Làm sạch - Chuẩn hóa]
    E --> F[CSV 36 cột và Manifest]

    F --> G[Python Importer - TV2]
    G --> H[(PostgreSQL / Supabase)]
    H --> I[Analytics Views và Data Mart]

    I --> J[Apache Superset - TV2]
    I --> K[AI và Machine Learning - TV3]
    I --> L[Thuật toán gợi ý - TV3]

    K --> M[Random Forest / K-Means / RAG]
    L --> N[Lọc / Tính điểm / Xếp hạng]

    J --> O[Cổng báo cáo Streamlit - TV4]
    M --> O
    N --> O
    I --> O

    F -. CSV fallback .-> O
    O --> P[Người dùng - Sinh viên]
```

Sơ đồ mô tả kiến trúc tích hợp mục tiêu. Giao diện có cơ chế sử dụng dữ liệu CSV dự phòng khi không kết nối được nguồn dữ liệu trực tuyến.

## 5. Công nghệ sử dụng

| Thành phần | Công nghệ |
|---|---|
| Ngôn ngữ lập trình | Python 3.12 |
| Thu thập dữ liệu | Python, Playwright, HTML Parsing |
| Xử lý dữ liệu | ETL, CSV, JSON |
| Cơ sở dữ liệu | PostgreSQL 16, Supabase |
| Truy vấn và phân tích | SQL, Analytics Views, Data Mart |
| Business Intelligence | Apache Superset 6.1.0 |
| Machine Learning | Scikit-learn, RandomForestRegressor, K-Means |
| Trợ lý AI | Grounded RAG, Google Gemini API |
| Giao diện | Streamlit |
| Triển khai | Docker, Docker Compose, Bash |
| Quản lý mã nguồn | Git, GitHub |

## 6. Dữ liệu của hệ thống

### 6.1. Nguồn dữ liệu

Dữ liệu được thu thập từ các nền tảng đăng tin phòng trọ:

- Phongtro123.
- MuaBan.
- MixStay.

Phạm vi khảo sát tập trung tại ba quận Thanh Xuân, Đống Đa và Cầu Giấy, Hà Nội.

Đơn vị quan sát là tin đăng phòng trọ, không phải số lượng phòng thực tế đang còn trống.

### 6.2. Kết quả thu thập và chuẩn hóa

| Chỉ tiêu | Kết quả |
|---|---:|
| Số tin trước khi lọc | 689 |
| Số tin trong tập dữ liệu sạch | 672 |
| Số trường dữ liệu chuẩn | 36 |
| Số khu vực khảo sát | 3 |
| Số nguồn dữ liệu | 3 |

**Phân bố theo khu vực:**

| Khu vực | Số tin |
|---|---:|
| Cầu Giấy | 233 |
| Đống Đa | 229 |
| Thanh Xuân | 210 |
| **Tổng cộng** | **672** |

**Phân bố theo nguồn:**

| Nguồn | Số tin |
|---|---:|
| Phongtro123 | 542 |
| MuaBan | 74 |
| MixStay | 56 |
| **Tổng cộng** | **672** |

### 6.3. Phiên bản dữ liệu

- Phiên bản bàn giao TV1: `v20261129_1139`.
- Phiên bản nhập BI: `v20261129_1139_bi_fix01`.
- Phiên bản hợp đồng dữ liệu: `1.0.0-draft.1`.

Phiên bản BI giữ nguyên số lượng bản ghi và chuẩn hóa một giá trị diện tích không hợp lệ thành giá trị thiếu, thay vì tự tạo giá trị thay thế.

### 6.4. Các nhóm thuộc tính chính

| Nhóm thuộc tính | Ví dụ |
|---|---|
| Định danh | listing_id, public_code, source_name |
| Nội dung | title, description_clean, room_type |
| Giá thuê | rent_vnd_month, price_basis |
| Diện tích | area_m2 |
| Chi phí | deposit_vnd, deposit_months, fees_json |
| Tiện ích | amenities_json |
| Vị trí | district, ward, latitude, longitude |
| Chất lượng | geo_confidence, quality_flags_json, duplicate_status |
| Thời gian | posted_at, collected_at, expires_on |

## 7. Các phân hệ chức năng

### 7.1. Phân hệ thu thập và xử lý dữ liệu – TV1

Phân hệ chịu trách nhiệm tạo nguồn dữ liệu đầu vào cho toàn bộ hệ thống.

Quy trình xử lý:

1. Thu thập thông tin từ các nguồn phòng trọ.
2. Trích xuất các trường dữ liệu cần thiết.
3. Chuẩn hóa giá thuê, diện tích, địa chỉ và tiện ích.
4. Loại bỏ tin không thuộc phạm vi khảo sát.
5. Phát hiện bản ghi trùng lặp.
6. Kiểm tra chất lượng và đối soát danh mục tham chiếu.
7. Xuất dữ liệu CSV và Manifest phục vụ bàn giao.

Các tệp đầu ra chính:

- `listings.csv`: tập dữ liệu sạch.
- `listings_all.csv`: tập dữ liệu trước bước lựa chọn cuối cùng.
- `records_to_review.csv`: các bản ghi cần kiểm tra.
- `manifest.json`: thông tin phiên bản, số lượng và checksum dữ liệu.

Tài liệu chi tiết:

- [README Bot thu thập dữ liệu](src/backend/bot/README.md)
- [Tài liệu bàn giao TV1](docs/ban_giao_tv1/README.md)

### 7.2. Phân hệ cơ sở dữ liệu và BI – TV2

Phân hệ xây dựng cơ sở dữ liệu tập trung bằng PostgreSQL trên nền tảng Supabase, phục vụ khai thác dữ liệu cho các thành viên trong nhóm.

Các chức năng chính:

- Thiết kế cơ sở dữ liệu và ràng buộc toàn vẹn.
- Kiểm tra dữ liệu đầu vào theo hợp đồng 36 trường.
- Nhập dữ liệu theo từng batch.
- Theo dõi lịch sử nhập và lỗi dữ liệu.
- Xây dựng Analytics Views và Data Mart.
- Phân quyền truy cập dữ liệu.
- Xây dựng Dashboard Apache Superset.
- Tích hợp Dashboard vào giao diện Streamlit.

#### Kiến trúc cơ sở dữ liệu

| Schema | Chức năng |
|---|---|
| raw | Lưu trữ dữ liệu đầu vào |
| core | Lưu trữ dữ liệu nghiệp vụ chuẩn hóa |
| audit | Theo dõi batch nhập liệu và lỗi |
| analytics | Cung cấp dữ liệu phục vụ phân tích |

#### Data Mart

| Data Mart | Mục đích |
|---|---|
| mart_listings | Cung cấp dữ liệu chi tiết phòng trọ |
| mart_market_summary | Tổng hợp thị trường giá thuê |
| mart_affordability | Phân tích khả năng chi trả |
| mart_data_quality | Tổng hợp chất lượng dữ liệu |
| mart_affordability_by_district | Phân tích khả năng chi trả theo khu vực |
| mart_data_quality_by_source | Phân tích chất lượng theo nguồn |

Bốn Data Mart đầu tiên phục vụ tích hợp chính với giao diện. Hai Data Mart bổ sung hỗ trợ phân tích chi tiết theo khu vực và nguồn dữ liệu.

#### Hệ thống Dashboard BI

Hệ thống gồm 3 Dashboard với tổng cộng 30 biểu đồ.

**Dashboard 1 – Phân tích thị trường giá thuê**

- Tổng số tin thuê theo phòng.
- Số tin có giá hợp lệ.
- Giá thuê trung vị.
- Phân vị giá P25 và P75.
- Giá thuê trên mỗi mét vuông.
- So sánh giá thuê giữa các khu vực.

**Dashboard 2 – Phân tích khả năng chi trả**

- Số tin đáp ứng từng mức ngân sách.
- Tỷ lệ đáp ứng ngân sách 2, 3, 4 và 5 triệu đồng.
- Khả năng chi trả theo khu vực.
- Mức độ đầy đủ của thông tin giá thuê.

**Dashboard 3 – Phân tích chất lượng dữ liệu**

- Kết quả nhập dữ liệu.
- Tỷ lệ thiếu thông tin.
- Bản ghi nghi ngờ trùng lặp.
- Độ chính xác vị trí.
- Độ mới dữ liệu.
- Lịch sử nhập dữ liệu theo batch.

Tài liệu chi tiết:

- [README phân hệ BI](src/backend/bi/README.md)
- [README cơ sở dữ liệu](src/database/README.md)
- [Tài liệu thiết kế và kiểm thử BI](docs/bi/)

### 7.3. Phân hệ AI và Machine Learning – TV3

Phân hệ khai thác dữ liệu phòng trọ để hỗ trợ phân tích thị trường và đưa ra thông tin tham khảo cho người dùng.

#### Thuật toán gợi ý phòng trọ

Quy trình gồm:

1. Tiếp nhận nhu cầu của người dùng.
2. Lọc theo các điều kiện bắt buộc.
3. Tính điểm phù hợp theo các tiêu chí.
4. Xếp hạng các lựa chọn.
5. Giải thích kết quả gợi ý.

Các thành phần mã nguồn:

| Tệp | Chức năng |
|---|---|
| engine.py | Điều phối quy trình gợi ý |
| filters.py | Lọc dữ liệu |
| scoring.py | Tính điểm |
| ranker.py | Xếp hạng |
| explainer.py | Giải thích kết quả |

#### Phân tích thị trường bằng Machine Learning

- Random Forest: hỗ trợ ước lượng giá thuê.
- K-Means: hỗ trợ phân nhóm các tin đăng theo đặc điểm.
- Phát hiện bất thường trong dữ liệu thị trường.
- Phân tích mức độ ảnh hưởng của các thuộc tính.
- Đánh giá mô hình thông qua MAE, RMSE và R².

#### Trợ lý AI

Phân hệ sử dụng Grounded RAG kết hợp Google Gemini API nhằm hỗ trợ hỏi đáp và khai thác thông tin dựa trên dữ liệu phòng trọ.

Các câu hỏi tham khảo:

- Ngân sách 3 triệu đồng có thể tìm phòng tại khu vực nào?
- Giá thuê phòng tại Cầu Giấy có đặc điểm gì?
- Những yếu tố nào ảnh hưởng đến giá thuê?
- Cần lưu ý gì khi dữ liệu thiếu thông tin tiền cọc?

Kết quả AI mang tính hỗ trợ tham khảo, không thay thế việc xác minh thông tin thực tế.

Mã nguồn:

- [AI và Machine Learning](src/backend/ai/)
- [Thuật toán gợi ý](src/backend/recommender/)

### 7.4. Phân hệ giao diện và tích hợp – TV4

Giao diện được xây dựng bằng Streamlit, đóng vai trò cổng tích hợp các kết quả của toàn bộ hệ thống.

Các nhóm chức năng:

- Hiển thị Dashboard BI.
- Phân tích thị trường bằng AI và Machine Learning.
- Khai thác dữ liệu phòng trọ.
- Hỏi đáp với trợ lý AI.

Mã nguồn cũng cung cấp các thành phần tìm kiếm, hiển thị kết quả, so sánh và bản đồ phục vụ trải nghiệm người dùng.

Giao diện sử dụng SupabaseProvider để kết nối Data Mart và hỗ trợ CSV fallback khi nguồn trực tuyến không khả dụng.

Hệ thống hoạt động theo mô hình chỉ đọc, không cung cấp chức năng tạo, sửa hoặc xóa tin đăng phòng trọ.

Tài liệu chi tiết: [README phân hệ Streamlit](src/frontend/README.md).

## 8. Cấu trúc thư mục dự án

```text
nhom11-65httt/
├── README.md
├── config/
├── data/
│   ├── reference/
│   └── releases/
├── docs/
│   ├── ban_giao_tv1/
│   └── bi/
├── evaluation/
├── fixtures/
├── tests/
└── src/
    ├── backend/
    │   ├── bot/
    │   │   ├── mixstay.py
    │   │   ├── muaban.py
    │   │   ├── phongtro123.py
    │   │   ├── pipeline.py
    │   │   ├── deduplicator.py
    │   │   └── evaluate.py
    │   ├── bi/
    │   │   ├── importer/
    │   │   ├── superset/
    │   │   ├── tests/
    │   │   ├── cloud_database.py
    │   │   ├── docker-compose.cloud.yml
    │   │   └── setup_bi_cloud.sh
    │   ├── ai/
    │   │   ├── price_model.py
    │   │   ├── clustering.py
    │   │   ├── anomaly.py
    │   │   ├── market_analytics.py
    │   │   ├── rag_chatbot.py
    │   │   └── report_generator.py
    │   └── recommender/
    │       ├── engine.py
    │       ├── filters.py
    │       ├── scoring.py
    │       ├── ranker.py
    │       └── explainer.py
    ├── database/
    │   ├── migrations/
    │   ├── views/
    │   ├── data_mart/
    │   ├── supabase/
    │   └── validation/
    └── frontend/
        ├── app.py
        ├── config.py
        ├── state.py
        ├── providers/
        ├── ui/
        ├── fixtures/
        ├── tests/
        └── requirements.txt
```

## 9. Hướng dẫn cài đặt và triển khai

### 9.1. Yêu cầu môi trường

- Git.
- Python 3.12.
- Docker Desktop.
- Docker Compose.
- Git Bash đối với Windows.
- Kết nối Internet.
- Thông tin kết nối Supabase được cấp quyền.
- Gemini API Key nếu sử dụng chức năng hỏi đáp AI.

### 9.2. Clone repository

```bash
git clone -b nhom11-65httt https://github.com/HieuNguyen243/project-htkdtm.git

cd project-htkdtm/nhom11-65httt
```

Các lệnh bên dưới sử dụng Git Bash trên Windows.

### 9.3. Cài đặt môi trường Python

Từ thư mục `nhom11-65httt`:

```bash
py -3.12 -m venv .venv

source .venv/Scripts/activate

python -m pip install --upgrade pip

python -m pip install -r src/frontend/requirements.txt

python -m pip install -r src/backend/ai/requirements.txt

python -m pip install -r src/backend/bi/requirements.txt

python -m pip check
```

Nếu cần chạy lại phân hệ thu thập dữ liệu:

```bash
python -m pip install -r src/backend/bot/requirements.txt
```

Tham khảo README của phân hệ Bot để biết yêu cầu và giới hạn của từng nguồn.

### 9.4. Cấu hình Supabase và Superset

Di chuyển đến thư mục BI:

```bash
cd src/backend/bi
```

Tạo các tệp cấu hình từ mẫu nếu chưa tồn tại:

```bash
test -f .env || cp .env.example .env

test -f .env.reader || cp .env.reader.example .env.reader

test -f .env.api || cp .env.api.example .env.api
```

Cấu hình kết nối cơ sở dữ liệu chỉ đọc trong `.env.reader`:

```dotenv
DATA_SOURCE=supabase
BI_DB_HOST=<supabase-session-pooler-host>
BI_DB_PORT=5432
BI_DB_NAME=postgres
BI_DB_USER=<reader-username>
BI_DB_PASSWORD=<reader-password>
BI_DB_SSLMODE=require
```

Cấu hình các mật khẩu Superset trong `.env` theo tệp mẫu.

Tạo Secret Key ngẫu nhiên:

```bash
py -3.12 -c "import secrets; print(secrets.token_hex(48))"
```

Thông tin kết nối thật được cung cấp riêng cho thành viên có quyền truy cập.

Không đưa mật khẩu, Secret Key, Gemini API Key hoặc khóa quản trị Supabase lên GitHub.

### 9.5. Triển khai Dashboard BI

Mở Docker Desktop và kiểm tra Docker:

```bash
docker info
```

Đối với lần triển khai đầu tiên, từ thư mục `src/backend/bi`:

```bash
bash setup_bi_cloud.sh
```

Script thực hiện kiểm tra kết nối dữ liệu, triển khai Superset, khởi tạo tài khoản quản trị và xây dựng Dashboard.

Đối với môi trường đã được khởi tạo:

```bash
docker compose -p phongtro-bi -f docker-compose.cloud.yml up -d
```

Kiểm tra trạng thái:

```bash
docker compose -p phongtro-bi -f docker-compose.cloud.yml ps

curl http://localhost:8089/health
```

Truy cập Apache Superset tại:

http://localhost:8089

Dữ liệu phòng trọ được sử dụng từ Supabase. Thành viên không cần nhập lại toàn bộ dữ liệu vào PostgreSQL local để chạy Dashboard cloud.

PostgreSQL phục vụ metadata của Superset vẫn được duy trì trong Docker.

### 9.6. Cấu hình giao diện Streamlit

Từ thư mục `src/backend/bi`, quay về thư mục `nhom11-65httt`:

```bash
cd ../../..
```

Tạo file `src/frontend/.env` và cấu hình:

```dotenv
SUPABASE_URL=<supabase-project-url>
SUPABASE_ANON_KEY=<authorized-api-key>
SUPERSET_URL=http://localhost:8089
GEMINI_API_KEY=<your-gemini-api-key>
```

Chỉ sử dụng khóa API được cấp quyền phù hợp. Không sử dụng khóa `service_role` trong giao diện.

### 9.7. Khởi động giao diện web

Từ thư mục `nhom11-65httt`, với môi trường Python đã được kích hoạt:

```bash
cd src/frontend
```

```bash
python -c "from dotenv import load_dotenv; load_dotenv('.env'); from streamlit.web import cli; import sys; sys.argv=['streamlit','run','app.py','--server.port','8501']; cli.main()"
```

Truy cập:

http://localhost:8501

Nếu nhóm đã tích hợp các script khởi động chung `setup.sh` và `run_app.sh`, có thể chạy từ thư mục `nhom11-65httt`:

```bash
bash setup.sh
bash run_app.sh
```

Trong đó:

- `setup.sh`: cài đặt môi trường và thư viện.
- `run_app.sh`: khởi động giao diện web.

Script cài đặt chỉ cần thực hiện khi thiết lập môi trường lần đầu hoặc khi có thay đổi thư viện.

### 9.8. Địa chỉ các dịch vụ

| Dịch vụ | Địa chỉ |
|---|---|
| Giao diện Streamlit | http://localhost:8501 |
| Apache Superset | http://localhost:8089 |
| Dashboard giá thuê | http://localhost:8089/superset/dashboard/phongtro-market/ |
| Dashboard khả năng chi trả | http://localhost:8089/superset/dashboard/phongtro-affordability/ |
| Dashboard chất lượng dữ liệu | http://localhost:8089/superset/dashboard/phongtro-quality/ |

Các địa chỉ localhost chỉ hoạt động trên máy đang chạy hệ thống.

## 10. Hướng dẫn sử dụng sản phẩm

### 10.1. Phân tích thị trường bằng BI

1. Mở giao diện Streamlit.
2. Chọn mục báo cáo BI.
3. Chọn Dashboard cần phân tích.
4. Sử dụng bộ lọc khu vực, nguồn hoặc loại phòng.
5. Quan sát các chỉ số và biểu đồ.

### 10.2. Phân tích bằng AI và Machine Learning

1. Mở chức năng phân tích thị trường AI.
2. Quan sát các chỉ số đánh giá mô hình được cung cấp.
3. Khai thác kết quả phân cụm thị trường.
4. Sử dụng chức năng ước lượng giá theo các thuộc tính đầu vào.

### 10.3. Khai thác dữ liệu phòng trọ

Người dùng có thể khai thác danh sách tin đăng, xem thông tin giá thuê, diện tích, khu vực, tiện ích và các thuộc tính chất lượng dữ liệu thông qua giao diện.

### 10.4. Hỏi đáp với trợ lý AI

Nhập câu hỏi liên quan đến thị trường phòng trọ, ngân sách hoặc khu vực khảo sát để khai thác thông tin hỗ trợ ra quyết định.

Chức năng yêu cầu cấu hình Gemini API hợp lệ.

## 11. Kết quả phân tích dữ liệu

Các kết quả dưới đây được ghi nhận trên phiên bản dữ liệu BI `v20261129_1139_bi_fix01`.

### 11.1. Thị trường giá thuê

| Chỉ số | Kết quả |
|---|---:|
| Tổng số tin đăng | 672 |
| Tin thuê theo phòng | 650 |
| Tin thuê theo người | 22 |
| Tin thuê theo phòng có giá hợp lệ | 650 |
| Giá thuê phòng trung vị | 3.800.000 VNĐ/tháng |
| Phân vị giá P25 | 2.800.000 VNĐ/tháng |
| Phân vị giá P75 | 4.800.000 VNĐ/tháng |

Kết quả cho thấy mức giá thuê trung vị trong tập dữ liệu khảo sát là 3,8 triệu đồng/tháng đối với các tin có đơn vị giá theo phòng.

### 11.2. Khả năng chi trả

| Ngân sách tối đa | Số tin đáp ứng | Tỷ lệ |
|---|---:|---:|
| 2.000.000 VNĐ | 66 | 10,15% |
| 3.000.000 VNĐ | 217 | 33,38% |
| 4.000.000 VNĐ | 371 | 57,08% |
| 5.000.000 VNĐ | 536 | 82,46% |

Tỷ lệ được tính trên 650 tin thuê theo phòng có giá hợp lệ.

Chỉ khoảng một phần ba số tin trong tập khảo sát đáp ứng ngân sách thuê phòng tối đa 3 triệu đồng/tháng.

### 11.3. Chất lượng dữ liệu

| Chỉ số | Số lượng |
|---|---:|
| Bản ghi nhập thành công | 672 |
| Bản ghi bị từ chối | 0 |
| Thiếu thông tin tiền cọc | 637 |
| Thiếu thông tin chi phí | 340 |
| Thiếu thông tin phường | 80 |
| Thiếu thời gian đăng tin | 56 |
| Thiếu diện tích | 1 |
| Vị trí có độ chính xác cấp khu vực | 672 |

Việc nhập thành công dữ liệu không đồng nghĩa với việc toàn bộ thông tin của các tin đăng đều đầy đủ hoặc đã được xác minh ngoài thực tế.

## 12. Kiểm thử hệ thống

### 12.1. Kiểm thử Data Engineering

- Kiểm tra cấu trúc dữ liệu.
- Kiểm tra chuẩn hóa thuộc tính.
- Kiểm tra xử lý bản ghi trùng lặp.
- Đối soát danh mục tham chiếu.
- Kiểm tra Manifest và checksum.

### 12.2. Kiểm thử cơ sở dữ liệu và BI

Từ thư mục `src/backend/bi`, sau khi cấu hình thông tin kết nối:

```bash
python tests/test_cloud_marts.py
```

Kiểm tra API Data Mart nếu đã được cấp quyền:

```bash
python tests/test_supabase_api.py
```

Kết quả kiểm thử đã ghi nhận:

| Nội dung | Kết quả |
|---|---|
| Nhập dữ liệu thực tế | 672/672 bản ghi |
| Kiểm thử Cloud Data Mart | 8/8 PASS |
| Kiểm thử REST API Data Mart | 6/6 thành công |
| Kiểm tra quyền đọc cơ sở dữ liệu | Đã kiểm tra |
| Đối chiếu KPI bằng SQL | Đã thực hiện |
| Nhúng Dashboard vào Streamlit | Đã kiểm tra Dashboard giá thuê trên máy phát triển |

### 12.3. Kiểm thử AI và giao diện

Các nội dung cần kiểm tra:

- Khả năng nạp dữ liệu thực tế.
- Kết quả lọc và xếp hạng phòng trọ.
- Kết quả ước lượng giá.
- Chỉ số đánh giá mô hình Machine Learning.
- Chức năng hỏi đáp AI.
- Kết nối Supabase.
- Cơ chế CSV fallback.
- Hiển thị Dashboard.
- Luồng tương tác trên giao diện.

Mã nguồn kiểm thử giao diện được lưu tại:

[src/frontend/tests/](src/frontend/tests/)

Kết quả đánh giá mô hình AI và kiểm thử tích hợp toàn bộ hệ thống cần được đối chiếu với báo cáo thực tế của thành viên phụ trách.

## 13. Minh chứng sản phẩm

Các nội dung minh chứng cần được cập nhật bằng ảnh chụp từ phiên bản tích hợp cuối cùng:

- Giao diện trang chủ Streamlit.
- Dashboard phân tích thị trường giá thuê.
- Dashboard phân tích khả năng chi trả.
- Dashboard phân tích chất lượng dữ liệu.
- Giao diện phân tích Machine Learning.
- Giao diện khai thác dữ liệu phòng trọ.
- Giao diện hỏi đáp AI.
- Kết quả kiểm thử và lịch sử phát triển trên GitHub.

<!--
Sau khi có ảnh chụp thực tế, lưu vào docs/screenshots/
và bổ sung các liên kết ảnh tương ứng.

Ví dụ:
![Trang chủ](docs/screenshots/01-home.png)
![Dashboard giá thuê](docs/screenshots/02-bi-market.png)
-->

## 14. Quản lý mã nguồn và tiến độ phát triển

Nhóm sử dụng GitHub để quản lý mã nguồn, tài liệu và tiến độ thực hiện dự án.

Nhánh tích hợp chính:

`nhom11-65httt`

Quy trình phát triển:

```mermaid
flowchart LR
    A[Repository Fork] --> B[Nhánh nhóm]
    B --> C[Nhánh phát triển cá nhân]
    C --> D[Phát triển và kiểm thử]
    D --> E[Commit và Push]
    E --> F[Pull Request]
    F --> G[Review và Merge]
    G --> B
```

Các giai đoạn thực hiện:

| Giai đoạn | Nội dung |
|---|---|
| 1 | Xây dựng đề cương và phân công nhiệm vụ |
| 2 | Khởi tạo cấu trúc mã nguồn |
| 3 | Thu thập và chuẩn hóa dữ liệu |
| 4 | Xây dựng cơ sở dữ liệu và BI |
| 5 | Phát triển thuật toán và mô hình AI |
| 6 | Phát triển giao diện |
| 7 | Tích hợp các phân hệ |
| 8 | Kiểm thử, sửa lỗi và hoàn thiện tài liệu |

Repository:

https://github.com/HieuNguyen243/project-htkdtm

Nhánh dự án:

https://github.com/HieuNguyen243/project-htkdtm/tree/nhom11-65httt/nhom11-65httt

## 15. Bảo mật và quyền sử dụng dữ liệu

- Không lưu mật khẩu hoặc API Key thật trong mã nguồn.
- Sử dụng tệp `.env` để quản lý cấu hình môi trường.
- Chỉ đưa các tệp cấu hình mẫu không chứa thông tin bí mật lên GitHub.
- Phân quyền tài khoản nhập liệu và tài khoản đọc dữ liệu.
- Không cung cấp quyền quản trị cơ sở dữ liệu cho giao diện.
- Không sử dụng khóa Supabase `service_role` ở phía người dùng.
- Giới hạn nguồn được phép nhúng Dashboard Superset.
- Không sử dụng dữ liệu thu thập để khẳng định tình trạng phòng còn trống.
- Xác nhận quyền sử dụng và chia sẻ dữ liệu với các nguồn trước khi công bố rộng rãi.

Dữ liệu hiện phục vụ mục đích nghiên cứu và học tập. Quyền chia sẻ rộng rãi vẫn cần được xác nhận theo tài liệu bàn giao TV1.

## 16. Hạn chế của hệ thống

- Phạm vi dữ liệu mới tập trung tại ba quận của Hà Nội.
- Dữ liệu chưa đại diện cho toàn bộ thị trường phòng trọ.
- Nhiều tin đăng thiếu thông tin tiền cọc, chi phí và tiện ích.
- Tọa độ chủ yếu có độ chính xác ở cấp khu vực.
- Chưa xác minh tình trạng phòng trống theo thời gian thực.
- Kết quả Machine Learning phụ thuộc vào chất lượng và quy mô dữ liệu.
- Chức năng hỏi đáp AI phụ thuộc vào kết nối và hạn mức Gemini API.
- Hệ thống hiện tập trung vào phân tích và hỗ trợ ra quyết định, chưa hỗ trợ giao dịch thuê phòng.

## 17. Hướng phát triển

- Mở rộng phạm vi thu thập sang các khu vực khác.
- Cập nhật dữ liệu định kỳ.
- Nâng cao chất lượng thông tin vị trí và tiện ích.
- Cải thiện thuật toán gợi ý theo nhu cầu cá nhân.
- Đánh giá và tối ưu các mô hình Machine Learning.
- Nâng cao khả năng giải thích kết quả AI.
- Hoàn thiện kiểm thử tự động và quy trình triển khai.
- Triển khai hệ thống trên môi trường máy chủ phù hợp sau khi đáp ứng các yêu cầu bảo mật và quyền sử dụng dữ liệu.

## 18. Tài liệu tham khảo

- PostgreSQL: https://www.postgresql.org/docs/
- Supabase: https://supabase.com/docs
- Apache Superset: https://superset.apache.org/docs/
- Streamlit: https://docs.streamlit.io/
- Scikit-learn: https://scikit-learn.org/
- Google Gemini API: https://ai.google.dev/gemini-api/docs
- Playwright: https://playwright.dev/python/
- Docker: https://docs.docker.com/
- GitHub: https://docs.github.com/

## 19. Tài liệu nội bộ dự án

| Tài liệu | Liên kết |
|---|---|
| Bàn giao dữ liệu TV1 | [Xem tài liệu](docs/ban_giao_tv1/README.md) |
| Bot thu thập dữ liệu | [Xem README](src/backend/bot/README.md) |
| Cơ sở dữ liệu | [Xem README](src/database/README.md) |
| Phân hệ BI | [Xem README](src/backend/bi/README.md) |
| Tài liệu thiết kế BI | [Xem tài liệu](docs/bi/) |
| AI và Machine Learning | [Xem mã nguồn](src/backend/ai/) |
| Thuật toán gợi ý | [Xem mã nguồn](src/backend/recommender/) |
| Giao diện Streamlit | [Xem README](src/frontend/README.md) |

---

**Nhóm 11 – 65HTTT | Khoa Công nghệ thông tin | Trường Đại học Thủy Lợi**

Dự án được thực hiện trong khuôn khổ học phần Hệ thống Kinh doanh thông minh.
