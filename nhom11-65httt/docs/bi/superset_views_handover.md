# Bàn giao view Supabase cho thành viên Superset

Hướng dẫn triển khai đầy đủ nằm tại [bàn giao Superset và tích hợp website](ban_giao_superset.md),
gồm kết nối, tạo chart theo đợt, bật Embedded và nghiệm thu. Tài liệu này tập trung
vào hợp đồng SQL/view và các metric.

Đối chiếu tài liệu `giao_viec_superset_chi_so_bieu_do_va_tich_hop.md` ngày 13/12/2026.
Theo lựa chọn cập nhật của chủ dự án, các dịch vụ dùng chung tài khoản admin `postgres`
và cấu hình tại `src/.env`; không cần tạo `bi_importer` hoặc `bi_reader`.
Xem [cấu hình admin dùng chung](admin_connection.md).

**Đã nhập và công bố cả hai đợt trên Supabase thật ngày 14/12/2026.**
Số liệu, checksum và bằng chứng 60 truy vấn SQL: [bàn giao dữ liệu đã công bố](supabase_import_handover.md).

Phần SQL/view và truy vấn đối soát được trình bày bên dưới. Khung tạo dashboard
và cấp guest token đã có trong mã nguồn, thực hiện theo tài liệu triển khai ở trên.

## 1. Triển khai trên Supabase

Mở SQL Editor với tài khoản quản trị `postgres`, chạy **toàn bộ**:

[`src/database/supabase/010_deploy_superset_views.sql`](../../src/database/supabase/010_deploy_superset_views.sql).

Đây là bundle từ các file nguồn, có một transaction, chạy lại được và không xóa dữ liệu.
Nó yêu cầu đã có 4 bảng `audit.ingest_batch`, `audit.import_issue`, `core.listing`,
`core.listing_snapshot` và schema `analytics` như phần khởi tạo CSDL.
Áp dụng migrations 002/003/005 trước; không cần chạy `supabase/004_create_roles.sql`.

Bundle tự thêm metadata migration 006, tạo 6 view theo đúng thứ tự phụ thuộc,
dùng quyền admin hiện có. Nếu đã dùng bộ khởi tạo 00/01 trong chat, có thể chạy bundle này
trên cấu trúc đó. Không áp dụng lại file 01 cũ sau bundle mới vì định nghĩa cột đã mở rộng.
Các cột cũ được giữ nguyên tên, kiểu và thứ tự; các cột mới được nối ở cuối view.

View mặc định chỉ chứa **real + succeeded + published_at khác NULL + batch_no có giá trị + có tin sạch**.
P/A/Q còn lọc `record_status='accepted' AND is_representative=true`.
Bundle không tự công bố đợt hoặc tạo metadata giả. DB/ETL phải nhập raw/core, đối soát
checksum và metadata, rồi công bố. Nếu metadata chưa hoàn tất, view rỗng là dự kiến.

Hoặc dùng Python từ thư mục `nhom11-65httt` sau khi điền `src/.env`:

```powershell
$env:PYTHONPATH = (Resolve-Path src/backend).Path
$env:BI_ENV = 'cloud_admin'
python -m bi.importer.deploy_cloud_views
```

Xuất lại bundle khi chỉnh file SQL nguồn, không cần credentials:

```powershell
$env:PYTHONPATH = (Resolve-Path src/backend).Path
python -m bi.importer.deploy_cloud_views --write-sql src/database/supabase/010_deploy_superset_views.sql
```

Mặc định script chỉ triển khai bộ view theo batch. `--include-legacy` triển khai thêm
4 view current-listing cũ để tương thích hệ thống cũ; không dùng chúng cho bộ dashboard này.
View B hiện theo điều kiện công bố dữ liệu thật, không phục vụ nhật ký synthetic của demo local.

## 2. Thành viên Superset đăng ký đúng bốn dataset

Kết nối PostgreSQL đến Supabase bằng `postgres.<project-ref>` qua session pooler,
mật khẩu database của project, SSL `require`. Chọn schema `analytics`.
Nếu dataset đã đăng ký trước khi cập nhật SQL, làm mới metadata cột của dataset để
Superset nhận các cột nhãn, cỡ mẫu và thông tin đợt mới.

| Mã | View | Grain | Dashboard |
| --- | --- | --- | --- |
| P | `vw_batch_market_price` | Một listing trong một batch | Tab Giá thuê (D1) |
| A | `vw_batch_affordability` | Một listing trong một batch | Tab Khả năng chi trả (D2) |
| Q | `vw_batch_listing_quality` | Một listing trong một batch | Tab Chất lượng dữ liệu (D3) |
| B | `vw_import_batch_quality` | Một dòng nhật ký tổng hợp trong một batch | Tab Chất lượng dữ liệu (D3) |

Cả ba tab thuộc một dashboard `phongtro-market` và dùng chung một embedded UUID.
D1/D2/D3 là mã nhóm chart, chuyển góc phân tích ngay trong Superset.

Hai view hỗ trợ: `vw_available_batches` cấp danh sách đợt, `vw_listing_by_batch` là
nguồn dữ liệu sạch chung. Chúng không phải dataset bổ sung để dựng 30 chart.

P/A giữ các cơ sở giá để tái sử dụng; **mọi chart D1/D2 phải thêm SIMPLE/WHERE filter
`price_basis IN ['room']`**, kể cả Big Number, bảng và donut. D3 không lọc price_basis.
Mọi dataset giữ `data_origin='real'` và batch được backend cấp. Không nhập cứng một batch
vào định nghĩa chart dùng chung. Guest RLS phải có `batch_id = '<đợt được phép>'` cho cả B.
RLS của Superset là cấu hình riêng với RLS bảng PostgreSQL.

Native filters: `district`, `source_name`, `room_type` trên P/A/Q. Nhiều giá trị dùng IN;
giữa các filter dùng AND; loại trừ giữ NOT IN. B không có các chiều này và phải excluded
khỏi native filters, với caption `audit_scope_label` (toàn đợt).

Không join B vào P/A/Q, không join các batch vào nhau theo listing_id để tính tổng audit.
Không tạo bảng tổng hợp cố định theo quận rồi dùng cho filter tùy ý: các median/tỷ lệ phải
được tính sau WHERE trên dữ liệu từng tin để mẫu số vẫn đúng.

## 3. Các cột bổ sung có thể dùng trực tiếp

| Dataset | Cột | Cách dùng |
| --- | --- | --- |
| P | `price_range_label`, `price_range_order` | Nhãn tiếng Việt, sort theo order tăng dần; giữ mã `price_range` gốc |
| P | `valid_rent_per_m2` | SUM để hiển thị cỡ mẫu giá/m²; NULL diện tích không thành 0 |
| A | `affordable_3m_label`, `affordable_3m_order` | Donut dùng nhãn, lọc valid_price=1; giá 3 triệu thuộc Không quá 3 triệu |
| Q | `geo_confidence_label`, `geo_confidence_order` | Nhãn vị trí, gồm cả NULL/unknown = Chưa rõ |
| Q | `freshness_measured_at` | Mốc tính tuổi dữ liệu; cache D3.08 không quá 300 giây |
| B | `acceptance_ratio` | 0–1; format `.2%` |
| B | `acceptance_rate` | Giữ cột cũ 0–100; chỉ thêm dấu %, không nhân 100 lần nữa |
| B | `audit_scope`, `audit_scope_label` | Giải thích phạm vi toàn đợt |
| P/A/Q/B | `batch_no`, `batch_label`, `published_at` | Caption động theo đợt; không nhập cứng nhãn tháng |
| P/A/Q | `publication_from`, `publication_through` | Khoảng ngày đăng nếu được xác minh; đợt 1 có thể NULL |

Nhãn không thay giá trị native filter: filter quận/nguồn/loại phòng vẫn dùng cột mã gốc.
Giữ các cột mã `price_range`, `affordable_3m`, `geo_confidence` để tương thích builder hiện có.

## 4. Metric dùng cho 30 thành phần

Các biểu thức là SQL aggregate trong Superset. Chúng không phải cột được tổng hợp sẵn.
`COUNT(DISTINCT listing_id)` phải giữ nguyên trên anchor chart D1.01/D2.01/D3.01.
Percentile bỏ qua NULL; không lấy median giá chia median diện tích.

| Metric | SQL | Format |
| --- | --- | --- |
| `listing_count` | `COUNT(DISTINCT listing_id)` | `,.0f` |
| `valid_price_count` | `SUM(valid_price)` | `,.0f` |
| `median_rent` | `PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY rent_vnd_month)` | `,.0f` VND/phòng/tháng |
| `p25_rent` | `PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY rent_vnd_month)` | `,.0f` |
| `p75_rent` | `PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY rent_vnd_month)` | `,.0f` |
| `median_rent_per_m2` | `PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY rent_per_m2)` | `,.2f` VND/m²/tháng |
| `rent_per_m2_sample` | `SUM(valid_rent_per_m2)` | `,.0f` |
| `price_coverage` | `1.0*SUM(valid_price)/NULLIF(COUNT(*),0)` | `.2%` |
| `budget_count_N` | `SUM(affordable_Nm)` với N=2/3/4/5 | `,.0f` |
| `budget_rate_N` | `1.0*SUM(affordable_Nm)/NULLIF(SUM(valid_price),0)` | `.2%` |
| `missing_price_count` trên A | `COUNT(*) FILTER (WHERE rent_vnd_month IS NULL)` | `,.0f` |
| `missing_X_count` trên Q | `SUM(missing_X)` | `,.0f` |
| `missing_X_rate` trên Q | `AVG(missing_X)` với X=price/area/address/district/fee_info | `.2%` |
| `suspected_duplicate_count` | `SUM(suspected_duplicate)` | `,.0f` |
| `average_age_hours` | `AVG(freshness_hours)` | `,.2f` giờ |
| `import_acceptance_ratio` | `1.0*SUM(accepted_rows)/NULLIF(SUM(total_rows),0)` | `.2%` |
| `import_error_count` | `SUM(error_count)` | `,.0f` |

N trong tên metric là placeholder thay bằng 2, 3, 4, 5; X cũng phải thay bằng trường thật.
Với scope rỗng, median và tỷ lệ giữ NULL và hiển thị Chưa có dữ liệu. Không COALESCE về
0 đồng hoặc 0%. Các metric đếm có thể hiển thị 0 theo quy tắc trình bày của tài liệu gốc.

| Thành phần | Dataset | Metric/chiều hoặc điều kiện thêm |
| --- | --- | --- |
| D1.01–06 | P | listing_count, valid_price_count, median_rent, p25_rent, p75_rent, median_rent_per_m2 |
| D1.07 | P | median_rent theo district; cỡ mẫu ở tooltip/mô tả |
| D1.08 | P | listing_count theo price_range_label; valid_price=1; sort price_range_order |
| D1.09 | P | median_rent_per_m2 theo district |
| D1.10 | P | listing_id,district,room_type,rent_vnd_month,area_m2,rent_per_m2,source_name |
| D2.01–06 | A | listing_count, valid_price_count, budget_count_3, budget_rate_3, price_coverage, missing_price_count |
| D2.07 | A | budget_rate_2/3/4/5, nhóm price_basis như tài liệu; không unpivot làm nhân bản dataset |
| D2.08 | A | listing_count theo affordable_3m_label; valid_price=1 |
| D2.09 | A | budget_rate_3 theo district |
| D2.10 | A | Bảng ID,quận,loại,giá,diện tích,cọc; affordable_3m=1 |
| D3.01–03 | Q | listing_count, missing_price_count, suspected_duplicate_count |
| D3.04–05 | B | import_acceptance_ratio, import_error_count; toàn đợt |
| D3.06 | Q | AVG năm cờ missing; nhóm data_origin như tài liệu |
| D3.07 | Q | listing_count theo geo_confidence_label, không bỏ nhóm Chưa rõ |
| D3.08 | Q | average_age_hours theo source_name, mốc freshness_measured_at |
| D3.09 | B | SUM(accepted_rows), SUM(rejected_rows) theo batch_id |
| D3.10 | B | Nhật ký batch, phiên bản, trạng thái, số dòng, acceptance_rate, lỗi, imported_at |

Builder có sẵn vẫn dùng metric SQL gắn trên chart và các mã nhóm gốc. Bộ view giữ tương
thích với 30 định nghĩa đó. Thành viên BI chọn các cột nhãn mới nếu muốn nhãn Việt có sẵn;
cấu hình sort, caption, filter, cache và các mục nhúng vẫn là công việc Superset.

## 5. Đối soát trước bàn giao

Chạy [`superset_reference_queries.sql`](../../src/database/validation/superset_reference_queries.sql)
bằng admin. Mặc định truy vấn đợt 2; thay mã đợt nhất quán để kiểm tra đợt 1.

| Chỉ số | batch_202611_01_real | batch_202612_02_real |
| --- | ---: | ---: |
| Q: số tin sạch | 672 | 110 |
| P/A: số tin room / giá hợp lệ | 650 / 650 | 106 / 106 |
| Median giá room | 3.800.000 | 3.500.000 |
| P25 / P75 | 2.800.000 / 4.800.000 | 2.800.000 / 4.387.500 |
| Median giá/m², hiển thị 2 số lẻ | 153.333,33 | 143.428,57 |
| Cỡ mẫu giá/m² | 649 | 106 |
| Ngân sách 2/3/4/5 triệu | 66 / 217 / 371 / 536 | 13 / 42 / 72 / 92 |
| Nghi trùng | 66 | 10 |
| Thiếu phí | 340 | 67 |
| B: total/accepted khi import sạch thành công | 672/672 | 110/110 |

Các số liệu này đã khớp Supabase thật trong lần nhập/công bố ngày 14/12/2026;
xem báo cáo bàn giao dữ liệu ở đầu tài liệu. Raw 698/111 không phải mẫu số importer B.
Kết quả giá/m² là median của từng đơn giá đã làm tròn 2 số lẻ như SQL view.

## 6. Kiểm thử SQL độc lập, không cần Supabase

`validation/test_superset_views.mjs` chạy PostgreSQL qua PGlite trên RAM, tạo schema mới,
nạp 782 snapshot đã qua validator và chạy định nghĩa của cả 30 chart. Nó kiểm tra số liệu
chuẩn, NULL, ngưỡng 3 triệu, công bố đợt, audit không nhân bản, nhãn, quyền admin/API.
Không sử dụng credentials và không kết nối project thật.

Chuẩn bị Node và cài package test vào một thư mục riêng (không phải dependency ứng dụng):

```powershell
npm install --prefix <thu-muc-test> --no-save @electric-sql/pglite@0.6.3
$env:PGLITE_MODULE = '<thu-muc-test>/node_modules/@electric-sql/pglite/dist/index.js'
$env:PYTHON = '<duong-dan-python-trong-venv-co-dependency-BI>'
node src/database/validation/test_superset_views.mjs
```

Kết quả đã chạy: **85 kiểm tra PASS**, 782 snapshot, 30 định nghĩa chart trên
PostgreSQL 19.0 / PGlite 0.6.3. Đã chạy thêm 60 truy vấn chart trên PostgreSQL 17.12
của Supabase thật sau công bố. Kiểm tra guest RLS, dashboard nhúng và AT01–AT20
trên máy chủ Superset vẫn cần thành viên BI thực hiện.
