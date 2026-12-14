# Hai đợt dữ liệu đã nhập và công bố trên Supabase

Hoàn tất ngày **14/12/2026**, công bố lúc **17:13:56 UTC+7**.
Kiểm tra sau công bố từ kết nối mới lúc **17:15:55 UTC+7**.
Database thực: PostgreSQL 17.12, tài khoản dùng chung `postgres`, SSL.

## Dữ liệu sẵn sàng cho Superset

| Chỉ số | Đợt 1 · Tháng 11/2026 | Đợt 2 · Tháng 12/2026 |
| --- | ---: | ---: |
| Batch ID | `batch_202611_01_real` | `batch_202612_02_real` |
| Trạng thái | succeeded, đã công bố | succeeded, đã công bố |
| Quan sát gốc trong phạm vi | 698 | 111 |
| Quan sát CSV bị loại, lưu riêng | 0 | 205 |
| Snapshot sạch | 672 | 110 |
| Giá theo phòng, mẫu D1/D2 | 650 | 106 |
| Giá theo người, ngoài D1/D2 | 22 | 4 |
| Giá thuê phòng trung vị | 3.800.000 | 3.500.000 |
| P25 / P75 | 2.800.000 / 4.800.000 | 2.800.000 / 4.387.500 |
| Giá/m² trung vị | 153.333,33 | 143.428,57 |
| Mẫu giá/m² | 649 | 106 |
| Tin có giá không quá 3 triệu | 217 | 42 |
| Tỷ lệ không quá 3 triệu | 33,38% | 39,62% |
| Tổng dòng / dòng hợp lệ của importer | 672 / 672 | 110 / 110 |
| Dòng bị từ chối / lỗi nhập | 0 / 0 | 0 / 0 |

Đơn vị giá thuê là VND/phòng/tháng, giá/m² là VND/m²/tháng. Giá theo người được giữ
riêng và không trộn vào D1/D2. Khoảng ngày đăng đợt 2 lấy nguyên từ catalog, từ
01/12/2026 đến 13/12/2026 16:18:19.656708 UTC+7. Đợt 1 giữ căn cứ thu thập lịch sử;
không gán một khoảng ngày đăng chưa được xác minh.

Tổng cộng có **809 quan sát gốc trong phạm vi**, **205 quan sát CSV bị loại**,
**782 snapshot sạch** và **755 định danh tin duy nhất**. Có 27 định danh xuất hiện
trong cả hai đợt, được giữ dưới hai snapshot lịch sử.

## Dataset và cách dùng

Trong Superset chọn schema `analytics`, đăng ký:

| Dataset | Dashboard | Điều kiện |
| --- | --- | --- |
| `vw_batch_market_price` | D1 | batch được chọn, real, price_basis=room |
| `vw_batch_affordability` | D2 | batch được chọn, real, price_basis=room |
| `vw_batch_listing_quality` | D3 chất lượng tin | batch được chọn, real, mọi cơ sở giá |
| `vw_import_batch_quality` | D3 nhật ký nhập | batch được chọn, real, toàn đợt |

Native filters quận/nguồn/loại phòng chỉ áp dụng P/A/Q. B giữ phạm vi toàn đợt.
Dataset đã đăng ký trước khi mở rộng SQL cần làm mới metadata cột trong Superset.
Từ điển cột/metric và ánh xạ 30 thành phần ở [bàn giao view](superset_views_handover.md).

Đợt mới nhất trong database hiện là `batch_202612_02_real`:

```sql
SELECT batch_id, batch_no, label, published_at
FROM analytics.vw_available_batches
ORDER BY batch_no DESC;
```

Kiểm tra nhanh D1 đợt 2:

```sql
SELECT COUNT(DISTINCT listing_id) AS listing_count,
       PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY rent_vnd_month) AS median_rent
FROM analytics.vw_batch_market_price
WHERE batch_id = 'batch_202612_02_real'
  AND data_origin = 'real' AND price_basis = 'room';
-- Kết quả: 106 tin, median 3.500.000.
```

## Dữ liệu gốc và nhật ký nguồn

`raw.source_observation` lưu toàn bộ trường CSV ở dạng chuỗi trong `raw_data`,
giữ chuỗi rỗng, số có số 0 ở đầu, giá nguyên bản và các quan sát trùng từ nguồn.
Khóa chống lặp là hash của batch + đường dẫn tệp logic + thứ tự bản ghi dữ liệu.
`analytics.vw_raw_observation` chỉ trả nhóm eligible của các đợt đã công bố: 698/111 dòng.

205 quan sát loại ở đợt 2 gồm 149 Phongtro123 ngoài khoảng ngày đăng và 56 MixStay
thiếu ngày đăng xác thực. Chúng không xuất hiện trong view báo cáo.

Ba dòng `audit.crawl_source_run` của đợt 2 giữ báo cáo, checksum và đầy đủ **452 sự kiện**
crawler, gồm **136 sự kiện parse_rejected** (123 MuaBan, 13 Phongtro123). Các sự kiện
này không có dòng CSV phòng trọ đầy đủ và được giữ trong JSON nhật ký nguồn.
Vì vậy số crawler bị loại (341 sự kiện) khác số quan sát CSV bị loại (205 dòng).
Các lỗi crawler không được đổi thành lỗi nhập 782 dòng CSV sạch.

Đợt 1 không có báo cáo chạy crawler gốc; metadata bắt đầu/kết thúc thu thập để NULL.

## Bằng chứng đối soát

- [Kết quả nhập, checksum và chỉ số từng đợt](supabase_import_reconciliation.json).
- [Chạy lại quy trình, xác nhận nội dung và published_at giữ nguyên](supabase_import_verification.json).
- [60 truy vấn SQL của 30 thành phần trên cả hai đợt tại Supabase thật](supabase_superset_live_checks.json).
- [Inventory checksum nguồn đã đóng băng](../../data/batches/supabase_import_inventory.json).
- [SQL tham chiếu cho thành viên BI](../../src/database/validation/superset_reference_queries.sql).

Đã so sánh nội dung từng quan sát raw, dòng staging, snapshot sạch và nhật ký nguồn
với gói đã kiểm tra checksum. Đã đối soát số tin, mẫu room/person, median, percentile,
giá/m², bốn ngưỡng ngân sách, cờ thiếu trường, nghi trùng và số dòng nhập.
Lần chạy lại nhận `verified_existing` cho cả hai đợt; không thêm dòng hoặc đổi mốc công bố.

Đây là nghiệm thu database và SQL. Dashboard, native filters, iframe, guest token và
đối soát JSON AI trên máy chủ Superset vẫn do thành viên Superset triển khai/kiểm thử.

## Quy trình có thể chạy lại

Module mới nhập đủ raw + clean + metadata + crawler logs. Hai batch được xử lý trong
cùng một transaction; chỉ commit sau khi cả đối soát dữ liệu và view đã đạt.
Nếu lỗi, giao dịch hoàn tác. Không chỉnh sửa các CSV, manifest hoặc catalog gốc.

Chạy từ `nhom11-65httt` với Python của môi trường dự án:

```powershell
$env:PYTHONPATH = (Resolve-Path src/backend).Path
$env:BI_ENV = 'cloud_admin'

python -m bi.importer.real_batch_migration --validate-only
python -m bi.importer.real_batch_migration --verify-only
```

Nhập/công bố lại an toàn với cùng gói nguồn:

```powershell
python -m bi.importer.real_batch_migration --publish
```

Module dành riêng cho hai batch đã duyệt hiện tại. Inventory đã tồn tại và được
kiểm tra mỗi lần chạy; không thay inventory để che một thay đổi checksum.
Importer CSV sạch cũ vẫn giữ nguyên cho luồng legacy, không dùng nó để thay thế
quy trình raw + clean + công bố này.
