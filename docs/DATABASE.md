# Dữ liệu nghiệp vụ và chỉ mục truy xuất

Bản thiết kế dữ liệu ở mức logic dựa trên mục 3.2–3.4 và 4 của [AICourse.md](AICourse.md). Truy cập kho dữ liệu qua Repository theo [kiến trúc backend](ARCHITECTURE.md).

## 1. Phân bổ dữ liệu theo kho lưu trữ

| Nơi lưu trữ | Dữ liệu và vai trò |
| --- | --- |
| PostgreSQL | Tài khoản, nhóm đọc, phiên, mật khẩu và mã đặt lại đã băm, câu hỏi chờ làm rõ, bản ghi tài liệu và phiên bản, tác vụ nạp, nội dung chunk, nhật ký quản trị và phản hồi. Phiên bản lưu đường dẫn tương đối đến tệp nguồn trong `uploads/`. PostgreSQL xác định quyền đọc, phiên bản đã công bố và hiệu lực. |
| Thư mục `uploads/` trên máy chạy backend | Lưu nội dung tệp PDF, DOCX và TXT gốc. Backend dùng đường dẫn từ bản ghi phiên bản để đọc tệp tương ứng. |
| ChromaDB Persistent | Vector embedding, `chunk_id` và `version_id` trong metadata. `version_id` là mã duy nhất toàn kho của phiên bản. Dùng độ đo cosine cho truy xuất Dense. |
| Chỉ mục BM25 | Giữ trong bộ nhớ của worker. Dựng từ nội dung chunk và `version_id` trong PostgreSQL. Dùng cùng `chunk_id` để hợp nhất với ChromaDB. |

Tập phát triển và tập kiểm thử được quản lý riêng dưới dạng dữ liệu đánh giá của dự án. Thiết kế bảng và cấu hình thời hạn phiên được chốt trước triển khai. [Hợp đồng API](API.md), [bảo mật](SECURITY.md)

Quy mô dự kiến gồm 30–50 văn bản, 500–1.500 trang và 2.000–6.000 chunk. Ưu tiên quy chế đào tạo, học phí/học bổng, thủ tục hành chính và thông báo từ PTIT. Rà soát đơn vị ban hành, hiệu lực và quyền sử dụng. Đối chiếu bảng biểu quan trọng, nhất là học phí, với bản gốc sau khi trích xuất hoặc chuẩn hóa.

## 2. Tiền xử lý và chia đoạn

- Đọc PDF có lớp văn bản, DOCX và TXT. Chuẩn hóa Unicode tiếng Việt, bỏ nhiễu và khoảng trắng dư, giữ nguyên số liệu, mã văn bản, điều khoản và thông tin định vị nguồn.
- Ưu tiên ranh giới đoạn, dòng và câu. Dùng kích thước 500–800 ký tự, chồng lắp 100–150 ký tự và chọn giá trị cụ thể trên tập phát triển.
- Tách bảng học phí trước khi chia văn bản. Mỗi chunk chứa một hoặc vài dòng nguyên vẹn và lặp lại tiêu đề cột, đơn vị tiền và chú thích áp dụng. Giữ khóa, hệ hoặc năm học ghi trên bảng, tên bảng và vị trí nguồn. Nếu không xác định được cột hoặc đơn vị, đối chiếu và chuẩn hóa bản trích xuất trước khi công bố.
- BM25 chuẩn hóa Unicode và chữ hoa/thường nhất quán cho câu hỏi và tài liệu. Tách văn bản tiếng Việt theo khoảng trắng và dấu câu, giữ dấu tiếng Việt. Nhận diện và giữ trọn số hiệu có ký tự phân cách như `123/QĐ-HV` thành một token trước khi tách phần còn lại.
- Dùng cùng cấu hình mô hình embedding cho tài liệu và truy vấn trong một chỉ mục. Nếu đổi mô hình hoặc cấu hình ảnh hưởng vector, xây lại chỉ mục tương ứng trước khi dùng để trả lời.

## 3. Siêu dữ liệu và trích dẫn

| Đối tượng | Trường logic |
| --- | --- |
| Tài liệu | `doc_id`, danh sách nhóm được đọc, trạng thái gỡ và thông tin người thao tác. |
| Phiên bản tài liệu | `version_id`, `doc_id`, `version`, danh sách khóa áp dụng (rỗng nếu áp dụng chung), `effective_date`, `expires_on` nếu có, trạng thái công bố, `file_hash`, đường dẫn tương đối đến tệp đã duyệt trong `uploads/`, tên tài liệu, đơn vị ban hành và nguồn gốc. |
| Tác vụ nạp | `job_id`, phiên bản, người yêu cầu, mốc thời gian và mã lỗi. Trạng thái nội bộ gồm chờ, đang chạy, sẵn sàng và lỗi. API ánh xạ chờ và đang chạy thành `processing`. |
| Chunk | `chunk_id`, `chunk_index`, văn bản và tham chiếu phiên bản. Lưu số trang, chương/mục hoặc vị trí gốc khi có. Quyền đọc và hiệu lực lấy từ tài liệu và phiên bản. |
| Trích dẫn | Mã `[n]` liên kết với `chunk_id` của đúng phiên bản. Hiển thị tiêu đề, đoạn trích, ngày hiệu lực, ngày kết thúc nếu có và vị trí nguồn. |
| Câu trả lời và đánh giá | `answer_id` gắn người nhận, mã yêu cầu, định danh nguồn và cấu hình trả lời. Mỗi người nhận có một đánh giá có thể cập nhật. |
| Hồ sơ sinh viên | `cohort` tùy chọn, do Admin nhập hoặc cập nhật. Hồ sơ cung cấp khóa mặc định cho hỏi đáp, độc lập với nhóm đọc. |
| Câu hỏi chờ làm rõ | `clarification_id` khó đoán, chủ tài khoản, câu hỏi đã lọc dữ liệu cá nhân, trường cần bổ sung, thời hạn và tình trạng xử lý. Xóa nội dung khi hoàn tất hoặc hết hạn. |

`doc_id` giữ ổn định khi cập nhật cùng văn bản. Cặp `doc_id` và `version` định danh một phiên bản. `chunk_id` duy nhất cho đoạn trong phiên bản. Với DOCX/TXT hoặc tệp không có số trang ổn định, dùng chương/mục hoặc vị trí đoạn thay cho số trang suy đoán.

## 4. Công bố và gỡ phiên bản

- So hash theo cặp `doc_id` và `version` trước khi lập chỉ mục. Nạp lặp cùng phiên bản, nội dung và metadata dùng lại tác vụ đang chạy hoặc kết quả đã sẵn sàng. Cùng phiên bản với hash khác trả xung đột. Chỉnh metadata và khôi phục có thao tác riêng.
- Lưu tác vụ bền vững trong PostgreSQL trước khi phản hồi nhận nạp. Khi chạy lại tác vụ lỗi, dùng lại định danh phiên bản và chunk để tránh ghi trùng. Cho một tác vụ xử lý mỗi phiên bản tại một thời điểm. Khi cả hai chỉ mục sẵn sàng, cập nhật trạng thái phiên bản và tác vụ trong một giao dịch PostgreSQL. `ready` xác nhận nạp xong, còn khả năng xuất hiện trong truy xuất phụ thuộc ngày hiệu lực và trạng thái tài liệu.
- Một luồng nạp chuyển tác vụ chờ sang đang chạy bằng giao dịch. Khi khởi động, sau khi tiến trình trước đã dừng, đưa tác vụ còn đang chạy về hàng chờ và giữ nguyên `job_id`. Kiểm tra lại tệp tạm hoặc tệp đã di chuyển sang kho nguồn, ghi lại các đoạn và vector theo định danh ổn định. Nếu tệp cần thiết đã mất, đánh dấu `failed`. Bản chưa hoàn tất tiếp tục bị loại khỏi truy xuất. Nếu mở rộng sang nhiều tiến trình, nhận tác vụ bằng `SELECT ... FOR UPDATE SKIP LOCKED` và xác định tác vụ mất chủ trước khi đưa lại vào hàng chờ.
- Tính hiệu lực theo ngày tại Việt Nam. `effective_date` là ngày đầu được áp dụng. `expires_on` là ngày đầu ngừng áp dụng và phải sau `effective_date`. Thông báo có thời hạn phải có `expires_on`.
- Xác định khóa từ câu hỏi nếu người dùng nêu rõ, sau đó dùng khóa trong hồ sơ làm mặc định. Chỉ hỏi bổ sung khi việc xác định phạm vi ảnh hưởng kết quả và cả hai nguồn thông tin đều thiếu hoặc câu hỏi tự mâu thuẫn. Với một khóa xác định, ưu tiên phạm vi riêng đã đến ngày hiệu lực, xét phạm vi chung nếu chưa có bản riêng đến hiệu lực. Hệ đào tạo và năm học bổ sung khi kho tài liệu thực tế cần.
- Trong mỗi phạm vi, lấy bản đã công bố có `effective_date` gần nhất và không sau ngày đang xét. Hai bản của cùng tài liệu có danh sách khóa giao nhau hoặc cùng là phạm vi chung không được có cùng ngày bắt đầu. Sau khi bản được chọn hết hạn, không tự quay lại bản cũ hoặc phạm vi chung. Bản có hiệu lực trong tương lai và bản cũ nạp muộn đều giữ đúng vị trí theo ngày.
- Admin được sửa metadata trên phiên bản hiện có. Xác thực lại ngày và quyền liên quan trước khi ghi, rồi ghi nhật ký. Thay đổi nội dung tệp cần một phiên bản khác. Khi gỡ tài liệu, đánh dấu cả `doc_id` bị gỡ để loại mọi phiên bản khỏi truy xuất và endpoint tệp. Tác vụ đang chạy có thể kết thúc nhưng điều kiện gỡ vẫn có hiệu lực.
- Giữ tệp đã duyệt, chunk và vector trong thời gian tài liệu ở trạng thái đã gỡ. Khôi phục là đổi trạng thái trong PostgreSQL sau khi kiểm tra dữ liệu còn nguyên. Nếu thiếu dữ liệu, giữ trạng thái đã gỡ và báo xung đột. Tính lại hiệu lực khi tài liệu trở lại.
- PostgreSQL trả tập `version_id` đủ điều kiện về quyền, trạng thái, hiệu lực và phạm vi. Dense lọc metadata `version_id` bằng `$in` với danh sách mã cùng kiểu dữ liệu. BM25 chỉ xếp hạng các đoạn thuộc cùng tập phiên bản. Giữ `chunk_id` để hợp nhất và tra nguồn. Bản đầu tra toàn bộ nguồn đủ điều kiện. Lượt bổ sung chỉ tăng số ứng viên. [Bộ lọc ChromaDB](https://cookbook.chromadb.dev/core/filters/#in-in)
- Dựng BM25 khi khởi động và khi công bố phiên bản làm thay đổi tập chunk đã lập chỉ mục. Chuẩn bị bản chỉ mục mới trước khi công bố và đồng bộ việc chuyển phiên bản với việc hoán đổi chỉ mục, để câu hỏi chỉ dùng bộ dữ liệu nhất quán. Với thay đổi chỉ ở quyền, ngày hiệu lực hoặc trạng thái gỡ, áp dụng lại bộ lọc PostgreSQL trên chỉ mục hiện có. Kiểm tra lại quyền và trạng thái nguồn trước khi gửi câu trả lời hoặc phục vụ tệp. [Quy tắc truy xuất](WORKFLOW.md#2-luồng-hỏi-đáp-trực-tuyến)
