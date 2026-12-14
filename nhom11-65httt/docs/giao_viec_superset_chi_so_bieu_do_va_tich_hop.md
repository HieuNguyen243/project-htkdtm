# Giao việc: chỉ số, biểu đồ Superset và tích hợp cổng báo cáo

Ngày lập: **13/12/2026** · Dự án: **Observatory – Phân tích thị trường phòng trọ Hà Nội**.

**Người nhận việc là một thành viên phụ trách toàn bộ Superset**, từ kết nối Supabase, xây dashboard đến nhúng vào ứng dụng, gửi dữ liệu cho AI và nghiệm thu trên hệ thống thật. Đây là đặc tả giao việc trước triển khai.

Đọc cùng [Thiết kế CSDL Supabase và chuyển nguồn dữ liệu](thiet_ke_csdl_supabase_va_chuyen_nguon_du_lieu.md).
Tài liệu CSDL quy định bảng raw/core/audit, điều kiện công bố đợt và việc thay
provider CSV. Tài liệu này quy định **chỉ số nào được tính, thể hiện bằng biểu đồ
nào, lọc như thế nào và bàn giao kết nối ra sao**.

## 1. Phạm vi giao việc và sản phẩm bàn giao

Thành viên BI chịu trách nhiệm hoàn thiện **3 dashboard, tổng cộng 30 thành phần**
gồm thẻ KPI, biểu đồ và bảng dữ liệu. Dùng dữ liệu thật từ Supabase, không upload
CSV thành dataset Superset để thay cho kết nối database.

| Dashboard | Slug phải giữ | Chủ đề | Số thành phần |
| --- | --- | --- | ---: |
| D1 | `phongtro-market` | Giá thuê và cơ cấu giá chào | 10 |
| D2 | `phongtro-affordability` | Giá thuê so với các ngưỡng ngân sách | 10 |
| D3 | `phongtro-quality` | Chất lượng dữ liệu và kết quả nhập đợt | 10 |

Bàn giao tối thiểu:

- Ba dashboard hoạt động trên Supabase, có bộ lọc và định dạng theo tài liệu này.
- Từ điển metric và danh sách dataset/cột tính toán được lưu trong repository.
- Bản export dashboard/dataset đã loại thông tin bí mật, kèm phiên bản và hướng dẫn import.
- Bảng ánh xạ dashboard slug → dashboard ID → embedded UUID; chart ID, dataset ID,
  native filter ID và phạm vi áp dụng. Không giả định ID giống nhau giữa các môi trường.
- Cấu hình kết nối và nhúng qua tệp mẫu, tài liệu biến môi trường; không bàn giao
  mật khẩu hoặc token trong Git, ảnh chụp hay báo cáo kiểm thử.
- Biên bản đối soát SQL, dashboard và dữ liệu AI, gồm các ca nghiệm thu ở mục 12.

Hệ thống phân tích **tin đăng chào thuê**. Không đặt tên biểu đồ theo số phòng còn
trống, lượng giao dịch, nhu cầu thuê hoặc tỷ lệ tìm được phòng khi chưa có dữ liệu
đo các đại lượng đó. D2 chỉ đánh giá giá chào so với ngưỡng tiền thuê, chưa đo thu
nhập hay khả năng chi trả thực tế của người thuê.

## 2. Phân công và thứ tự phối hợp

Trong tài liệu này, **BI** chỉ một người phụ trách Superset, kể cả khi công việc nằm trong mã backend hoặc frontend.

| Vai trò | Trách nhiệm | Đầu ra |
| --- | --- | --- |
| BI/Superset | Kết nối Superset với Supabase, tạo dataset/metric và 30 thành phần, cấu hình bộ lọc, guest token/RLS, nhúng, đọc DataMask, truy vấn theo phạm vi và tạo JSON gửi AI. Tự chạy các ca tích hợp và xác nhận dashboard nhúng trên môi trường thật. | Export, bảng ánh xạ ID, JSON theo từng trạng thái, đối soát biểu đồ–JSON và bằng chứng nghiệm thu |
| DB/ETL | Nhập dữ liệu gốc và snapshot, công bố đợt, cung cấp view và quyền đọc | Danh sách view, mã đợt, phiên bản dữ liệu và số liệu chuẩn |
| Giao diện chung | Sidebar lấy danh sách đợt đã công bố, chuyển đợt được chọn cho các phần của ứng dụng. Tab 2 đọc dữ liệu gốc theo đợt. | Mã đợt hiện hành và trạng thái đổi đợt |
| AI/chatbot | Kiểm tra JSON, gọi Gemini, hiển thị nhận định, xử lý cache/lỗi và xây chatbot theo đợt | Kết quả kiểm thử độc lập bằng JSON mẫu, không cần truy cập Superset |

Hai bên dùng chung [hợp đồng JSON và quy tắc đồng bộ](giao_viec_ai_gemini_chatbot_va_hop_dong_du_lieu.md). Người phụ trách AI có thể bắt đầu với ví dụ trong hợp đồng trong khi BI chuẩn bị dashboard.

## 3. Nguồn dữ liệu và hợp đồng dataset

### 3.1. Dataset bắt buộc

Các view sau có tệp SQL trong `src/database/views/`. Việc có tệp SQL chưa đồng
nghĩa các view đã tồn tại trên Supabase đang dùng.

| Mã | View | Dashboard sử dụng | Các cột trọng tâm |
| --- | --- | --- | --- |
| P | `analytics.vw_batch_market_price` | D1 | `listing_id`, `batch_id`, `data_origin`, `dataset_version`, `district`, `source_name`, `room_type`, `price_basis`, `rent_vnd_month`, `area_m2`, `valid_price`, `rent_per_m2`, `price_range` |
| A | `analytics.vw_batch_affordability` | D2 | Các cột định danh/phạm vi, giá, diện tích, `deposit_vnd`, `deposit_months`, `fees_json`, `valid_price`, `affordable_2m`, `affordable_3m`, `affordable_4m`, `affordable_5m`, `cost_scope` |
| Q | `analytics.vw_batch_listing_quality` | D3 nhóm tin đăng | Các cột định danh/phạm vi, `collected_at`, `geo_confidence`, `duplicate_status`, `missing_price`, `missing_area`, `missing_address`, `missing_district`, `missing_fee_info`, `suspected_duplicate`, `freshness_hours` |
| B | `analytics.vw_import_batch_quality` | D3 nhóm nhật ký nhập | `batch_id`, `dataset_version`, `data_origin`, `import_status`, `total_rows`, `accepted_rows`, `rejected_rows`, `error_count`, `warning_count`, `acceptance_rate`, `imported_at` |

P/A/Q lấy từ `analytics.vw_listing_by_batch`: một dòng cho một tin sạch đại diện
trong một đợt đã nhập thành công. DB cần bổ sung điều kiện **đợt đã công bố** theo
thiết kế CSDL trước khi đưa vào vận hành. B đọc nhật ký nhập, có đơn vị quan sát
khác tin đăng; không join B vào mỗi dòng tin để cộng số dòng nhập hoặc số lỗi.

Superset kết nối bằng role reader chỉ đọc. Metadata database của Superset lưu
dashboard/chart/tài khoản, còn dữ liệu nghiệp vụ phòng trọ nằm trên Supabase;
hai database có vai trò riêng.

### 3.2. Phạm vi cố định và bộ lọc mặc định

Mỗi lần xem báo cáo phải giữ:

```text
data_origin = real
batch_id = đợt đang chọn ở sidebar
record_status = accepted và is_representative = true đối với P/A/Q
đợt đã công bố theo metadata của database
```

P/A/Q kế thừa điều kiện accepted/đại diện từ view. Không xóa điều kiện này ở SQL
để tăng số lượng hiển thị. Điều kiện đợt phải áp dụng cả P/A/Q/B.

- **D1 và D2:** mặc định và trong phiên bản bàn giao này dùng `price_basis='room'`.
- **D3:** bao gồm cả cơ sở giá room/person/unknown còn trong tập dữ liệu sạch.
- Không cộng/trung bình lẫn giá theo phòng và theo người.
- Nếu bổ sung bộ chọn cơ sở giá ở Superset sau này, phải sửa điều kiện mặc định
  và query AI cùng lúc; `rent_per_m2` hiện chỉ định nghĩa cho giá theo phòng.
- Native filter ban đầu không chọn giá trị; giới hạn batch luôn tồn tại qua guest RLS.
- `time_range='No filter'` trong phiên bản này; khoảng ngày đăng do đợt quy định,
  không tự gán thời gian hôm nay cho đợt cũ.

### 3.3. Quy tắc dữ liệu rỗng và mẫu số

- Đếm tin bằng `COUNT(DISTINCT listing_id)` trong phạm vi một batch. Không dùng
  số quan sát raw làm số tin sạch trên dashboard.
- `NULL` là chưa biết. Tổng mẫu bằng 0 thì median, percentile và tỷ lệ hiển thị
  **Chưa có dữ liệu**, không tự đổi sang 0 đồng hoặc 0%.
- Số đếm trên tập rỗng có thể hiển thị 0; `SUM`/tỷ lệ không được làm người đọc
  hiểu nhầm truy vấn lỗi thành dữ liệu rỗng hợp lệ.
- Giá hợp lệ là giá > 0 và cơ sở giá thuộc `room/person`. Trong D1/D2 đã lọc room.
- Tỷ lệ ngân sách lấy mẫu số là **số tin có giá hợp lệ**, không phải mọi tin.
- Tỷ lệ thiếu trường của D3 lấy mẫu số là **số tin sạch trong phạm vi D3**.
- Tỷ lệ nhập hợp lệ lấy mẫu số là **số dòng đưa vào importer**, không phải số URL
  crawler gặp hoặc số bản ghi raw của đợt.

## 4. Từ điển metric và cột tính toán

Các công thức SQL dưới đây được tính sau khi áp dụng phạm vi ở mục 3. Với các
tỷ lệ dạng 0–1, định dạng phần trăm tại Superset; không nhân 100 lần nữa. Riêng
`B.acceptance_rate` trong view hiện có đã ở thang 0–100.

### 4.1. Chỉ số giá

| Metric | Công thức/định nghĩa | Đơn vị và cách đọc |
| --- | --- | --- |
| `listing_count` | `COUNT(DISTINCT listing_id)` | Số tin sạch đại diện trong đợt |
| `valid_price_count` | `SUM(valid_price)` | Số tin có giá dùng được |
| `median_rent` | `PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY rent_vnd_month)` | VND/phòng/tháng trong D1/D2 |
| `p25_rent` | Percentile liên tục với p=0.25 | 25% mẫu có giá không cao hơn mốc phân vị theo cách tính liên tục |
| `p75_rent` | Percentile liên tục với p=0.75 | Mốc phân vị 75%; không phải giá thuê tối đa |
| `rent_per_m2` – cột | `ROUND(rent_vnd_month::numeric / area_m2, 2)` khi giá room > 0, diện tích > 0; còn lại NULL | VND/m²/tháng cho từng tin |
| `median_rent_per_m2` | Median của cột `rent_per_m2` đã tính từng tin | Không lấy median giá chia median diện tích |
| `price_coverage` | `1.0 * SUM(valid_price) / NULLIF(COUNT(*),0)` | Tỷ lệ mẫu có giá hợp lệ |

Các phép tính percentile/median bỏ qua NULL; phải kèm cỡ mẫu giá hoặc diện tích
hợp lệ trong mô tả/tooltip. Không tính trung bình của median các quận để suy ra
median toàn bộ. Không thêm `valid_price=1` vào chart tổng số tin tham chiếu.

Phân khoảng `price_range` hiện có trong view:

| Mã | Nhãn hiển thị | Điều kiện |
| --- | --- | --- |
| `under_2m` | Dưới 2 triệu | giá < 2.000.000 |
| `2m_to_under_3m` | 2 đến dưới 3 triệu | 2.000.000 ≤ giá < 3.000.000 |
| `3m_to_under_4m` | 3 đến dưới 4 triệu | 3.000.000 ≤ giá < 4.000.000 |
| `4m_to_under_5m` | 4 đến dưới 5 triệu | 4.000.000 ≤ giá < 5.000.000 |
| `5m_and_above` | Từ 5 triệu | giá ≥ 5.000.000 |
| `missing` | Chưa có giá | giá NULL |

Sắp thứ tự theo khoảng tiền, không theo chữ cái. Biểu đồ phân bố giá hợp lệ
không đưa nhóm missing vào mẫu số; nếu muốn hiển thị nhóm này phải đổi nhãn và
ghi rõ quần thể của biểu đồ.

### 4.2. Ngưỡng ngân sách

Với ngưỡng B thuộc {2, 3, 4, 5} triệu:

```text
affordable_Bm = 1 khi giá hợp lệ và rent_vnd_month <= B * 1.000.000
affordable_Bm = 0 khi giá hợp lệ và rent_vnd_month > B * 1.000.000
affordable_Bm = NULL khi chưa có giá hợp lệ
budget_count_B = SUM(affordable_Bm)
budget_rate_B = 1.0 * SUM(affordable_Bm) / NULLIF(SUM(valid_price), 0)
```

View hiện kiểm tra giá thiếu/cơ sở giá unknown; ràng buộc database phải tiếp tục
loại giá không dương. Ngưỡng bao gồm dấu **≤**, vì vậy giá đúng 3 triệu được tính
vào nhóm đáp ứng 3 triệu nhưng thuộc khoảng “3 đến dưới 4 triệu” ở D1.

`cost_scope='rent_only'`: chỉ tính tiền thuê, chưa cộng điện, nước, dịch vụ, gửi
xe hay tiền cọc. Tiền cọc trong bảng D2 chỉ là thông tin tham khảo tại nguồn,
không tự cộng vào chi phí thuê tháng hoặc suy ra tổng tiền vào ở khi thiếu dữ liệu.

### 4.3. Chất lượng dữ liệu

| Cột/metric | Định nghĩa |
| --- | --- |
| `missing_price` | 1 khi `rent_vnd_month IS NULL`, còn lại 0 |
| `missing_area` | 1 khi `area_m2 IS NULL`, còn lại 0 |
| `missing_address` | 1 khi địa chỉ NULL hoặc chuỗi rỗng sau trim |
| `missing_district` | 1 khi quận NULL hoặc chuỗi rỗng sau trim |
| `missing_fee_info` | 1 khi không có khoản phí nào trong JSON có trạng thái `known`, `free`, `included` |
| `suspected_duplicate` | 1 khi `duplicate_status='suspected'` |
| Tỷ lệ thiếu trường X | `AVG(missing_X)` hoặc tổng cờ thiếu / số tin sạch trong phạm vi |
| `geo_confidence` | Nhóm `confirmed`, `approximate`, `area_only`, `unknown`; nhóm NULL phải ghi Chưa rõ |
| `freshness_hours` | Số giờ từ `collected_at` đến `NOW()` lúc truy vấn; biểu đồ lấy trung bình theo nguồn |
| Tỷ lệ dòng nhập hợp lệ | `1.0 * SUM(accepted_rows) / NULLIF(SUM(total_rows),0)` trên B |
| Số lỗi nhập | `SUM(error_count)` trên B; đếm dòng nhật ký lỗi, không mặc định bằng số tin lỗi |

Giữ nhãn **Nghi trùng** cho suspected; không gọi là số tin trùng chắc chắn.
Cờ `POSSIBLE_DUPLICATE` trong JSON và `duplicate_status='suspected'` có thể là
hai định nghĩa khác nhau; BI và AI phải dùng cùng định nghĩa khi đối chiếu metric.

“Thiếu thông tin phí” nghĩa là chưa biết bất kỳ khoản phí nào, không đồng nghĩa
thiếu mọi khoản hoặc không phải trả phí. `free/included` là thông tin đã biết.
Chất lượng vị trí không phải thước đo an toàn hay uy tín của tin.

D3 đo chất lượng **tập dữ liệu sạch được đưa vào báo cáo**. Các tỷ lệ bằng 0 có
thể là kết quả sàng lọc trước đó, không chứng minh mọi dữ liệu crawler đều hoàn
hảo. Thống kê dữ liệu raw/bị loại phải lấy từ nguồn raw/audit phù hợp và ghi nhãn riêng.

## 5. Dashboard D1 – Giá thuê và cơ cấu giá chào

Dataset P; scope mặc định room + real + batch đã chọn. Bố cục từ tổng quan đến
so sánh quận, phân bố giá và bảng đối chiếu. ID D1.xx là mã yêu cầu ổn định; chart
ID số do Superset cấp phải được ghi vào bảng bàn giao.

| Mã | Tên hiển thị yêu cầu | Loại | Metric/chiều dữ liệu | Lưu ý nghiệm thu |
| --- | --- | --- | --- | --- |
| D1.01 | Tổng tin giá theo phòng | Big Number | `listing_count` | Chart tham chiếu cho AI; không thêm bộ lọc giá/diện tích hợp lệ |
| D1.02 | Tin có giá hợp lệ | Big Number | `valid_price_count` | Không đổi mẫu số D1.01 để làm hai thẻ luôn bằng nhau |
| D1.03 | Giá thuê trung vị | Big Number | `median_rent` | Ghi VND/phòng/tháng; kèm số mẫu giá |
| D1.04 | Giá thuê P25 | Big Number | `p25_rent` | Mô tả phân vị 25%, không gọi giá tối thiểu |
| D1.05 | Giá thuê P75 | Big Number | `p75_rent` | Mô tả phân vị 75%, không gọi giá tối đa |
| D1.06 | Giá/m² trung vị | Big Number | `median_rent_per_m2` | Chỉ tin có diện tích và giá hợp lệ; kèm số mẫu |
| D1.07 | Giá thuê trung vị theo quận | Bar | X=quận, Y=`median_rent` | Giá trên trục Y; số mẫu ở tooltip/mô tả, không đặt số tin lên cùng trục giá |
| D1.08 | Phân bố tin theo khoảng giá | Bar | X=`price_range`, Y=`listing_count`, lọc `valid_price=1` | Thứ tự 5 khoảng tiền tăng dần, nhãn ranh giới đúng |
| D1.09 | Giá/m² trung vị theo quận | Bar | X=quận, Y=median `rent_per_m2` | Loại diện tích thiếu khỏi phép tính, không biến thành 0 |
| D1.10 | Tin đăng trong phạm vi | Table | `listing_id`, `district`, `room_type`, `rent_vnd_month`, `area_m2`, `rent_per_m2`, `source_name` | Phân trang; giữ mã tin và đơn vị, không trình bày như chức năng tìm phòng |

Bố cục gợi ý theo hàng: `[01,02,03]`, `[04,05,06]`, `[07,08]`, `[09]`, `[10]`.
Không dùng đường nối thời gian cho so sánh quận; nhóm quận là danh mục.

## 6. Dashboard D2 – Giá thuê so với ngưỡng ngân sách

Dataset A; scope mặc định room + real + batch. Các chỉ số chỉ tính **tiền thuê**.
Tên hiển thị có thể điều chỉnh từ tên trong script hiện có theo bảng dưới; giữ
slug và công thức tham chiếu để không làm hỏng kết nối với frontend.

| Mã | Tên hiển thị yêu cầu | Loại | Metric/chiều dữ liệu | Lưu ý nghiệm thu |
| --- | --- | --- | --- | --- |
| D2.01 | Tổng tin giá theo phòng | Big Number | `listing_count` | Chart tham chiếu cho AI; không lọc riêng nhóm đáp ứng ngân sách |
| D2.02 | Tin có giá hợp lệ | Big Number | `valid_price_count` | Mẫu số dùng cho tỷ lệ ngân sách |
| D2.03 | Tin có giá không quá 3 triệu | Big Number | `SUM(affordable_3m)` | Dùng điều kiện ≤3 triệu |
| D2.04 | Tỷ lệ tin không quá 3 triệu | Big Number, % | `budget_rate_3` | Ghi số tin đáp ứng / số có giá hợp lệ |
| D2.05 | Độ phủ thông tin giá | Big Number, % | `price_coverage` | Mẫu số toàn bộ tin trong scope D2 |
| D2.06 | Tin thiếu giá | Big Number | `COUNT(*) FILTER (WHERE rent_vnd_month IS NULL)` | Phản ánh dữ liệu sạch; có thể bằng 0 do quy tắc ETL |
| D2.07 | Tỷ lệ tin theo bốn ngưỡng ngân sách | Grouped Bar | Bốn metric `budget_rate_2/3/4/5` | Giữ định nghĩa bốn metric; script hiện nhóm theo price_basis nên ở scope room chỉ có một nhóm room và bốn cột, gắn nhãn ngưỡng rõ |
| D2.08 | Cơ cấu tin trong/vượt ngưỡng 3 triệu | Donut | `listing_count` theo `affordable_3m`, lọc `valid_price=1` | Đổi 1/0 thành “Không quá 3 triệu”/“Trên 3 triệu”; không đưa unknown vào nhóm vượt ngưỡng |
| D2.09 | Tỷ lệ tin không quá 3 triệu theo quận | Bar, % | X=quận, Y=`budget_rate_3` | Mỗi quận có mẫu số riêng; không lấy trung bình các tỷ lệ quận làm tỷ lệ toàn bộ |
| D2.10 | Tin có giá không quá 3 triệu | Table | ID, quận, loại phòng, giá, diện tích, cọc; lọc `affordable_3m=1` | Giá không quá ngưỡng; cọc thiếu giữ Chưa rõ, không đổi thành 0 |

Bố cục theo hàng: `[01,02,03]`, `[04,05,06]`, `[07]`, `[08,09]`, `[10]`.
Nếu đổi D2.07 thành một biểu đồ có trục X là bốn ngưỡng, thành viên BI cần định
nghĩa dataset/chuyển dạng dữ liệu tương ứng và ghi rõ thay đổi; không thêm join
làm nhân bản số tin ở các chart khác.

## 7. Dashboard D3 – Chất lượng dữ liệu và kết quả nhập đợt

D3 dùng Q cho chất lượng tin đăng và B cho nhật ký nhập. Cần phân biệt rõ hai
phần trong mô tả dashboard. D3.04 không phải tỷ lệ số đợt chạy thành công; nó
là tỷ lệ dòng nhập hợp lệ của đợt được chọn.

| Mã | Tên hiển thị yêu cầu | Loại | Dataset và công thức | Lưu ý nghiệm thu |
| --- | --- | --- | --- | --- |
| D3.01 | Tổng tin sạch trong đợt | Big Number | Q: `listing_count` | Chart tham chiếu cho AI; gồm các cơ sở giá |
| D3.02 | Tin thiếu giá | Big Number | Q: `SUM(missing_price)` | Không suy ra chất lượng toàn bộ raw từ thẻ này |
| D3.03 | Tin nghi trùng | Big Number | Q: `SUM(suspected_duplicate)` | Chỉ nhóm suspected, không cộng lại tin trùng xác nhận đã bị loại |
| D3.04 | Tỷ lệ dòng nhập hợp lệ | Big Number, % | B: `SUM(accepted_rows)/NULLIF(SUM(total_rows),0)` với ép số thực | Scope toàn đợt; 110/110 không phải 110/111 |
| D3.05 | Số lỗi nhập được ghi nhận | Big Number | B: `SUM(error_count)` | Số bản ghi audit severity=error; không đồng nghĩa số tin bị loại |
| D3.06 | Tỷ lệ thiếu dữ liệu theo trường | Grouped Bar, % | Q: AVG các cờ thiếu giá, diện tích, địa chỉ, quận, phí | Script hiện nhóm theo data_origin; với real chỉ có một nhóm và năm series, cần nhãn rõ từng trường |
| D3.07 | Mức độ xác định vị trí | Donut | Q: `listing_count` theo `geo_confidence` | Nhãn bốn mức vị trí; NULL thành Chưa rõ, không bỏ âm thầm |
| D3.08 | Tuổi dữ liệu trung bình theo nguồn | Bar | Q: `AVG(freshness_hours)` theo `source_name` | Đơn vị giờ từ lúc thu thập; thấp hơn là mới hơn, không phải số giờ từ ngày đăng |
| D3.09 | Kết quả nhập đợt đang chọn | Bar | B: `SUM(accepted_rows)`, `SUM(rejected_rows)` theo `batch_id` | Qua guest RLS chỉ có đợt hiện tại; không bỏ RLS để hiển thị lịch sử |
| D3.10 | Nhật ký nhập đợt đang chọn | Table | B: batch, phiên bản, trạng thái, tổng dòng, hợp lệ, lỗi, acceptance_rate, error_count, imported_at | `acceptance_rate` là 0–100, hiển thị % đúng một lần |

Bố cục theo hàng: `[01,02,03]`, `[04,05]`, `[06]`, `[07,08]`, `[09]`, `[10]`.

Với D3.08, ghi thời điểm lấy số liệu và cấu hình cache hữu hạn phù hợp, đề xuất
không quá 5 phút cho chart này. Giá trị thay đổi theo thời gian dù không cào thêm
dữ liệu; phải thử refresh sau khi cache hết hạn. So sánh/QA tại cùng mốc thời gian,
không ghi một con số giờ cố định làm chuẩn vĩnh viễn.

Trong phiên bản này, D3.09/10 chỉ là nhật ký của đợt đang chọn. Nếu cần trang quản
trị nhiều đợt, thiết kế riêng có phạm vi và quyền phù hợp, không thay đổi ngầm
phạm vi RLS của dashboard nhúng.

## 8. Quy tắc trình bày và tương tác

- Tên, mô tả, tooltip bằng tiếng Việt. Đơn vị hiển thị cạnh chỉ số: tin, %, VND/
  phòng/tháng, VND/m²/tháng, m², giờ. Không chỉ ghi “Giá” mà thiếu đơn vị.
- Tiền có phân tách hàng nghìn, có thể rút gọn triệu ở nhãn trục nhưng tooltip
  cần đủ giá trị. Tỷ lệ thông thường hiển thị tối đa 2 chữ số thập phân.
- Cùng một quận/nguồn dùng màu nhất quán. Trạng thái thiếu và unknown dùng màu
  trung tính; dùng nhãn bổ trợ để không phụ thuộc hoàn toàn vào màu.
- Thẻ KPI ở trên, biểu đồ so sánh ở giữa, bảng chi tiết ở dưới; chiều rộng vừa
  vùng nhúng, không chồng nhãn hoặc cắt chú giải khi sidebar đang mở.
- Ghi rõ đợt, khoảng dữ liệu và cơ sở giá trong caption của giao diện/dashboard.
  Không nhập cứng nhãn đợt 2 vào chart dùng chung cho mọi batch.
- Bảng chi tiết dùng phân trang và thông báo giới hạn. Script hiện có row_limit
  1.000 cho chart; đây không phải bằng chứng đã hiển thị toàn bộ dataset lớn.
  Tổng KPI không được tính từ số hàng bảng đã cắt. Tra cứu/xuất đầy đủ dùng tab 2.
- Bảng P/A phục vụ đối chiếu dữ liệu phân tích; bảng gốc raw ở tab 2 vẫn giữ vai trò riêng.
- Tắt cross-filter bằng cách bấm chart trong đợt bàn giao này; chỉ bật khi backend
  đã hỗ trợ và được kiểm thử tương ứng.

## 9. Bộ lọc và hợp đồng đồng bộ với giao diện

### 9.1. Hai lớp phạm vi

| Lớp | Điều khiển | Áp dụng |
| --- | --- | --- |
| Đợt dữ liệu | Sidebar của ứng dụng, dùng danh sách đợt đã công bố từ DB | Toàn bộ P/A/Q/B, AI, chatbot và tab gốc |
| Native filter | Superset: quận, nguồn, loại phòng | P/A/Q trong dashboard đang mở; không áp dụng vào các chart B |

Không thêm bộ chọn đợt độc lập trong Superset làm mâu thuẫn với sidebar. Bỏ bộ
lọc nguồn/khu vực/loại phòng không được làm mất điều kiện đợt hoặc real.

Native filters cần dùng `filter_select`, hỗ trợ chọn nhiều giá trị:

| Tên | Cột | Cách kết hợp |
| --- | --- | --- |
| Khu vực | `district` | Nhiều quận trong cùng lựa chọn là OR/IN |
| Nguồn thu thập | `source_name` | IN theo nguồn |
| Loại phòng | `room_type` | IN theo loại phòng |

Giữa ba bộ lọc dùng AND. Với giao diện loại trừ, giữ `NOT IN`; không tự đổi
thành IN. Xóa lựa chọn nghĩa là mọi giá trị trong phạm vi hiện hữu của batch.
Nhãn loại phòng có thể dịch từ catalog nhưng giá trị truyền đi phải đúng mã gốc.

Phạm vi filter cấu hình từ `ROOT_ID`; trong D3, đưa các chart B vào danh sách
`excluded`. B không có district/source_name/room_type, nên các chart nhật ký B
giữ toàn đợt và phải có caption “Toàn đợt – không theo bộ lọc khu vực/nguồn/loại
phòng”. Guest RLS theo batch vẫn áp dụng vào B.

Không thêm bộ lọc có phạm vi tùy ý chỉ tác động vài chart P/A/Q mà không cập nhật
hợp đồng AI; backend hiện dừng khi không ánh xạ được chính xác phạm vi tham chiếu.

### 9.2. Chart tham chiếu bắt buộc

Mỗi dashboard phải có một Big Number đếm tổng tin thuộc dataset P/A/Q với metric:

```sql
COUNT(DISTINCT listing_id)
```

Đó là D1.01, D2.01, D3.01. Backend hiện tìm chart theo `viz_type='big_number_total'`,
metric dạng SQL và biểu thức trên, cùng điều kiện cơ sở `data_origin`/`price_basis`.
Tên hiển thị có thể đổi, nhưng không đổi kiểu chart, metric hoặc thêm điều kiện
giá/diện tích/ngân sách riêng. Không thay metric bằng COUNT(*) mà không sửa bridge.

Không nhập cứng batch trong adhoc filter của chart; backend khóa batch bằng guest
RLS và thêm predicate batch vào query. Giữ điều kiện cơ sở dạng SIMPLE/WHERE
để code ánh xạ được, thay vì ẩn điều kiện trong SQL tùy chỉnh.

### 9.3. Hợp đồng metadata bàn giao

Thành viên BI bàn giao file mapping có các trường tối thiểu sau; đây là mẫu cấu
trúc, không phải giá trị ID/UUID thật:

```json
{
  "dashboard_slug": "phongtro-market",
  "dashboard_id": "<ID môi trường triển khai>",
  "embedded_uuid": "<UUID lấy từ Embed API>",
  "anchor_chart": {"requirement_id": "D1.01", "chart_id": "<chart ID>"},
  "dataset": {"schema": "analytics", "table_name": "vw_batch_market_price", "id": "<dataset ID>"},
  "native_filters": [
    {"id": "<native filter ID>", "column": "district", "rootPath": ["ROOT_ID"], "excluded": []}
  ]
}
```

Nếu tạo dashboard bằng script hiện tại, filter ID sinh ổn định từ slug/cột.
Nếu cấu hình thủ công, phải lưu ID thực; không dựa vào tên nhãn để xác định bộ lọc.

## 10. Kế hoạch kết nối Supabase → Superset → hệ thống

Đây là công việc **giao cho thành viên triển khai sau**, không phải hành động đã
được thực hiện trong lần viết tài liệu này.

### 10.1. Việc của DB/ETL

1. Hoàn thành các bảng/view và cơ chế công bố theo tài liệu CSDL.
2. Nhập đợt 1 và đợt 2, đối chiếu raw/snapshot/metadata, cấp quyền SELECT các view
   cho role reader. Giữ lịch sử, không chỉ nhập đợt mới nhất.
3. Xác nhận thông tin kết nối/SSL qua kênh cấu hình nội bộ, không ghi mật khẩu vào tài liệu.
4. Cung cấp query và kết quả chuẩn cho BI; đánh dấu rõ dữ liệu thật và giới hạn độ phủ.

### 10.2. Việc của BI/Superset

1. Dùng cấu hình Superset của dự án và kết nối PostgreSQL tới Supabase với quyền đọc.
   Dockerfile hiện ghim `apache/superset:6.1.0`; nếu đổi phiên bản phải kiểm tra lại
   export/import, API và bridge trước khi bàn giao.
2. Đăng ký bốn dataset P/A/Q/B; kiểm tra kiểu dữ liệu số, timestamp, boolean/flag.
3. Tạo metric theo mục 4, xây 30 thành phần theo mục 5–7, cấu hình filter theo mục 9.
4. Publish ba dashboard, bật Embedded, lấy UUID; cấu hình allowed origin của cổng báo cáo.
5. Xác nhận guest đọc được dataset cần thiết và chỉ đọc đúng batch; không mở rộng quyền
   toàn cục để chữa một lỗi query mà chưa xác định nguyên nhân.
6. Xuất bộ dashboard và mapping; kiểm tra import lại trên môi trường kiểm thử.

Superset Embedded SDK nhúng dashboard vào ứng dụng và nhận guest token từ backend;
không dùng tài khoản quản trị trong JavaScript trình duyệt.
[Tài liệu Embedded SDK ở phiên bản 6.1.0](https://github.com/apache/superset/blob/6.1.0/superset-embedded-sdk/README.md).

### 10.3. Tích hợp nhúng và cấp token do BI phụ trách

Sidebar cung cấp mã đợt đã công bố. BI tiếp nhận mã đợt đó ở phần tích hợp Superset và thực hiện các bước dưới đây.

- Giữ ba slug hiện có trong `src/frontend/config.py`, lấy metadata dashboard và
  dataset từ API. Phân biệt ID số với embedded UUID.
- Cấp guest token với resource là dashboard UUID và RLS:

```sql
batch_id = '<batch_id đã xác thực>' AND data_origin = 'real'
```

- Áp dụng RLS cho cả chart B, lưu cache token theo dashboard + batch, làm mới token
  trước khi hết hạn. Cấu hình hiện có TTL 300 giây; kiểm tra refresh trong phiên thật.
- Nhúng bằng component SDK đang có, không đọc nội dung DOM của iframe để đoán filter.
  Cấu hình origin và CSP frame-ancestors đúng địa chỉ web khi triển khai.
- Đổi batch/dashboard tạo identity component mới, bỏ trạng thái bộ lọc cũ và query cũ.
- Nếu Embed hoặc cấp token lỗi, thông báo rõ; không thay bằng iframe đăng nhập
  thông thường có thể hiển thị dữ liệu ngoài phạm vi đợt.

### 10.4. Từ bộ lọc Superset đến nhận định Gemini

```mermaid
sequenceDiagram
    participant U as Người xem dashboard
    participant S as Dashboard Superset
    participant B as Phần tích hợp do BI phụ trách
    participant A as Phần nhận định AI
    U->>S: Áp dụng hoặc xóa bộ lọc
    S-->>B: DataMask hiện hành
    B->>S: Truy vấn theo đợt và bộ lọc với quyền guest
    S-->>B: Kết quả từ view Supabase
    B->>A: AnalysisContext kèm scope_revision
    A-->>U: Nhận định hoặc trạng thái của đúng phạm vi đang xem
```

1. Khi mở tab 1, BI tạo JSON từ view Supabase của dashboard trong đợt đã chọn. Khi chưa thao tác Superset, người dùng có thể áp dụng bộ lọc riêng cho nhận định. Hai phạm vi này có mode tương ứng là `batch_default` và `manual`.
2. Khi người dùng áp dụng native filter, BI nhận DataMask qua component nhúng, đọc bộ lọc đang có hiệu lực và truy vấn cùng guest token, dataset, điều kiện cơ sở và đợt như chart tham chiếu. Gom các thay đổi nhanh để xử lý lựa chọn cuối.
3. BI gửi JSON với mode `superset`, số mẫu, các thống kê, nguồn và giới hạn. Người phụ trách AI kiểm tra JSON, dùng cache hợp lệ hoặc gọi Gemini và hiển thị kết quả cho đúng revision. Nếu truy vấn lỗi, bộ lọc chưa hỗ trợ hoặc tập dữ liệu bị cắt, BI gửi trạng thái tương ứng để giao diện báo đúng lý do.
4. Xóa hết native filter vẫn giữ mode `superset`. Đổi đợt hoặc dashboard bắt đầu lại ở `batch_default`. Loại bỏ phản hồi từ phạm vi đã thay đổi. Chatbot và tab 2 dùng chung đợt sidebar và có điều kiện tra cứu riêng.

**D3.** BI đối soát các cờ chất lượng trên Q với định nghĩa biểu đồ và chỉ gửi metric đã xác nhận. Nếu gửi số liệu nhật ký nhập, BI đọc B bằng cùng guest token, giữ giới hạn đợt và ghi phạm vi toàn đợt trong `batch_audit`. Phần AI chỉ diễn giải metric được cung cấp. Luồng hiện có chưa tự đưa toàn bộ trường Q và số liệu B vào nhận định.

Ví dụ JSON, kiểu dữ liệu, xử lý tập rỗng/lỗi và các ca đổi phạm vi được quy định tại [hợp đồng AnalysisContext](giao_viec_ai_gemini_chatbot_va_hop_dong_du_lieu.md). API dùng để quan sát DataMask cần đối chiếu với phiên bản SDK triển khai. [Embedded SDK 6.1.0](https://github.com/apache/superset/blob/6.1.0/superset-embedded-sdk/src/index.ts).

### 10.5. Cấu hình và mã nguồn dùng để triển khai

| Thành phần | Điểm bắt đầu trong repository |
| --- | --- |
| Docker Superset, metadata DB | `src/backend/bi/docker-compose.cloud.yml` |
| Phiên bản image/driver | `src/backend/bi/superset/Dockerfile` |
| Metric/chart/layout/filter builder | `src/backend/bi/superset/build_dashboards.py` |
| Bật Embedded/allowed origins | `src/backend/bi/superset/configure_embedding.py` |
| Feature flags, guest TTL, CSP | `src/backend/bi/superset/superset_config.py` |
| Kết nối reader | `src/backend/bi/.env.reader.example`, cấu hình thật đặt phía máy chủ |
| Guest token và query cùng filter | `src/frontend/providers/superset_sync.py` |
| Component và DataMask tracker | `src/frontend/components/superset_bridge/` |
| Nhận định và trạng thái đồng bộ | `src/frontend/ui/bi_view.py`, `providers/market_report.py` |
| Danh sách slug và UI sidebar | `src/frontend/config.py`, `src/frontend/app.py` |

Trong môi trường triển khai, frontend cần `SUPERSET_URL`, `SUPERSET_USERNAME` +
`SUPERSET_PASSWORD` hoặc `SUPERSET_ACCESS_TOKEN`, cùng `GEMINI_API_KEY` và model.
Tài khoản dịch vụ Superset cần đọc metadata dashboard/dataset, CSRF và quyền cấp
guest token; guest role cần quyền đọc các dataset được nhúng.

Ví dụ lệnh **để người nhận việc chạy sau khi chuẩn bị đủ DB và dịch vụ**, từ thư
mục `nhom11-65httt` với Python của môi trường dự án:

```powershell
python src/backend/bi/superset/build_dashboards.py --mode cloud --batch-history --bootstrap --url http://localhost:8089 --user admin
python src/backend/bi/superset/configure_embedding.py --url http://localhost:8089 --user admin
```

Phải có `--mode cloud --batch-history` để dùng view lịch sử thật. Không chạy
chế độ local/synthetic rồi coi kết quả là dashboard dữ liệu thật. Trước khi chạy
builder trên dashboard đã chỉnh tay cần lưu bản export; builder có thể cập nhật
lại cấu hình chart/layout. Script `setup_bi_cloud.sh` hiện chưa tự truyền
`--batch-history`; đây là điểm người nhận việc cần điều chỉnh khi triển khai.

## 11. Số liệu chuẩn để đối soát hai đợt hiện có

Các số dưới đây được tính khi lập tài liệu từ **gói CSV sạch đã chuẩn bị**, dùng
làm chuẩn đối chiếu sau khi nhập Supabase. Chúng chưa phải kết quả kiểm thử trên
máy chủ Superset. Nếu dữ liệu được hiệu chỉnh, phải cập nhật phiên bản/checksum
và bảng chuẩn; không sửa dashboard để ép ra số cũ.

### 11.1. Tổng thể và giá

| Chỉ số, chưa áp dụng native filter | Đợt 1 · Tháng 11 | Đợt 2 · Tháng 12 |
| --- | ---: | ---: |
| Batch ID | `batch_202611_01_real` | `batch_202612_02_real` |
| Quan sát raw trong phạm vi – tab 2 | 698 | 111 |
| Tin sạch toàn đợt – D3.01 | 672 | 110 |
| Tin giá room – D1.01 / D2.01 | 650 | 106 |
| Tin có giá room hợp lệ – D1.02 / D2.02 | 650 | 106 |
| Tin giá person, nằm ngoài D1/D2 hiện tại | 22 | 4 |
| Giá thuê room trung vị – D1.03 | 3.800.000 | 3.500.000 |
| P25 – D1.04 | 2.800.000 | 2.800.000 |
| P75 – D1.05 | 4.800.000 | 4.387.500 |
| Giá/m² trung vị – D1.06 | 153.333,33 | 143.428,57 |
| Mẫu hợp lệ tính giá/m² | 649 | 106 |
| Tin giá room Cầu Giấy | 230 | 33 |
| Tin giá room Thanh Xuân | 206 | 44 |
| Tin giá room Đống Đa | 214 | 29 |

Giá/m² đối chiếu theo cột đã làm tròn 2 chữ số từng tin như view hiện tại.
Chênh lệch mẫu raw/tin sạch/room có nguyên nhân từ ETL, phát hiện trùng và cơ sở
giá, không phải tự động là lỗi dashboard.

### 11.2. Ngân sách – mẫu số giá room hợp lệ

| Ngưỡng tiền thuê tháng | Đợt 1: số tin/mẫu số | Tỷ lệ | Đợt 2: số tin/mẫu số | Tỷ lệ |
| --- | ---: | ---: | ---: | ---: |
| ≤ 2 triệu | 66 / 650 | 10,15% | 13 / 106 | 12,26% |
| ≤ 3 triệu | 217 / 650 | 33,38% | 42 / 106 | 39,62% |
| ≤ 4 triệu | 371 / 650 | 57,08% | 72 / 106 | 67,92% |
| ≤ 5 triệu | 536 / 650 | 82,46% | 92 / 106 | 86,79% |

Tỷ lệ đáp ứng phải không giảm khi tăng ngưỡng trong cùng phạm vi. Ở đợt 2,
D2.03=42, D2.04≈39,62%, D2.05=100%; D2.10 có 42 dòng trước giới hạn hiển thị.

### 11.3. Chất lượng – mẫu số toàn bộ tin sạch

| Chỉ số | Đợt 1, N=672 | Đợt 2, N=110 |
| --- | ---: | ---: |
| Thiếu giá | 0 | 0 |
| Thiếu diện tích | 1 | 0 |
| Thiếu địa chỉ | 0 | 0 |
| Thiếu quận | 0 | 0 |
| Thiếu mọi thông tin phí theo định nghĩa cờ | 340 | 67 |
| Nghi trùng theo duplicate_status=suspected | 66 | 10 |

Khi nhập sạch hoàn toàn thành công, audit dự kiến có tổng/accepted lần lượt
672/672 và 110/110, rejected=0. Vì vậy D3.04 dự kiến 100%; phải xác nhận lại từ
audit thực, không ghi cứng. Không lấy một bản phụ trùng bị loại trong ETL đợt 2
làm rejected_rows của importer nếu dòng đó không hề được đưa vào nhập.

## 12. Bộ ca nghiệm thu bắt buộc

BI tự chạy AT01–AT20 trên môi trường tích hợp và bàn giao bằng chứng. Người phụ trách AI tái hiện hành vi nhận định bằng JSON ghi nhận từ các ca này.

| Mã | Thao tác/điều kiện | Kết quả cần đạt |
| --- | --- | --- |
| AT01 | Mở phiên web mới khi cả hai đợt đã công bố | Sidebar chọn đợt 2; D1/D2 tham chiếu 106, D3 tham chiếu 110; tab raw 111 |
| AT02 | Chọn đợt 1 | D1/D2=650, D3=672; tab raw=698; tên đợt và guest token đổi đúng |
| AT03 | D1 đợt 2, chưa lọc | Median 3.500.000, P25 2.800.000, P75 4.387.500; đối chiếu query SQL |
| AT04 | D2 đợt 2, chưa lọc | 42/106 đáp ứng 3 triệu ≈39,62%; không dùng 42/110 hoặc 42/111 |
| AT05 | D1 đợt 2 chọn Cầu Giấy | Tham chiếu còn 33 tin; query AI cùng batch/quận/cơ sở giá và cùng số mẫu |
| AT06 | Chọn nhiều quận, thêm nguồn và loại phòng | IN trong từng filter, AND giữa các filter; kiểm bằng query có cùng predicate |
| AT07 | Sau AT05 xóa tất cả native filter | D1 trở về 106 tin đợt 2; AI vẫn tự động theo Superset, không dùng đợt 1 hoặc CSV |
| AT08 | Đổi đợt khi đang có filter và hội thoại | Không giữ query/token/ngữ cảnh chat cũ; dữ liệu của đợt được chọn nhất quán |
| AT09 | D3 lọc quận/nguồn/loại phòng | Chart Q thay đổi; chart B giữ toàn đợt và có caption giải thích; RLS batch vẫn hiệu lực |
| AT10 | Scope không có kết quả | Count=0, median/tỷ lệ=Chưa có dữ liệu; không gọi Gemini với số liệu giả |
| AT11 | Chặn kết nối Supabase hoặc API Superset | Có thông báo lỗi; không fallback CSV, không trình bày 0 như query thành công |
| AT12 | Guest token hết hạn khi người dùng vẫn xem trang | Token được làm mới, batch giữ nguyên; không lặp gọi API vô hạn |
| AT13 | Filter hoặc query AI không được hỗ trợ/đạt 10.000 dòng | Nhận định dừng kèm hướng dẫn; không phân tích một phần dữ liệu |
| AT14 | Query/chart ngân sách tại giá đúng 3 triệu | Đáp ứng ngưỡng 3 triệu; thuộc khoảng 3–<4 triệu ở biểu đồ phân bố |
| AT15 | So D1.06 với query từng rent/area | Median đơn giá đúng; không dùng tỷ lệ của hai median; đợt 1 có 649 mẫu |
| AT16 | Mở D3.08 và refresh sau khi cache hết hạn | Tuổi dữ liệu thay đổi theo cùng mốc đo; đơn vị giờ, không gọi là ngày đăng |
| AT17 | Truy cập qua guest, thử đổi/thêm bộ lọc batch trong request | Dữ liệu vẫn bị RLS giới hạn vào batch được backend cấp, hoặc query bị từ chối |
| AT18 | Chạy truy vấn với role reader, kiểm tra trình duyệt | Chỉ đọc view; không có mật khẩu DB/service token trong dữ liệu gửi xuống |
| AT19 | Export rồi import dashboard trên môi trường kiểm thử | Đủ dataset/metric/chart/filter; cập nhật mapping ID/UUID; nhúng lại được |
| AT20 | Có batch processing/failed/chưa công bố mới hơn | Không thay đợt mặc định hiện hành; không hiển thị dữ liệu chưa công bố |

Ca dữ liệu biên như giá NULL, diện tích NULL, số mẫu bằng 0, giá đúng ngưỡng có
thể dùng fixture riêng trên môi trường kiểm thử; không chèn dữ liệu thử vào các
đợt thật đã công bố.

Mỗi ca ghi: môi trường/phiên bản, batch và checksum, filter, query tham chiếu,
giá trị mong đợi/thực tế, ảnh hoặc log đã che bí mật, pass/fail và lỗi còn lại.
Ảnh đẹp của dashboard không thay thế đối soát query hoặc kiểm tra nhúng thực tế.

## 13. Công việc ngoài phạm vi bàn giao đợt này

Chưa bắt buộc thêm dashboard thứ tư, dự báo nhu cầu, tự huấn luyện mô hình khi mở
trang, hoặc biểu đồ xu hướng thời gian từ dữ liệu không đủ căn cứ.

Nếu làm báo cáo tuần/tháng ở bước tiếp theo, cần đặc tả riêng:

- Trục thời gian theo ngày đăng hay ngày quan sát; mốc tuần/tháng theo UTC+7.
- Đếm tin mới duy nhất theo listing_id và định nghĩa kỳ; không cộng các snapshot
  tuần thành số tin duy nhất trong tháng nếu có lặp tin.
- So sánh giá trên mẫu tương đương về nguồn, quận và cơ sở giá; ghi độ phủ kỳ.
- Native time filter cần được backend ánh xạ cùng query AI trước khi bật đồng bộ.
- Đợt 1 là kho thu thập tháng 11 còn đợt 2 là cohort theo ngày đăng tháng 12;
  không dùng ngay chênh lệch hai mẫu làm mức tăng/giảm của toàn thị trường.

## 14. Checklist bàn giao cho trưởng nhóm

- [ ] Có đủ 3 dashboard/30 thành phần và giữ đúng slug.
- [ ] Có từ điển metric, mẫu số, đơn vị, quy tắc NULL và ranh giới ngân sách.
- [ ] Dataset dùng Supabase/view theo batch thật, không dùng CSV hoặc demo synthetic.
- [ ] Số liệu đối chiếu đợt 1/2 đạt yêu cầu; giải thích được raw khác sạch khác room.
- [ ] Native filter, anchor chart, mapping ID/UUID được ghi rõ.
- [ ] Dashboard nhúng trong tab 1; đổi đợt và làm mới token hoạt động đúng.
- [ ] BI bàn giao JSON đã đối soát cho các trạng thái ở mục 5 của hợp đồng, gồm mẫu lọc và mẫu xóa lọc.
- [ ] BI xác nhận nhận định trong giao diện khớp số liệu biểu đồ và đợt hiện hành khi kiểm tra nhúng thật.
- [ ] Nguồn dữ liệu giao diện đã chuyển sang DB theo tài liệu CSDL, hoặc đánh dấu
  đầu việc còn thiếu và người phụ trách; không báo hoàn thành chỉ vì Superset đọc DB.
- [ ] Có export/import tái lập được, cấu hình mẫu không chứa bí mật và biên bản AT01–AT20.
- [ ] Ghi rõ phần đã làm, chưa làm, phụ thuộc còn chờ và cách kiểm tra lại.

## 15. Ghi nhận hiện trạng để tránh hiểu nhầm khi nhận việc

Mã nguồn đã có builder định nghĩa 30 thành phần, view theo batch, cấu hình Embed,
bridge DataMask, guest RLS và luồng nhận định. Cần người nhận việc triển khai,
rà soát và kiểm thử chúng trên Supabase/Superset thật; không mặc định chúng đã
hoạt động trên một máy chủ chỉ vì có mã trong repository.

Các khác biệt cụ thể cần xử lý khi triển khai:

- Nhãn D3.04 trong builder hiện là “Tỷ lệ nhập thành công”; đổi tên thành “Tỷ lệ
  dòng nhập hợp lệ” để khớp công thức.
- Mô tả D2 trong frontend hiện nhắc chi phí sinh hoạt, trong khi chart tính rent_only;
  sửa mô tả cho đúng phạm vi tiền thuê.
- Nhãn/mã nhóm khoảng giá, ngân sách 0/1 và mức geo cần ánh xạ sang tiếng Việt.
- Giữ anchor COUNT DISTINCT và filter metadata tương thích code đồng bộ hiện tại.
- Định nghĩa nghi trùng và các metric audit cần đối chiếu với context AI, không
  mặc định nhận định hiện đã bao quát toàn bộ dashboard D3.
- Hoàn thành provider DB và nguồn raw theo tài liệu CSDL; frontend hiện vẫn có
  luồng BatchProvider đọc CSV cục bộ.

Tài liệu này là đầu vào giao việc. Thành viên nhận việc cập nhật trạng thái và
bằng chứng nghiệm thu trong bản bàn giao triển khai sau khi thực hiện.
