# Dùng chung tài khoản admin Supabase

Theo lựa chọn của chủ dự án, migration, importer, backend và kết nối database của
Superset đều dùng tài khoản `postgres`, không tạo role importer/reader riêng.
Cấu hình này thay thế hướng dẫn chia role trước đó trong chat và các tài liệu giao việc cũ.

Điền file `nhom11-65httt/src/.env` đã tạo:

```dotenv
BI_ENV=cloud_admin
DB_HOST=<host-tu-Connect-Session-pooler>
DB_PORT=5432
DB_NAME=postgres
DB_USER=postgres.<project-ref>
DB_PASSWORD='<mat-khau-database-cua-project>'
DB_SSLMODE=require
```

Trong Supabase mở project → Connect → Session pooler, sao chép host/port/username.
DB_PASSWORD là mật khẩu database khi tạo project; không phải API key.
Với direct connection, lấy đúng bộ thông tin Connect và dùng username `postgres`
không có phần `.project-ref`. Mật khẩu trong biến DB_PASSWORD giữ nguyên, không URL-encode.

File mẫu: `src/.env.example`. Không cần điền thêm `.env.cloud`, `.env.cloud.admin`
hay `.env.reader` khi dùng file trung tâm. Thứ tự ưu tiên cấu hình là biến môi trường
của tiến trình, rồi `src/.env`, rồi file cấu hình cũ (nếu còn dùng).

Chạy từ thư mục `nhom11-65httt`:

```powershell
$env:PYTHONPATH = (Resolve-Path src/backend).Path
$env:BI_ENV = 'cloud_admin'
python -m bi.importer.check_cloud_connection
```

Thành công sẽ hiện database, username và `read_only=off`, không in mật khẩu.
Lệnh chỉ kiểm tra kết nối, không sửa dữ liệu. Các role cũ nếu đã tồn tại không cần xóa.

Triển khai view:

```powershell
python -m bi.importer.deploy_cloud_views
```

Hoặc chạy `src/database/supabase/010_deploy_superset_views.sql` trong SQL Editor bằng
`postgres`. Bundle không yêu cầu role tùy chỉnh, không tạo mật khẩu hoặc công bố batch.

Trong Superset, các trường kết nối PostgreSQL dùng cùng host, port, database, username,
password ở trên. Builder `--mode cloud --batch-history --bootstrap` tự đọc `src/.env`
khi tạo kết nối mới. Nếu kết nối Superset đã tồn tại, cập nhật credentials của kết nối
đó trong Superset để chuyển sang admin; builder không ghi đè credentials đang lưu.

Nếu thành viên thao tác bằng Dashboard Supabase, mời tài khoản của họ vào Team với
quyền Administrator. Nếu họ dùng Python, DBeaver hoặc Superset thì dùng kết nối PostgreSQL
ở trên. Quyền PostgreSQL và quyền thành viên Dashboard là hai thiết lập riêng.

Kết nối backend đã bỏ tùy chọn ép transaction read-only. Role admin có thể truy cập
bảng gốc ngoài các view; view báo cáo vẫn chỉ trả các đợt đã công bố theo quy tắc dữ liệu.
RLS không cần tắt để dùng `postgres`. Thông tin kết nối đặt ở máy chủ chạy dịch vụ;
Superset guest token tiếp tục giới hạn đợt cho người xem dashboard nhúng.
