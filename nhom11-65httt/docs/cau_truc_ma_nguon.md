# Cấu trúc mã nguồn sau khi thu gọn

Cập nhật ngày 14/12/2026. Website có ba luồng chính, với các điểm vào dưới đây.
Đường dẫn `providers/`, `ui/`, `components/` tính từ `src/frontend/`.

| Luồng | Module chính |
| --- | --- |
| Dữ liệu và KPI theo đợt | `frontend/app.py`, `providers/batch_provider.py`, `backend/bi/batch_repository.py`, `providers/market_report.py` |
| Biểu đồ Superset | `ui/bi_view.py`, `providers/superset_sync.py`, `components/superset_bridge/` |
| Chatbot CSV | `ui/rag_chat_view.py`, `providers/csv_chat_service.py`, `backend/ai/csv_vector_store.py`, `backend/ai/gemini_client.py` |

Các đường dẫn `frontend/`, `backend/` tính từ `src/`. Package nạp từng module khi
sử dụng. Encoder và ChromaDB được nạp khi chatbot truy xuất dữ liệu.

| Thư mục | Nội dung |
| --- | --- |
| `src/frontend` | Website, provider, giao diện và kiểm thử |
| `src/backend/ai` | Catalog CSV, chỉ mục ChromaDB và HTTP Gemini |
| `src/backend/bi` | Repository PostgreSQL, importer và builder Superset |
| `src/backend/bot` | Crawler, chuẩn hóa và kiểm thử thu thập |
| `src/database` | Migrations, view, bundle Supabase và đối soát SQL |
| `scripts` | Chuẩn bị/import đợt, tạo chỉ mục và kiểm tra portal |
| `data` | CSV nguồn, dữ liệu theo đợt và manifest |
| `docs` | Đề cương, phân công, hợp đồng dữ liệu và bàn giao |
| `.runtime` | Chỉ mục local, báo cáo phát sinh và bản sao trước dọn dẹp |

34 tệp của màn hình ML cũ, chatbot TF-IDF, mô phỏng theo kỳ, script triển khai mart,
SQL mart và kiểm thử JavaScript cũ đã được lưu trước khi gỡ khỏi thư mục phát triển.
Các kiểm thử Gemini, chọn đợt và nhúng còn phù hợp được chuyển sang module hiện hành.

Provider theo đợt hiện là `providers.batch_provider.BatchProvider`, hỗ trợ tạo từ
các bản ghi đã cung cấp qua `from_records(records)`. Hàm Gemini cho chatbot là
`ai.gemini_client.generate_with_gemini`. Nhận định tính KPI trực tiếp từ Supabase.
Bridge phụ trách nhúng dashboard, hiển thị trạng thái và làm mới guest token.

## Cài đặt và kiểm tra

Chạy từ thư mục `nhom11-65httt` bằng Python của môi trường dự án.

```powershell
python -m pip install -r src/frontend/requirements.txt
python -m streamlit run src/frontend/app.py
python -m pytest src/frontend/checks src/backend/bi/checks -q
```

Dependency chatbot được tập trung tại `src/backend/ai/requirements.txt`, được
requirements của frontend tham chiếu. Cấu hình dùng chung nằm trong `src/.env`.

Để kiểm tra Supabase chỉ đọc và encoder local thật sau khi đã tạo chỉ mục, chạy

```powershell
$env:RUN_SUPABASE_INTEGRATION='1'
$env:RUN_CHATBOT_LOCAL_INTEGRATION='1'
python -m pytest src/frontend/checks src/backend/bi/checks -q
```

Sau dọn dẹp, bộ kiểm thử trên đạt **93 passed**, gồm Supabase chỉ đọc, encoder
thật local, ChromaDB và các dịch vụ Gemini/Superset giả lập.
Xem [hướng dẫn chatbot](bi/chatbot_csv_chroma.md) và [bàn giao Superset](bi/ban_giao_superset.md).

## Bản lưu để đối chiếu

Bản sao local nằm tại `.runtime/cleanup-backups/before_source_cleanup_20261214.zip`.
ZIP chứa mã trước dọn dẹp và `BACKUP_MANIFEST.json` với SHA-256 từng tệp. Dữ liệu
CSV và cấu hình thật được giữ tại vị trí hiện tại trong dự án.

Giải nén vào một thư mục đối chiếu mới bằng lệnh

```powershell
Expand-Archive -LiteralPath .runtime/cleanup-backups/before_source_cleanup_20261214.zip -DestinationPath .runtime/restore-source
```

ZIP được Git bỏ qua và nằm trên máy thực hiện dọn dẹp. Tài liệu phân công và README
lịch sử có thể nhắc tới module cũ, dùng bản lưu để đối chiếu nội dung đó.
