# Chatbot CSV và ChromaDB local

Chatbot đọc `data/batches/november_2026_01/listings.csv` và
`data/batches/december_2026_02/listings.csv` thông qua catalog và manifest hiện có.
Hai tệp chuẩn hóa có 672 và 110 bản ghi. Mỗi bản ghi CSV là một chunk, giữ các
trường và giá trị gốc. `csv.DictReader` đọc tiêu đề làm tên trường và xử lý cả BOM,
dấu phẩy, ký tự xuống dòng trong ô. Tiêu đề không trở thành một chunk.

## Luồng xử lý

1. Kiểm tra manifest và checksum CSV của các đợt `ready`, `real` trong catalog.
2. Tạo 782 chunk, gắn mã đợt, nhãn đợt, mã tin, số bản ghi và đường dẫn CSV.
3. Dùng `paraphrase-multilingual-MiniLM-L12-v2`, revision
   `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`, để embedding tại máy chủ ứng dụng.
   Với bản ghi dài, chia thành các cửa sổ token trong lúc tính embedding rồi lấy
   trung bình có trọng số và chuẩn hóa thành một vector cho bản ghi đó.
4. Lưu vector, chunk và metadata vào ChromaDB tại `.runtime/chroma/`.
5. Embedding câu hỏi bằng cùng encoder, truy vấn 8 vector gần nhất theo cosine.
   ChromaDB dùng HNSW với `space=cosine`, trả khoảng cách `1 - cosine_similarity`.
   Giao diện hiển thị độ tương đồng cùng dẫn chứng. Với tập nhỏ hơn 8 tin, trả số tin có sẵn.
6. Gửi câu hỏi, lịch sử gần nhất và 8 chunk cho Gemini qua cấu hình `GEMINI_MODEL`
   và `GEMINI_API_KEY` dùng chung với phần nhận định thị trường. Mô hình sinh câu trả lời
   được chọn là `gemini-3.5-flash-lite`, đã gọi thành công qua cả hai luồng bằng dữ liệu
   kiểm thử tự tạo ngày 14/12/2026.

Sidebar, bộ lọc Superset và bộ lọc nhận định giữ phạm vi riêng. Chatbot tìm trên cả
hai tệp CSV. Mỗi dẫn chứng ghi rõ đợt. Prompt trong
`src/frontend/providers/csv_chat_service.py` yêu cầu trả lời tiếng Việt, trích dẫn
`[1]` đến `[8]`, nói rõ khi thiếu chứng cứ và giữ riêng giá theo phòng/người.
Các câu hỏi cần thống kê toàn đợt được hướng tới phần phân tích thị trường.
Tám tin truy xuất là mẫu theo tương đồng, nên cần ghi cỡ mẫu nếu tính số liệu từ chúng.

## Cài đặt và tạo chỉ mục

Chạy từ thư mục `nhom11-65httt` bằng môi trường Python của dự án.

```powershell
..\.venv\Scripts\python.exe -m pip install -r src/frontend/requirements.txt
..\.venv\Scripts\python.exe scripts/build_chatbot_index.py --download-model
..\.venv\Scripts\python.exe -m streamlit run src/frontend/app.py
```

Sau khi mô hình đã được tải, chạy lại `build_chatbot_index.py` để dùng model cache
local. Việc tạo chỉ mục không gọi Gemini. Website chỉ mở chỉ mục đã tạo. Nếu CSV
hoặc encoder thay đổi, chạy lại lệnh tạo chỉ mục trước khi hỏi đáp.

Các biến tùy chọn đặt trong `src/.env`.

```dotenv
CHATBOT_CHROMA_PATH=
CHATBOT_EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
CHATBOT_EMBEDDING_REVISION=e8f8c211226b894fcb81acc59f3b34ba3efd5f42
```

Để trống `CHATBOT_CHROMA_PATH` sẽ dùng đường dẫn mặc định tuyệt đối trong dự án.
Nếu đổi model, cấu hình cả model và revision tương ứng, tải model rồi tạo lại chỉ mục.
Ứng dụng tải model từ cache local khi xử lý câu hỏi.

Tên collection bao gồm mã băm nội dung CSV, metadata đợt, phiên bản serializer,
model và revision. Lệnh build có khóa liên tiến trình, tiếp tục phần còn thiếu sau
khi gián đoạn và đánh dấu `ready` sau khi đối soát toàn bộ ID. Chạy lại với cùng dữ
liệu giữ nguyên số vector. Các collection cũ được giữ để phục hồi, chỉ mục hiện tại
được xác định lại theo dữ liệu nguồn mỗi lần truy vấn.

## Kiểm thử

```powershell
..\.venv\Scripts\python.exe -m pytest src/frontend/checks/test_csv_chatbot.py -q
$env:RUN_CHATBOT_LOCAL_INTEGRATION='1'
..\.venv\Scripts\python.exe -m pytest src/frontend/checks/test_csv_chatbot.py -q
```

Kiểm thử dùng ChromaDB local, đối chiếu cosine với phép tính trực tiếp, kiểm tra
khởi động lại, tạo chỉ mục lặp, thay đổi corpus/model, lỗi tạo chỉ mục và prompt.
Biến tích hợp bật kiểm tra encoder thật trên chỉ mục 782 tin đã tạo. Gemini được
giả lập trong kiểm thử tự động. Chỉ khi gửi câu hỏi trên giao diện, các chunk được
truy xuất mới được chuyển đến Google Gemini để sinh câu trả lời.

Ngày 14/12/2026, bộ kiểm thử tổng hợp đạt **131 passed**, bao gồm encoder local thật,
đối soát top 8 với cosine tính trực tiếp, ChromaDB lưu trên đĩa, UI hỏi đáp/đổi đợt,
Supabase chỉ đọc và Superset/Gemini giả lập. Chỉ mục local đã được tạo đủ 782 vector.

Tài liệu API tham khảo cho [cấu hình cosine của ChromaDB](https://docs.trychroma.com/docs/collections/configure)
và [SentenceTransformer](https://sbert.net/docs/package_reference/sentence_transformer/model.html).
