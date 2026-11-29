# Báo cáo phối hợp & trạng thái bàn giao — Thành viên 1 (TV1)

**Người phụ trách:** Nguyễn Ngọc Hiếu (TV1 — Thu thập, chuẩn hóa & đóng băng dữ liệu nguồn)  
**Ngày cập nhật:** 29/11/2026  
**Phiên bản dữ liệu chuẩn hiện hành:** `dataset_version = v20261129_1139` (`batch_id = v20261129_1139`, `schema_version = 1.0.0-draft.1`, `672` tin sạch công bố)  
**Vai trò trong kiến trúc BI + AI mới:** **TV1 ĐÃ HOÀN TẤT** — cung cấp 1 nguồn dữ liệu sạch duy nhất (`data/listings.csv`) để **TV2** đưa lên Supabase Data Mart và để **TV3, TV4** dùng làm việc **ngay lập tức** song song trong khi chờ TV2 hoàn tất Supabase.

---

## 1. Hiện trạng TV1: ĐÃ HOÀN TẤT & ĐÓNG BĂNG

- **Chuẩn 36 cột 1:1:** Khớp hoàn toàn giữa [config.py](../../src/backend/bot/config.py), [listings.csv](../../data/listings.csv) (`672` dòng sạch) và từ điển cột [dac_ta_du_lieu_v0_1.md](../ban_giao_tv1/dac_ta_du_lieu_v0_1.md).
- **`manifest.json` đã đồng bộ:** Đã có `"batch_id": "v20261129_1139"` khớp `dataset_version` trong [manifest.json](../../data/manifest.json).
- **Độ phủ thuộc tính:** `public_code` (`616/672`), `available_rooms` (`56/672`), `max_occupants` (`24/672`), `fees_json` có phí đã biết/miễn phí (`332/672`), `amenities_json` có tiện ích xác nhận (`640/672`), `0` SĐT/email rò rỉ.
- **Kiểm chứng:** `19/19` unit tests pass, `pipeline.py --validate` đạt 0 lỗi trên cả `data/` và `data/releases/v20261129_1139/`.

---

## 2. Quy tắc sử dụng nguồn dữ liệu TV1 cho TV2, TV3, TV4

> **QUAN TRỌNG — KHÔNG ĐƯỢC ĐẶT DỮ LIỆU CỦA TV1 VÀO `.gitignore`:**
> - Toàn bộ dữ liệu sạch chia sẻ (`data/listings.csv`, `data/manifest.json`, `data/reference/*.csv`, `data/releases/v20261129_1139/`) **luôn được theo dõi (tracked) trên Git** để TV2 import lên Supabase và TV3/TV4 đọc trực tiếp khi làm song song hoặc chạy dự phòng offline.

**Khuyến cáo bắt buộc cho TV3 & TV4 khi làm việc song song trước TV2:**
- **Dùng đúng tệp sạch [`data/listings.csv`](../../data/listings.csv)** (`672` dòng đã 
- Khi chạy phân tích giá/m² hoặc huấn luyện ML định giá,lọc trùng và kiểm tra chất lượng) — **KHÔNG dùng** các tệp raw từng nguồn (`phongtro123_rooms.csv`, `muaban_rooms.csv`, `mixstay_rooms.csv`) và **KHÔNG dùng** `listings_all.csv` (chứa bản ghi bị loại và bản phụ trùng). **phải tách riêng** `price_basis = 'room'` (`650` tin) và `price_basis = 'person'` (`22` tin).

---

## 3. Đầu việc còn lại của TV1

TV1 **không cần sửa code hay đổi schema thêm** nữa để tránh xáo trộn phần việc của TV2–TV4. Chỉ phối hợp 2 điểm nhỏ:
1. Commit/push bản `v20261129_1139` và bộ báo cáo giao việc lên nhánh nhóm để TV2, TV3, TV4 làm việc ngay.
2. Đối soát khớp tổng số dòng (**672** tin: `Đống Đa: 229`, `Thanh Xuân: 210`, `Cầu Giấy: 233`) sau khi TV2 dựng xong 4 View Data Mart trên Supabase.
