# Giao việc nhận định Gemini, chatbot và hợp đồng dữ liệu với Superset

**Đặc tả bàn giao ngày 13/12/2026 · Phiên bản hợp đồng 1.0.** Mục tiêu là để người phụ trách AI phát triển và nghiệm thu phần của mình bằng JSON mẫu ngay cả khi chỉ một thành viên có quyền xem dashboard nhúng.

## 1. Ai phụ trách phần nào?

| Người phụ trách | Công việc và điểm bàn giao |
| --- | --- |
| **Một người phụ trách Superset** | Sở hữu kết nối Superset–Supabase, dataset, metric, biểu đồ, nhúng, guest token, phân quyền theo đợt, sự kiện bộ lọc và truy vấn đối soát. Người này phụ trách cả mã tích hợp ở frontend/backend liên quan đến Superset, tạo JSON `AnalysisContext` phía máy chủ và kiểm tra toàn bộ luồng trên dashboard thật. Bàn giao ví dụ JSON đã đối soát cùng bằng chứng cho AI. |
| **Người phụ trách AI/chatbot** | Nhận `AnalysisContext`, kiểm tra dữ liệu, gọi Gemini khi đủ căn cứ, quản lý cache và hiển thị nhận định dưới dashboard. Xây chatbot theo đợt, xử lý lỗi và kiểm thử bằng JSON mẫu. Chỉ cần hợp đồng này và quyền đọc dữ liệu ứng dụng dành cho chatbot. |
| **DB/ETL và giao diện chung** | DB/ETL công bố đợt sau khi dữ liệu gốc và dữ liệu sạch đã được kiểm tra, cung cấp view và phiên bản dữ liệu. Sidebar chuyển mã đợt đã chọn cho các tab và chatbot. |

Các công thức, bộ lọc và mã biểu đồ giữ theo [tài liệu Superset](giao_viec_superset_chi_so_bieu_do_va_tich_hop.md). Các bảng, view và điều kiện công bố đợt được mô tả trong [tài liệu Supabase](thiet_ke_csdl_supabase_va_chuyen_nguon_du_lieu.md).

## 2. Khi nào nhận định thay đổi?

| Sự kiện | Dữ liệu dùng cho nhận định | Hành vi dưới dashboard |
| --- | --- | --- |
| Mở phiên mới | Sidebar chọn đợt **đã công bố mới nhất**. D1/D2 lấy tin giá theo phòng, D3 lấy tất cả cơ sở giá. Cả ba chỉ lấy dữ liệu thật. | Tự hiển thị nhận định mặc định khi có dữ liệu và Gemini khả dụng, ưu tiên cache hợp lệ. Hiển thị đợt, dashboard, phạm vi và số tin. |
| Áp dụng bộ lọc riêng của phần nhận định trước lần lọc Superset đầu tiên | Giữ đợt và điều kiện cơ sở của dashboard, bổ sung lựa chọn riêng, ghi nguồn phạm vi là `manual`. | Ghi nhãn “Theo bộ lọc nhận định” và hiển thị lựa chọn. Biểu đồ vẫn thể hiện phạm vi của dashboard. |
| Người dùng áp dụng bộ lọc Superset | Chuyển sang `superset`. Thay toàn bộ lựa chọn riêng bằng **bộ lọc đang có hiệu lực** trên biểu đồ tham chiếu. | Tự phân tích sau khi áp dụng. Khóa bộ lọc riêng trong phiên bản dashboard đang xem. Sự kiện khởi tạo với bộ lọc rỗng chưa tính là thao tác của người dùng. |
| Xóa hết bộ lọc Superset | `superset` với `filters: []`, giữ đợt, dữ liệu thật và cơ sở giá. | Vẫn tự động. Ví dụ D1 đợt 2 từ Cầu Giấy 33 tin trở về 106 tin. |
| Đổi đợt hoặc dashboard | Tạo phạm vi mới theo lựa chọn sidebar và dashboard hiện hành, xóa bộ lọc cũ, bắt đầu ở `batch_default`. | Tạm ẩn nhận định cũ và tự cập nhật. Bộ lọc riêng dùng lại được trước thao tác Superset đầu tiên của phạm vi mới. |
| Đổi lựa chọn liên tiếp, tải lại component hoặc làm mới token | Gom các thay đổi nhanh, đọc trạng thái lọc cuối đã áp dụng. Gia hạn token cho cùng phạm vi giữ nguyên chế độ lọc. | Chỉ nhận kết quả thuộc lựa chọn hiện tại. Sự kiện lặp cùng phạm vi không tạo thêm lần gọi Gemini. |

Mỗi lần đổi phạm vi, ứng dụng tăng `scope_revision` trong phiên **ngay khi nhận thao tác**, trước khi truy vấn. Bỏ qua sự kiện từ component đợt/dashboard cũ. Khi truy vấn hoặc nhận định trả về, kiểm tra lại đợt, dashboard và revision hiện hành trước khi hiển thị. Trong lúc chờ, hiển thị “Đang cập nhật nhận định” để người đọc không nhầm số liệu cũ với biểu đồ mới.

## 3. Nguồn dữ liệu và cách tạo JSON

1. Máy chủ xác thực `batch_id` với danh sách đợt đã công bố trong Supabase. D1 dùng `analytics.vw_batch_market_price`, D2 dùng `analytics.vw_batch_affordability`, D3 dùng `analytics.vw_batch_listing_quality`. Các view này đọc snapshot sạch theo đợt. Tab dữ liệu gốc có tập quan sát và số lượng riêng.
2. Với `batch_default` và `manual`, bộ tạo JSON đọc view tương ứng trong Supabase bằng quyền đọc, khóa theo đợt và áp dụng điều kiện cơ sở của dashboard. Với `superset`, thành viên Superset đọc trạng thái bộ lọc đã áp dụng từ dashboard nhúng, ánh xạ theo metadata và truy vấn **cùng dataset, cùng quyền guest, cùng giới hạn đợt và điều kiện** như biểu đồ tham chiếu. Tên bộ lọc người dùng nhìn thấy không đủ để tái lập truy vấn.
3. Tính `sample_size` bằng số `listing_id` phân biệt của tập đó. Tính thống kê từ toàn bộ tập đã xác nhận. Mỗi chỉ số có mẫu số thích hợp, ví dụ tỷ lệ tin dưới ngưỡng ngân sách dùng số tin có giá hợp lệ. Nếu đầu vào chạm giới hạn đọc 10.000 dòng của luồng đọc từng dòng và chưa chứng minh đủ dữ liệu, trả `truncated`.
4. Chuyển JSON giữa hai phần **ở phía máy chủ**. Phần AI nhận thống kê, phạm vi và giới hạn diễn giải. Token, URL có thông tin xác thực, khóa API, HTML, số điện thoại và nội dung nguyên bản của tin đăng không thuộc hợp đồng. Người phụ trách AI có thể dùng cùng hàm nhận JSON cho cả dữ liệu mẫu và dữ liệu thật.

## 4. Hợp đồng JSON đầu vào · AnalysisContext 1.0

Mọi trường cấp cao nhất trong ví dụ đều bắt buộc. Tên trường và giá trị enum dùng đúng chữ hoa/thường ở bảng dưới. Phiên bản chưa hỗ trợ hoặc dữ liệu sai kiểu phải dừng trước bước gọi Gemini.

| Trường | Kiểu và ràng buộc |
| --- | --- |
| `contract_version`, `scope_revision`, `generated_at` | Lần lượt là chuỗi `"1.0"`, số nguyên dương trong phiên và thời điểm tạo JSON theo ISO 8601 có múi giờ. |
| `scope` | Object gồm `batch_id`, `batch_label`, `data_revision` (chuỗi phiên bản/checksum của lần công bố), `dashboard_slug`, `mode`, `data_origin`, `price_basis`, `filters`. `data_origin` luôn là `real`. `price_basis` là `room` cho D1/D2 và `all` cho D3. `all` biểu thị phạm vi, không phải giá trị đem so bằng trong SQL. |
| `scope.mode`, `scope.filters` | Mode là `batch_default`, `manual` hoặc `superset`. Mỗi bộ lọc là object có `column` thuộc `district`, `source_name`, `room_type`, `operator` thuộc `IN`, `NOT IN`, và `values` là mảng không rỗng các chuỗi giá trị gốc. Kết hợp các điều kiện bằng AND. Mảng bộ lọc rỗng nghĩa là không có điều kiện bổ sung. Mode mặc định luôn có mảng rỗng. |
| `provenance` | `source` là `supabase`, `superset` hoặc `fixture` (chỉ kiểm thử). `dataset` là tên đầy đủ của view. `anchor` là D1.01, D2.01 hoặc D3.01. `complete` là boolean xác nhận đã đọc đủ tập tham chiếu. |
| `status`, `error` | Trạng thái thuộc bảng mục 5. Thành công hoặc tập rỗng có `error: null`. Khi có lỗi, `error` gồm hai chuỗi `code` và `message` ngắn, có thể hiển thị an toàn. |
| `statistics` | Object gồm `sample_size` (số nguyên ≥ 0), `metrics`, `groups` và `batch_audit`. Khi chưa xác định được tập dữ liệu, toàn bộ `statistics` là `null`. |
| `limitations` | Mảng chuỗi mô tả giới hạn của mẫu, chỉ số thiếu hoặc căn cứ so sánh. |

**Biểu diễn chỉ số.** `metrics` là object với các khóa đã thỏa thuận trong bảng sau. `groups` là mảng object có `column`, `value`, `sample_size` và `metrics` tính trong riêng nhóm đó. `column` dùng cùng danh sách cột như bộ lọc. `value` là chuỗi hoặc `null` cho nhóm thiếu thông tin. Khi gửi phân nhóm theo một cột, gửi đủ các nhóm, kể cả nhóm thiếu. Chỉ số vắng mặt nghĩa là phía gửi chưa cung cấp. Giá trị `null` trong một chỉ số đã cung cấp nghĩa là chưa tính được trên mẫu này. Gemini chỉ được dẫn những chỉ số có giá trị.

| Khóa của `metrics` | Kiểu, đơn vị và phạm vi |
| --- | --- |
| `valid_price_count` | Số tin có giá hợp lệ trong tập đang tính. |
| `median_rent_vnd`, `p25_rent_vnd`, `p75_rent_vnd` | Số hoặc `null`, VND/phòng/tháng của D1/D2. Chỉ tính trên giá hợp lệ. |
| `budget_thresholds` | Mảng object gồm `threshold_vnd`, `count`, `denominator` là số nguyên và `percent` là số từ 0 đến 100 hoặc `null`. Đếm giá hợp lệ ≤ ngưỡng. Mẫu số là `valid_price_count`. Giữ tối đa hai chữ số thập phân cho tỷ lệ, mẫu số 0 trả `null`. |
| `missing_price_count`, `missing_area_count`, `missing_address_count`, `missing_district_count`, `missing_fee_info_count`, `suspected_duplicate_count` | Số nguyên từ 0 đến số tin trong tập. D3 lấy từ view chất lượng Q theo định nghĩa biểu đồ, gồm cờ nghi trùng tương ứng D3.03. |

`batch_audit` dùng riêng cho D3. Giá trị mặc định là `null`. Nếu đã đọc view `analytics.vw_import_batch_quality` bằng cùng guest và đợt, gửi object gồm `scope: "whole_batch"`, `batch_id`, `total_rows`, `accepted_rows`, `rejected_rows` (số nguyên không âm). Trên D3 các biểu đồ nhật ký nhập không chịu bộ lọc quận, nguồn và loại phòng. Phải ghi “Nhật ký nhập toàn đợt” khi dẫn số liệu này. Muốn bổ sung chỉ số khác, hai bên thống nhất tên, đơn vị và mẫu số trong hợp đồng trước khi dùng trong prompt.

### Ví dụ bàn giao cho người phụ trách AI

JSON dưới đây mô phỏng thao tác chọn Cầu Giấy trên D1 đợt 2. Các số đối chiếu lấy từ snapshot của dự án. Phiên bản dữ liệu và thời điểm trong ví dụ dùng cho kiểm thử độc lập. Khi nghiệm thu thật, người phụ trách Superset cung cấp JSON sinh từ truy vấn đã đối soát.

```json
{
  "contract_version": "1.0",
  "scope_revision": 2,
  "generated_at": "2026-12-13T17:00:00+07:00",
  "scope": {
    "batch_id": "batch_202612_02_real",
    "batch_label": "Đợt 2 · Tháng 12/2026",
    "data_revision": "fixture-dec-02-v1",
    "dashboard_slug": "phongtro-market",
    "mode": "superset",
    "data_origin": "real",
    "price_basis": "room",
    "filters": [{"column": "district", "operator": "IN", "values": ["Cầu Giấy"]}]
  },
  "provenance": {
    "source": "fixture",
    "dataset": "analytics.vw_batch_market_price",
    "anchor": "D1.01",
    "complete": true
  },
  "status": "ready",
  "statistics": {
    "sample_size": 33,
    "metrics": {"valid_price_count": 33, "median_rent_vnd": 3500000},
    "groups": [],
    "batch_audit": null
  },
  "limitations": ["Mẫu chỉ gồm tin giá theo phòng tại Cầu Giấy.", "Tin đăng phản ánh giá chào và nguồn cung quan sát được."],
  "error": null
}
```

Kết quả phù hợp với ví dụ là “Trong đợt 2, 33 tin giá theo phòng tại Cầu Giấy có giá chào trung vị 3,5 triệu đồng/phòng/tháng.” Phần so sánh khu vực và ngân sách cần nêu rõ thiếu căn cứ khi đầu vào chỉ có một quận và không có thống kê ngưỡng giá.

## 5. Trạng thái, cache và kết quả Gemini

| `status` đầu vào | Điều kiện | Xử lý tại phần nhận định |
| --- | --- | --- |
| `ready` | `complete=true`, số tin > 0, phạm vi hợp lệ | Kiểm tra các chỉ số, dùng cache đúng phạm vi hoặc gọi Gemini. |
| `empty` | Truy vấn thành công, `complete=true`, số tin = 0 | “Không có tin phù hợp với bộ lọc trong đợt này.” Không gọi Gemini. |
| `unavailable` | Lỗi đọc dữ liệu, token, mất kết nối hoặc không xác thực được phạm vi | `complete=false`, `statistics=null`. Báo “Chưa lấy được dữ liệu cho phạm vi đang xem. Vui lòng thử lại.” |
| `unsupported_filter` | Có bộ lọc, khoảng thời gian, toán tử hoặc phạm vi biểu đồ chưa ánh xạ được | `complete=false`, `statistics=null`. Đề nghị bỏ bộ lọc chưa hỗ trợ. |
| `truncated` | Tập đọc chưa đủ | `complete=false`, `statistics=null`. Đề nghị thu hẹp bộ lọc. |

**Kiểm tra trước khi gọi.** Đối chiếu phiên bản, đợt, dashboard, view, biểu đồ tham chiếu, mode và nguồn. Trong môi trường thật, mode `superset` yêu cầu nguồn `superset`, hai mode còn lại dùng `supabase`. Đối chiếu cỡ mẫu với số đếm, mẫu số và tỷ lệ. Từ chối payload sai phạm vi, sai kiểu, số âm trái định nghĩa, NaN hoặc vô cực. Khi truy vấn bộ lọc thất bại, giữ nguyên lựa chọn đang xem và hiển thị trạng thái lỗi. Chỉ thử lại đúng phạm vi đó.

**Cache.** Khóa gồm phiên bản hợp đồng, đợt và phiên bản dữ liệu, dashboard, mode, điều kiện cố định, bộ lọc đã chuẩn hóa, thống kê, giới hạn diễn giải, phiên bản prompt và model. Chuẩn hóa thứ tự các điều kiện và giá trị trước khi so khóa. Thời điểm gửi và revision của thao tác dùng để điều phối, không tham gia khóa. Chỉ lưu nhận định đã vượt kiểm tra. Khi lấy từ cache, gắn lại revision của yêu cầu hiện hành.

**Chỉ dẫn cho Gemini.** “Viết nhận định tiếng Việt cho người đọc báo cáo thị trường. Tóm tắt tối đa hai câu, nêu đợt, phạm vi, cỡ mẫu. Dùng đúng chỉ số, đơn vị và mẫu số được cung cấp. Chỉ so sánh các nhóm có số liệu tương ứng. Với nội dung thiếu căn cứ, nói ngắn gọn dữ liệu nào còn thiếu. Tin chào thuê chỉ cho biết nguồn cung quan sát được và giá chào. Muốn kết luận về nhu cầu thuê hay xu hướng theo thời gian cần dữ liệu đo tương ứng.” Gửi chỉ dẫn ở phần hướng dẫn mô hình và gửi các số liệu đã kiểm tra ở phần dữ liệu.

**Đầu ra.** Giữ năm trường mà giao diện nhận định sử dụng. `summary` là chuỗi. `key_findings`, `regional_comparison`, `budget_analysis`, `data_limitations` là bốn mảng chuỗi. Mỗi phần có ít nhất một ý hoặc một câu nêu giới hạn. Phần AI kiểm tra đủ trường, số liệu và căn cứ trước khi hiển thị. Máy chủ gắn thông tin đợt, bộ lọc và revision từ yêu cầu. Khi thiếu khóa, quá hạn, hết hạn mức hoặc phản hồi không hợp lệ, hiển thị “Chưa tạo được nhận định cho phạm vi này. Vui lòng thử lại sau.” Không dùng nhận định của đợt khác hoặc tự lặp yêu cầu khi giao diện vẽ lại.

## 6. Chatbot dùng dữ liệu nào?

- Chatbot ở góc dưới bên phải dùng **đợt đang chọn ở sidebar**. Repository của ứng dụng đọc view tin sạch trong Supabase với `batch_id` đã xác thực, sau đó thu hẹp theo điều kiện trong câu hỏi. Ví dụ, câu hỏi “Có bao nhiêu tin giá theo phòng không quá 3 triệu trong đợt 2?” dùng mẫu giá theo phòng, kể cả khi dashboard đang lọc riêng Cầu Giấy. Native filter chỉ tự đồng bộ phần nhận định. Với câu hỏi mơ hồ như “ở đây thì sao?”, hỏi lại khu vực hoặc điều kiện cần tra.
- Tính số liệu từ truy vấn có tham số với các trường được hỗ trợ. Nếu cần dẫn chứng, chỉ chọn tin thuộc cùng phạm vi. Khi đổi đợt, bắt đầu lại ngữ cảnh hội thoại. Hiển thị tên đợt cạnh chatbot để người đọc biết câu trả lời dùng dữ liệu nào.
- Chỉ dẫn cho chatbot: “Trả lời bằng tiếng Việt trong 1–3 câu, dùng số liệu và dẫn chứng được cấp cho đợt hiện tại. Nếu thiếu dữ liệu hoặc dịch vụ lỗi, trả lời tối đa hai câu, nêu lý do và một thao tác phù hợp nếu có. Phân biệt kết quả rỗng với truy vấn thất bại.”

| Tình huống | Ví dụ câu trả lời |
| --- | --- |
| Có số liệu đã kiểm tra dù Gemini tạm lỗi | “Theo thống kê đợt 2, 42/106 tin giá theo phòng có giá không quá 3 triệu đồng/tháng (39,62%).” Gắn nhãn nguồn thống kê trực tiếp. |
| Supabase lỗi | “Chưa truy cập được dữ liệu của đợt này. Bạn có thể thử lại sau.” |
| Truy vấn thành công, mẫu rỗng | “Đợt này chưa có tin khớp điều kiện bạn hỏi.” |
| Hỏi nhu cầu thuê thực tế | “Dữ liệu đợt này ghi nhận tin chào thuê. Để đo nhu cầu thuê cần thêm lượt hỏi thuê hoặc giao dịch.” |
| Gemini lỗi và không có số liệu đủ để trả lời trực tiếp | “Chatbot tạm thời chưa tạo được câu trả lời. Bạn có thể thử lại sau.” |

## 7. Bàn giao và nghiệm thu

| Người thực hiện | Ca kiểm tra và bằng chứng cần bàn giao |
| --- | --- |
| **Superset · trên hệ thống thật** | Với hai đợt đã công bố, mở phiên mới và đối chiếu đợt 2. D1/D2 có 106 tin giá theo phòng, D3 có 110 tin sạch, tab gốc có 111 quan sát. Chọn Cầu Giấy trên D1 còn 33, xóa lọc trở lại 106 trong mode `superset`. Đổi sang đợt 1, D1 có 650 tin. Lưu JSON, bộ lọc và kết quả biểu đồ tham chiếu ở từng bước. |
| **Superset · trên hệ thống thật** | Đối chiếu lọc nhiều giá trị, lọc loại trừ, lọc cho mẫu rỗng, query lỗi, bộ lọc ngoài hợp đồng và hết hạn token. Xác nhận D3 lọc phần tin đăng trong khi nhật ký vẫn thuộc toàn đợt. Cung cấp JSON mẫu cho từng trạng thái ở mục 5 và biên bản kiểm tra nhúng theo tài liệu Superset. |
| **AI · kiểm thử độc lập** | Dùng JSON mục 4 kiểm tra câu trả lời 33 tin và 3,5 triệu. Thử thiếu metric, mẫu số 0, JSON sai kiểu, lỗi Gemini, cache trùng và kết quả cũ về sau kết quả mới. Kiểm tra tập rỗng và lỗi dữ liệu đều không phát sinh lần gọi Gemini. |
| **AI · chatbot** | Kiểm tra câu hỏi theo đợt, điều kiện trong câu hỏi, lỗi truy vấn, câu hỏi ngoài khả năng dữ liệu và đổi đợt giữa hội thoại. Với đợt 2, xác nhận mẫu số 106 của câu hỏi ngân sách và cách báo lỗi ngắn ở mục 6. |

Người phụ trách Superset xác nhận biểu đồ nhúng, JSON và nhận định thực tế khớp nhau trên môi trường triển khai. Người phụ trách AI có thể nhận lỗi tái hiện kèm JSON đã loại thông tin xác thực và trả lại kết quả đã kiểm tra mà không cần tài khoản Superset.
