# Kế hoạch tái cấu trúc cổng phân tích thị trường phòng trọ

## Phạm vi dữ liệu và giao diện

Đợt cào đã công bố là đơn vị chọn dữ liệu trên website. Khi mở phiên mới, sidebar chọn đợt có `batch_no` lớn nhất trong `analytics.vw_available_batches`. Người dùng có thể chọn lại đợt cũ và tiếp tục làm việc trên đợt đó khi chuyển tab.

| Thành phần | Dữ liệu mặc định | Khi người dùng lọc |
| --- | --- | --- |
| Tab **Phân tích và nhận định thị trường**, phần biểu đồ | Dashboard Superset giới hạn ở đợt trên sidebar | Bộ lọc trong dashboard cập nhật các biểu đồ theo cấu hình Superset |
| Cùng tab, phần nhận định AI | Toàn bộ tin chuẩn hóa của đợt trên sidebar | Bộ lọc riêng của AI xác định mẫu tính KPI và nội dung gửi Gemini |
| Tab **Dữ liệu gốc** | Các quan sát gốc thuộc đợt trên sidebar | Nguồn, quận và từ khóa áp dụng cho bảng, chi tiết và kết quả xuất |
| Nút **🤖** ở góc dưới bên phải của cả hai tab | Chatbot tìm trên dữ liệu của tất cả đợt đã công bố | Câu hỏi có thể chỉ rõ đợt, quận, giá hoặc yêu cầu so sánh. Cụm “đợt đang xem” được giải nghĩa theo sidebar tại thời điểm gửi câu hỏi |

Trong kế hoạch này, “tất cả dữ liệu” của chatbot gồm tin chuẩn hóa, quan sát gốc và thông tin đợt đã công bố cho người xem. Liên kết tin với bản gốc giúp chatbot trích dẫn nguồn. Cùng một tin xuất hiện ở hai đợt cần giữ hai lần quan sát để trả lời câu hỏi về thay đổi theo đợt.

## Các bước triển khai

### 1. Chốt quy tắc chọn đợt và quản lý trạng thái

Tái sử dụng bộ chọn đợt và repository trong `src/frontend/app.py` và `src/backend/bi/batch_repository.py`. Tạo ca kiểm thử cho phiên mới, người dùng chọn đợt cũ, đợt mới được công bố khi phiên đang mở và đợt đang xem bị thu hồi. Giữ cách yêu cầu chọn lại khi đợt cũ bị thu hồi.

Sửa `reset_batch_scope` để việc đổi đợt cập nhật dashboard, đưa bộ lọc AI và dữ liệu gốc về mặc định và gỡ nhận định cũ khỏi màn hình. Lịch sử chat thuộc phiên hội thoại. Mỗi câu trả lời ghi lại các đợt thực tế đã dùng.

**Nghiệm thu.** Với hai đợt hiện tại, phiên mới mở ở đợt 2. Sau khi chọn đợt 1, chuyển tab vẫn hiển thị đợt 1. Việc đổi đợt giữ được cuộc hội thoại đang mở.

### 2. Một dashboard Superset với ba góc phân tích

Website nhúng dashboard `phongtro-market`. Bố cục dashboard có ba tab native
Giá thuê, Khả năng chi trả và Chất lượng dữ liệu, chứa tổng cộng 30 chart.
Bộ chọn chủ đề trên Streamlit được bỏ. Sidebar chỉ xác định đợt, còn việc chuyển
các góc phân tích thực hiện trong Superset. Guest token khóa `batch_id` và
`data_origin='real'` trên cả bốn dataset P/A/Q/B.

**Nghiệm thu.** Chuyển ba tab giữ cùng UUID và phạm vi đợt. Lọc Cầu Giấy rồi xóa
filter cập nhật P/A/Q, nhật ký B giữ phạm vi toàn đợt. Các thao tác trên Superset
giữ KPI và bộ lọc AI độc lập. Xem [bàn giao Superset](ban_giao_superset.md).

### 3. Tạo luồng nhận định AI trực tiếp từ Supabase

Đọc `analytics.vw_listing_by_batch` theo đợt đã chọn. Đặt bộ lọc quận, nguồn, loại phòng và cơ sở giá ngay trong phần nhận định. Mặc định lấy toàn đợt. Tận dụng `build_report_context` trong `src/frontend/providers/market_report.py` để tính số tin, số giá hợp lệ, trung vị, P25/P75, tỷ lệ tin trong từng ngưỡng ngân sách và tỷ lệ thiếu dữ liệu. Tính riêng giá theo phòng và theo người. Nếu có số liệu đối soát nhập, ghi rõ phạm vi toàn đợt.

Hiện bộ lọc và cỡ mẫu trước nút **Tạo nhận định**. Khi người dùng bấm, gửi Gemini một bản thống kê gồm đợt, phiên bản dữ liệu, điều kiện lọc, KPI, đơn vị và mẫu số. Ô lọc thay đổi sẽ cập nhật KPI và gỡ bản nhận định cũ khỏi phạm vi đang hiển thị. Với mẫu rỗng, hiển thị 0 tin và dừng trước bước gọi API. Với lỗi Gemini, giữ bảng KPI và hiển thị trạng thái để người dùng có thể thử lại. Khóa lưu kết quả bao gồm đợt, phiên bản, bộ lọc, KPI, phiên bản prompt và model.

**Nghiệm thu.** Đợt 2 mặc định có 110 tin chuẩn hóa. Nhóm giá theo phòng có 106 tin, giá trung vị 3.500.000 đồng/tháng. Khi chọn riêng một quận, đối chiếu KPI với truy vấn SQL cùng điều kiện. Đổi bộ lọc AI giữ nguyên trạng thái biểu đồ.

### 4. Chatbot CSV và ChromaDB local

Theo thiết kế cập nhật, chatbot dùng hai tệp `listings.csv` chuẩn hóa. Mỗi bản ghi
là một chunk, bỏ dòng tiêu đề khỏi tập chunk. Mô hình embedding đa ngôn ngữ chạy
local, lưu vector và nguồn dẫn chứng trong ChromaDB. Câu hỏi được embedding bằng
cùng encoder, lấy 8 kết quả gần nhất theo cosine rồi đưa vào prompt cho Gemini.
Gemini dùng chung `GEMINI_MODEL` với phần nhận định thị trường.

Prompt yêu cầu trả lời có trích dẫn và ghi rõ phạm vi dữ liệu truy xuất. Câu hỏi
cần thống kê toàn đợt được hướng tới phần phân tích. Cùng một tin xuất hiện ở hai
đợt giữ hai lần quan sát với mã đợt riêng.

**Nghiệm thu.** Chỉ mục có 782 vector từ 672 và 110 tin. Khởi động lại vẫn mở được
chỉ mục local, chạy lại build giữ nguyên số vector. Kiểm tra top 8 bằng cosine và
đối soát tệp CSV, đợt, mã tin của từng dẫn chứng. Xem [hướng dẫn triển khai](chatbot_csv_chroma.md).

### 5. Hoàn thiện bố cục và tương tác

Giữ sidebar chọn đợt ở bên trái. Trong tab **Phân tích và nhận định thị trường**, đặt dashboard ở trên, bộ lọc AI, bảng KPI và nhận định ở dưới. Tab **Dữ liệu gốc** tái sử dụng bộ lọc, phân trang, xem chi tiết và xuất dữ liệu hiện có. Dùng lại cửa sổ chat nổi trong `src/frontend/ui/rag_chat_view.py`, đổi nút mở thành 🤖, ghi rõ phạm vi tra cứu và hiển thị đợt bên cạnh dẫn chứng.

**Nghiệm thu.** Cả hai tab đều mở được cùng cuộc hội thoại. Kiểm tra nút chat ở góc phải dưới trên máy tính và màn hình hẹp, mở bằng bàn phím và đóng xong có thể tiếp tục thao tác trên tab đang xem.

### 6. Kiểm thử tích hợp và bàn giao

| Kịch bản | Kết quả cần đạt |
| --- | --- |
| Chuyển từ đợt 2 sang đợt 1 | Dashboard và KPI nhận đúng mã đợt. Tab gốc đổi từ 111 sang 698 bản ghi khi chưa lọc |
| Lọc lần lượt ở biểu đồ, nhận định và bảng gốc | Chỉ thành phần sở hữu bộ lọc thay đổi. Kiểm tra cả trường hợp xóa bộ lọc |
| Người dùng bấm tạo nhận định | Gemini giả lập nhận đúng JSON KPI của mẫu đã chọn. Kiểm tra số lần gọi khi đổi tab, đổi bộ lọc hoặc mẫu bằng 0 |
| Chatbot tìm tin và trả lời câu hỏi thống kê | Dẫn chứng tìm được bằng ngữ nghĩa khớp nguồn. Câu trả lời nêu phạm vi 8 tin truy xuất và trích dẫn đúng CSV, kể cả tin xuất hiện ở cả hai đợt |
| Công bố, cập nhật hoặc thu hồi một đợt trong dữ liệu kiểm thử | Lần truy cập mới chọn đúng đợt. Chỉ mục cập nhật đúng phần thay đổi. Kết quả chat mới chỉ dẫn về các đợt còn công bố |
| Superset hoặc Gemini tạm thời gián đoạn | Người dùng vẫn xem được dữ liệu gốc và KPI khi Supabase hoạt động |

Chạy kiểm thử tự động với Superset và Gemini giả lập, đối chiếu số liệu bằng truy vấn chỉ đọc trên Supabase. Bàn giao cho thành viên Superset danh sách view, cấu hình nhúng và kịch bản chuyển đợt. Nghiệm thu dashboard nhúng trên dịch vụ thật khi nhóm có máy chủ Superset. Ghi kết quả gọi Gemini thật thành một mục riêng khi thực hiện kiểm thử dịch vụ.
