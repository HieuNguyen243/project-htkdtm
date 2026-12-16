# Dữ liệu dự án

| Vị trí | Nội dung và mục đích |
| --- | --- |
| `batches/catalog.json` | Danh sách hai đợt dữ liệu thật, dùng cho chế độ CSV và chatbot. |
| `batches/november_2026_01/` | Đợt tháng 11: 672 tin chuẩn hóa, 698 quan sát gốc. |
| `batches/december_2026_02/` | Đợt tháng 12: 110 tin chuẩn hóa, 111 quan sát gốc trong phạm vi. |
| `batches/supabase_import_inventory.json` | Checksum các tệp phục vụ nhập và đối soát Supabase. |
| `reference/` | Danh mục khu vực, loại phòng, tiện ích, chi phí và cờ chất lượng cho ETL. |
| `*_rooms.csv`, `*_rooms_historical.csv` tại thư mục này | Đầu vào của bot và pipeline ETL. |
| `listings.csv`, `listings_all.csv`, `records_to_review.csv`, `manifest.json` tại thư mục này | Kết quả ETL và thông tin kiểm tra bản xuất hiện có. |

Mỗi đợt trong `batches/` giữ nguyên CSV, manifest và dữ liệu gốc. Thư mục `incoming/` của đợt tháng 12 lưu các bản ghi bị loại cùng nhật ký crawler, vẫn cần cho đối soát importer. `evidence/*_robots.txt` lưu thông tin truy cập nguồn tại thời điểm thu thập.

Bốn CSV nguồn tháng 11 đã được bảo toàn trong `batches/november_2026_01/raw/`. Các tệp nguồn ở thư mục gốc vẫn được giữ để chạy lại ETL; đây là đầu vào có thể được bot cập nhật.

Kiểm tra dữ liệu từ thư mục `nhom11-65httt`:

```powershell
python scripts/import_real_batches.py --validate-only
python src/backend/bot/pipeline.py --validate
```

Hướng dẫn cài đặt và thực thi: [mục 4 của danh sách nhóm](../danhsachnhom.md#4-hướng-dẫn-cài-đặt-và-thực-thi-mã-nguồn).
