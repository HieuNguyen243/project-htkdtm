# Hệ thống phân tích thị trường phòng trọ Hà Nội

Dự án của **Nhóm 11 – 65HTTT**, Trường Đại học Thủy Lợi, học phần **Hệ thống Kinh doanh thông minh**. Giảng viên hướng dẫn: **ThS. Đỗ Oanh Cường**.

Hệ thống thu thập, chuẩn hóa và phân tích tin phòng trọ tại **Thanh Xuân, Đống Đa và Cầu Giấy**, hỗ trợ sinh viên tham khảo giá thuê và khả năng chi trả.

**Công nghệ:** Python 3.12, Streamlit, PostgreSQL/Supabase, Apache Superset 6.1.0, Gemini API, ChromaDB và Sentence Transformers.

## Chức năng chính

- Dashboard Superset gồm **3 tab, 30 biểu đồ/bảng** về giá thuê, khả năng chi trả và chất lượng dữ liệu.
- Tra cứu dữ liệu gốc theo đợt: lọc, phân trang, xem chi tiết và xuất CSV/JSON.
- Tạo nhận định thị trường bằng Gemini từ KPI và bộ lọc được chọn.
- Chatbot truy xuất CSV của hai đợt bằng ChromaDB và sinh câu trả lời có dẫn chứng.
- Bot thu thập, ETL, kiểm tra chất lượng và lưu snapshot dữ liệu.

## Dữ liệu hiện có

| Đợt | Tin chuẩn hóa | Quan sát gốc trong phạm vi |
| --- | ---: | ---: |
| Tháng 11/2026 | 672 | 698 |
| Tháng 12/2026 | 110 | 111 |

Hai đợt có **782 bản ghi chuẩn hóa**, được quản lý tại `data/batches/catalog.json`. Một tin có thể xuất hiện ở cả hai đợt. Dữ liệu là tin đăng khảo sát, chưa xác minh tình trạng phòng trống thực tế.

## Cấu trúc thư mục

```text
nhom11-65httt/
├── danhsachnhom.md    # Thành viên, phân công và hướng dẫn cài đặt chi tiết
├── data/             # Dữ liệu nguồn, catalog, manifest và các đợt dữ liệu
├── docs/             # Đề cương, báo cáo và tài liệu thiết kế
├── scripts/          # Nhập dữ liệu, kiểm tra portal và tạo chỉ mục chatbot
└── src/
    ├── backend/
    │   ├── bot/      # Thu thập và ETL
    │   ├── bi/       # PostgreSQL, importer và Superset
    │   └── ai/       # ChromaDB, embedding và Gemini
    ├── database/     # Migration và SQL view
    └── frontend/     # Giao diện Streamlit
```

## Cài đặt và chạy nhanh

Chuẩn bị **Python 3.12**, thông tin kết nối Supabase đã có dữ liệu công bố và máy chủ Superset đã cấu hình. Khi triển khai Superset cục bộ, cần Docker Desktop và Docker Compose. Gemini API Key dùng cho các chức năng sinh nội dung AI.

Chạy PowerShell từ thư mục gốc `project-htkdtm`:

```powershell
Set-Location nhom11-65httt
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r src/frontend/requirements.txt -r src/backend/bi/requirements.txt -r src/backend/bi/superset/requirements.txt
if (-not (Test-Path src/.env)) {
    Copy-Item src/.env.example src/.env
}
```

Điền cấu hình trong **`src/.env`**:

- `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_SSLMODE`: kết nối PostgreSQL qua Supabase Session pooler.
- `SUPERSET_URL`, `SUPERSET_USERNAME`, `SUPERSET_PASSWORD`: kết nối dashboard Superset.
- `GEMINI_API_KEY`, `GEMINI_MODEL`: cấu hình Gemini.

Sau đó tạo chỉ mục chatbot và chạy ứng dụng:

```powershell
python scripts/build_chatbot_index.py --download-model
python -m streamlit run src/frontend/app.py
```

Lần tạo chỉ mục đầu tiên cần Internet để tải mô hình embedding. Mở [Streamlit](http://localhost:8501); Superset cục bộ mặc định ở [cổng 8089](http://localhost:8089).

Portal mặc định dùng `PORTAL_DATA_SOURCE=database`. Để thử dữ liệu cục bộ, đặt `PORTAL_DATA_SOURCE=csv` rồi khởi động lại ứng dụng; dashboard vẫn cần Superset và CSDL. Giữ mật khẩu và API key trong cấu hình cục bộ, không đưa lên Git.

Hướng dẫn khởi tạo CSDL mới, triển khai Superset, cấu hình nhúng, chạy bot và xử lý lỗi nằm ở **[mục 4 của danhsachnhom.md](danhsachnhom.md#4-hướng-dẫn-cài-đặt-và-thực-thi-mã-nguồn)**.

## Kiểm thử

Từ thư mục nhóm, với môi trường Python đã kích hoạt:

```powershell
python scripts/import_real_batches.py --validate-only
python -m pytest src/frontend/checks src/backend/bi/checks -q
```

## Tài liệu

- [Thành viên, phân công và hướng dẫn thực thi](danhsachnhom.md).
- [Báo cáo đồ án](docs/bao_cao_do_an.md).
- [Cấu trúc mã nguồn hiện hành](docs/cau_truc_ma_nguon.md).
- [Hướng dẫn bot thu thập dữ liệu](src/backend/bot/README.md).
