# Dữ liệu nghiệp vụ và chỉ mục truy xuất

Bản thiết kế dữ liệu ở mức logic dựa trên mục 3.2–3.4 và 4 của [AICourse.md](AICourse.md). Truy cập kho dữ liệu qua Repository theo [kiến trúc backend](ARCHITECTURE.md).

## 1. Phân bổ dữ liệu theo kho lưu trữ

| Nơi lưu trữ | Dữ liệu và vai trò |
| --- | --- |
| PostgreSQL | Tài khoản, phiên, mật khẩu đã băm, nhóm tài liệu, câu hỏi chờ làm rõ, lịch sử hỏi đáp, bộ đếm theo ngày, tài liệu, phiên bản, tác vụ nạp, chunk, nhật ký quản trị và phản hồi. Phiên bản lưu đường dẫn tương đối đến tệp nguồn trong `uploads/`. PostgreSQL xác định quyền đọc, phiên bản đã công bố và hiệu lực. |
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
| Tài khoản | Email chuẩn hóa duy nhất, họ tên, role, mật khẩu băm, trạng thái `active` hoặc `locked`, `is_change_pass` và khóa tuyển sinh tùy chọn. |
| Nhóm tài liệu | `group_id`, tên và `context_enabled`. Chỉ xóa khi nhóm rỗng. |
| Tài liệu | `doc_id`, `group_id`, `access_role`, `context_enabled` và người thao tác. |
| Lịch sử hỏi đáp | `chat_sessions` và `chat_messages` lưu theo chủ tài khoản. Lưu câu hỏi đã lọc PII, phản hồi cuối và thông tin trích dẫn. Lưu 90 ngày kể từ tin nhắn cuối của phiên (`CHAT_HISTORY_RETENTION_DAYS`), quá hạn thì xóa phiên cùng tin nhắn. Tác vụ nền chạy mỗi giờ để dọn. |
| Bộ đếm hỏi đáp theo ngày | `chat_daily_usage` (`user_id`, `usage_date`, `request_count`) áp quota ngày. Giới hạn theo phút giữ trong bộ nhớ của tiến trình nên chỉ chính xác khi chạy một tiến trình. |
| Thống kê hằng ngày | `admin_stats_daily` lưu ngày Việt Nam, mã chỉ số, giá trị và thời điểm cập nhật. Khóa chính gồm ngày và mã chỉ số. |
| Phiên bản tài liệu | `version_id`, `doc_id`, `version`, danh sách khóa áp dụng (rỗng nếu áp dụng chung), `effective_date`, `expires_on` nếu có, trạng thái công bố, `file_hash`, đường dẫn tương đối đến tệp đã duyệt trong `uploads/`, tên tài liệu, đơn vị ban hành và nguồn gốc. |
| Tác vụ nạp | `job_id`, phiên bản, người yêu cầu, mốc thời gian và mã lỗi. API công bố `queued`, `processing`, `ready` và `failed`. |
| Chunk | `chunk_id`, `chunk_index`, văn bản và tham chiếu phiên bản. Lưu số trang, chương/mục hoặc vị trí gốc khi có. Quyền đọc và hiệu lực lấy từ tài liệu và phiên bản. |
| Trích dẫn | Mã `[n]` liên kết với `chunk_id` của đúng phiên bản. Hiển thị tiêu đề, đoạn trích, ngày hiệu lực, ngày kết thúc nếu có và vị trí nguồn. |
| Câu trả lời và đánh giá | `answer_id` gắn người nhận, mã yêu cầu, định danh nguồn và cấu hình trả lời. Mỗi người nhận có một đánh giá có thể cập nhật, lưu ở `chat_feedback` (`rating` là `helpful` hoặc `not_helpful`). |
| Hồ sơ sinh viên | `cohort` tùy chọn, do Admin nhập hoặc cập nhật. Hồ sơ cung cấp khóa mặc định cho hỏi đáp, độc lập với ngưỡng quyền role. |
| Câu hỏi chờ làm rõ | `clarification_id` khó đoán, chủ tài khoản, câu hỏi đã lọc dữ liệu cá nhân, trường cần bổ sung, thời hạn và tình trạng xử lý. Xóa nội dung khi hoàn tất hoặc hết hạn. |

`doc_id` giữ ổn định khi cập nhật cùng văn bản. Cặp `doc_id` và `version` định danh một phiên bản. `chunk_id` duy nhất cho đoạn trong phiên bản. Với DOCX/TXT hoặc tệp không có số trang ổn định, dùng chương/mục hoặc vị trí đoạn thay cho số trang suy đoán.

## 4. Vòng đời phiên bản

- So hash theo cặp `doc_id` và `version` trước khi lập chỉ mục. Nạp lặp cùng phiên bản, nội dung và metadata dùng lại tác vụ đang chạy hoặc kết quả đã sẵn sàng. Cùng phiên bản với hash khác trả xung đột. Chỉnh metadata qua thao tác riêng.
- Lưu tác vụ bền vững trong PostgreSQL trước khi phản hồi nhận nạp. Khi chạy lại tác vụ lỗi, dùng lại định danh phiên bản và chunk để tránh ghi trùng. Một luồng nạp lấy tác vụ cũ nhất và xử lý tuần tự. Khi cả hai chỉ mục sẵn sàng, cập nhật trạng thái phiên bản và tác vụ trong một giao dịch PostgreSQL. `ready` xác nhận nạp xong, còn khả năng xuất hiện trong truy xuất phụ thuộc ngày hiệu lực và trạng thái tài liệu.
- Một luồng nạp chuyển tác vụ chờ sang đang chạy bằng giao dịch. Khi khởi động, sau khi tiến trình trước đã dừng, đưa tác vụ còn đang chạy về hàng chờ và giữ nguyên `job_id`. Kiểm tra lại tệp tạm hoặc tệp đã di chuyển sang kho nguồn, ghi lại các đoạn và vector theo định danh ổn định. Nếu tệp cần thiết đã mất, đánh dấu `failed`. Bản chưa hoàn tất tiếp tục bị loại khỏi truy xuất. Nếu mở rộng sang nhiều tiến trình, nhận tác vụ bằng `SELECT ... FOR UPDATE SKIP LOCKED` và xác định tác vụ mất chủ trước khi đưa lại vào hàng chờ.
- Tính hiệu lực theo ngày tại Việt Nam. `effective_date` là ngày đầu được áp dụng. `expires_on` là ngày đầu ngừng áp dụng và phải sau `effective_date`. Thông báo có thời hạn phải có `expires_on`.
- Xác định khóa từ câu hỏi nếu người dùng nêu rõ, sau đó dùng khóa trong hồ sơ làm mặc định. Chỉ hỏi bổ sung khi việc xác định phạm vi ảnh hưởng kết quả và cả hai nguồn thông tin đều thiếu hoặc câu hỏi tự mâu thuẫn. Với một khóa xác định, ưu tiên phạm vi riêng đã đến ngày hiệu lực, xét phạm vi chung nếu chưa có bản riêng đến hiệu lực. Hệ đào tạo và năm học bổ sung khi kho tài liệu thực tế cần.
- Trong mỗi phạm vi, lấy bản đã công bố có `effective_date` gần nhất và không sau ngày đang xét. Hai bản của cùng tài liệu có danh sách khóa giao nhau hoặc cùng là phạm vi chung không được có cùng ngày bắt đầu. Sau khi bản được chọn hết hạn, không tự quay lại bản cũ hoặc phạm vi chung. Bản có hiệu lực trong tương lai và bản cũ nạp muộn đều giữ đúng vị trí theo ngày.
- Admin sửa metadata phiên bản và ghi nhật ký. Thay nội dung tệp cần một phiên bản mới.
- Xóa vĩnh viễn chặn khi còn tác vụ `queued` hoặc `processing`. Xóa bản ghi trong giao dịch PostgreSQL, lưu danh sách cần dọn để xóa tệp và vector rồi dựng lại BM25. Có thể tiếp tục dọn theo danh sách khi khởi động lại. Nguồn đã xóa mất quyền truy xuất ngay khi bản ghi bị xóa.
- PostgreSQL trả tập `version_id` đủ điều kiện theo role, cờ context của nhóm và tài liệu, trạng thái, hiệu lực và phạm vi. Dense lọc metadata `version_id` bằng `$in` với danh sách mã cùng kiểu dữ liệu. BM25 chỉ xếp hạng các đoạn thuộc cùng tập phiên bản. Giữ `chunk_id` để hợp nhất và tra nguồn. Bản đầu tra toàn bộ nguồn đủ điều kiện. Lượt bổ sung chỉ tăng số ứng viên. [Bộ lọc ChromaDB](https://cookbook.chromadb.dev/core/filters/#in-in)
- Dựng BM25 khi khởi động và khi công bố phiên bản làm thay đổi tập chunk đã lập chỉ mục. Chuẩn bị bản chỉ mục mới trước khi công bố và đồng bộ việc chuyển phiên bản với việc hoán đổi chỉ mục, để câu hỏi chỉ dùng bộ dữ liệu nhất quán. Với thay đổi ở quyền, ngày hiệu lực hoặc cờ context, áp dụng lại bộ lọc PostgreSQL trên chỉ mục hiện có. Kiểm tra lại quyền và trạng thái nguồn trước khi gửi câu trả lời hoặc phục vụ tệp. [Quy tắc truy xuất](WORKFLOW.md#2-luồng-hỏi-đáp-trực-tuyến)
