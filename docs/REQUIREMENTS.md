# Yêu cầu nghiệp vụ và tiêu chí nghiệm thu

Ưu tiên nguồn do PTIT công bố hoặc được phép sử dụng. Tiêu chí bên dưới dựa trên mục 1, 3–5 của [AICourse.md](AICourse.md). [Thiết kế dữ liệu](DATABASE.md), [bảo mật](SECURITY.md), [luồng xử lý](WORKFLOW.md)

## 1. Quản lý kho tài liệu

- Admin nạp PDF có lớp văn bản, DOCX hoặc TXT cùng metadata phiên bản, phạm vi áp dụng, ngày bắt đầu hiệu lực, ngày kết thúc nếu có cùng nhóm tài liệu, ngưỡng role và cờ context. Tệp tải lên tối đa 30 MB. Thông báo có thời hạn cần ngày kết thúc. Tệp sai định dạng, quá giới hạn, hỏng, không đọc được hoặc còn dữ liệu cá nhân bị loại trước khi truy xuất.
- API trả `202`, `job_id` và `queue_position` ngay sau khi xếp hàng. Một luồng nạp xử lý tuần tự. Admin theo dõi `queued`, `processing`, `ready` hoặc `failed`. Nạp lặp cùng phiên bản không phát sinh chunk mới. Bản nạp thành công chỉ xuất hiện khi cả hai chỉ mục đã sẵn sàng và phiên bản đủ điều kiện phục vụ.
- Admin xem lịch sử, sửa metadata và xóa vĩnh viễn tài liệu. Xóa loại mọi phiên bản khỏi truy xuất, chặn mở tệp và dọn tệp, chunk, vector cùng chỉ mục. Tác vụ đang chờ hoặc đang chạy chặn thao tác xóa. Admin bật hoặc tắt context theo nhóm và tài liệu.
- **Nghiệm thu** bằng hai khóa học có quy chế khác nhau, bản đang hiệu lực, bản có hiệu lực trong tương lai, bản hết hiệu lực và bản cũ nạp muộn. Kiểm tra đổi ngày, sửa metadata, xóa vĩnh viễn và xác minh tệp không mở được. Ngắt backend khi tác vụ đang chạy, khởi động lại và theo dõi cùng `job_id`. Kiểm tra nạp dở không tạo chunk hoặc vector trùng và bản cũ vẫn phục vụ nếu bản mới lỗi.

## 2. Hỏi đáp và định tuyến

- Dùng quy tắc để phân loại câu trực tiếp, nhiều ý, mơ hồ và ngoài phạm vi. Câu nhiều ý hoặc so sánh dùng Planner. Câu thiếu khóa ảnh hưởng đáp án dùng khóa trong hồ sơ nếu có, nếu thiếu thì yêu cầu bổ sung.
- Phản hồi làm rõ có `clarification_id` và thời hạn. Khi người dùng gửi lại mã cùng phần bổ sung, khôi phục câu hỏi đã lưu và xử lý chung với phần bổ sung. Kiểm thử câu thiếu khóa, câu có khóa trong hồ sơ, mã hết hạn và mã thuộc tài khoản khác.
- Planner tạo 1–4 truy vấn con theo JSON. Plan Validator kiểm tra cấu trúc, liên quan, trùng lặp và phạm vi. Kế hoạch vẫn lỗi sau một lượt thử lại thì dùng câu hỏi gốc.
- Truy xuất dùng Dense và BM25, hợp nhất bằng RRF rồi xếp hạng lại bằng Cross-Encoder. Giữ 3–5 đoạn tốt nhất nếu đủ ứng viên. Chỉ sinh câu trả lời khi đạt ngưỡng truy xuất và có bằng chứng cho các ý cần trả lời.
- **Nghiệm thu** bằng câu chứa mã văn bản, câu cần nhiều đoạn nguồn, câu thiếu đối tượng hoặc thời điểm và câu ngoài phạm vi. Khi không đủ bằng chứng sau lượt bổ sung hoặc không phân giải được mâu thuẫn giữa các nguồn, hệ thống từ chối kết luận.

## 3. Kiểm chứng và trích dẫn

- Generator gắn trích dẫn nội dòng sau mỗi khẳng định chính, số liệu hoặc điều khoản, ví dụ `[1]`. Validator độc lập đối chiếu từng khẳng định với đoạn nguồn tương ứng. Chỉ trả câu trả lời đã đạt kiểm chứng và có trích dẫn hợp lệ.
- Mỗi trích dẫn ánh xạ tới đúng đoạn và phiên bản tài liệu. Hiển thị tên tài liệu, đoạn trích, ngày hiệu lực, ngày kết thúc nếu có và số trang hoặc vị trí tương ứng. Người có quyền mở được tệp nguồn đã duyệt của đúng phiên bản. [Quy tắc dữ liệu](DATABASE.md#3-siêu-dữ-liệu-và-trích-dẫn)
- **Nghiệm thu** bằng câu có số liệu và điều khoản, bản nháp có nguồn sai, và bản nháp có khẳng định thiếu căn cứ. Validator phải chặn bản lỗi. Khi Validator không khả dụng sau fallback, giao diện nhận trạng thái dịch vụ lỗi và không hiển thị bản nháp.

## 4. Giao diện

- Giao diện hỏi đáp hiển thị trạng thái đang xử lý rồi nhận một phản hồi cuối. HTTP `200` có ba kết quả nghiệp vụ. Lỗi `503` hiển thị dịch vụ tạm thời không khả dụng, `504` hiển thị quá hạn và `429` hiển thị thời gian chờ. [Hợp đồng API](API.md)
- Hiển thị cạnh vùng hỏi đáp câu nhắc “Thông tin chỉ mang tính tham khảo. Vui lòng đối chiếu văn bản chính thức trước khi thực hiện thủ tục.”
- Người dùng mở được chi tiết nguồn và PDF hoặc TXT đã duyệt ngay trong trình duyệt qua liên kết được bảo vệ. DOCX hiển thị theo khả năng của trình duyệt. Người dùng có thể đánh giá từng câu đã nhận, tìm phiên của mình theo tên và mở lại phiên. Admin thấy tiến độ nạp, tình trạng hiệu lực, lý do lỗi và lịch sử phiên bản.
- **Nghiệm thu** bằng tài khoản sinh viên, giảng viên và Admin. Kiểm tra câu nhắc, gửi bổ sung ngay trên hội thoại, mở PDF trực tiếp và từ chối mở cùng liên kết khi thiếu quyền, tài khoản bị thu hồi hoặc tài liệu đã xóa. Kiểm tra đánh giá câu trả lời, nạp tài liệu và cách hiển thị `200`, `429`, `503`, `504`.

## 5. Nghiệm thu chất lượng

Tập phát triển gồm 30–50 câu, dùng để chọn chunking, top-k, prompt và ngưỡng truy xuất/kiểm chứng. Tập kiểm thử độc lập gồm 80–100 mẫu, khoảng 40% tra cứu trực tiếp, 30% tổng hợp, 20% ngoài phạm vi và 10% mơ hồ. Ghi đáp án chuẩn và đoạn nguồn khi có căn cứ. Với mẫu thiếu căn cứ hoặc mơ hồ, ghi hành vi mong đợi. Đóng băng test set và cấu hình trước khi chạy nghiệm thu.

Trước khi chốt Generator, chạy trên tập phát triển qua endpoint riêng. Nếu đánh giá Llama 3, ghi biến thể mô hình và kết quả về tiếng Việt, giữ đúng số liệu và điều khoản, trích dẫn nội dòng và độ trễ. Dùng tập phát triển để chọn cấu hình, rồi cố định cấu hình khi chạy tập kiểm thử.

| Chỉ tiêu | Mốc và cách đo |
| --- | --- |
| Faithfulness | ≥ 0,85 trên các mẫu được gán nhãn cần trả lời và có kết quả `answered` đã qua Validator. Báo số mẫu chấm, tổng số mẫu cần trả lời, độ bao phủ trả lời và tỷ lệ từ chối nhầm cùng điểm. |
| Answer Relevancy | ≥ 0,80 trên cùng phạm vi. |
| Context Precision / Context Recall | Mỗi chỉ số ≥ 0,75, đo trên câu có ngữ cảnh tham chiếu. Loại mẫu ngoài phạm vi. |
| Trích dẫn | Kiểm tra thủ công trên mẫu dự kiến 30 câu. Chia số khẳng định chính có trích dẫn đúng cho tổng số khẳng định chính được kiểm tra. Đối chiếu `chunk_id`, tài liệu và vị trí gốc. Mốc thực nghiệm ≥ 95% là đề xuất cần chốt vì mục 5.2 của đề cương ghi 100%. |
| Từ chối | Từ chối đúng ≥ 90% trên mẫu có nhãn cần từ chối. Từ chối nhầm là số mẫu cần trả lời nhận `refused` chia cho toàn bộ mẫu cần trả lời. Mục tiêu dự kiến < 10%. |
| Độ trễ | p50 ≤ 4,5 giây trên nhóm tra cứu trực tiếp, p95 ≤ 10 giây trên toàn bộ truy vấn đo. Đo đầu cuối, chạy tuần tự 100 lượt theo đề xuất và ghi cấu hình môi trường. Giới hạn xử lý mỗi request là 20 giây. |
| Tỷ lệ lỗi | < 1% trên 200 lượt theo đề xuất. Tính lỗi kỹ thuật còn hiển thị sau retry và fallback. Từ chối đúng theo nghiệp vụ và yêu cầu làm rõ được ghi riêng. |
| Chi phí | Ghi token vào/ra và chi phí theo mô hình cho Planner, Generator và Validator, gồm cả retry và fallback. Đặt ngưỡng sau khi có số đo ban đầu. |

Độ bao phủ trả lời bằng số mẫu cần trả lời nhận `answered` chia cho tổng số mẫu cần trả lời. Báo riêng số lượt yêu cầu làm rõ, từ chối và lỗi kỹ thuật của nhóm này. Nếu không có mẫu nào được trả lời, ghi Faithfulness là chưa đo được. Sử dụng Ragas cho các chỉ số chất lượng RAG. Ghi phiên bản dữ liệu, cấu hình mô hình và tập câu được tính vào từng chỉ số. [Lịch đánh giá và điểm cần chốt](PLAN.md#điểm-cần-chốt-trong-review)

## 6. Lưu trữ khi chạy local và Docker

- **Chạy local.** Backend đọc và ghi tệp gốc trong thư mục `uploads/` trên máy chạy ứng dụng. PostgreSQL lưu đường dẫn tương đối tính từ `uploads/` cùng dữ liệu nghiệp vụ, nội dung đoạn và metadata. ChromaDB lưu vector và `chunk_id` trong thư mục dữ liệu bền vững. [Thiết kế dữ liệu](DATABASE.md#1-phân-bổ-dữ-liệu-theo-kho-lưu-trữ)
- **Chạy Docker nếu chọn triển khai bằng container.** Gắn `uploads/` và vùng tạm bền vững dùng cho tác vụ nạp. Gắn volume riêng cho PostgreSQL và ChromaDB khi chạy trong container. Giữ cùng đường dẫn tương đối của tệp nguồn trong PostgreSQL. [Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/), [volumes](https://docs.docker.com/engine/storage/volumes/)
- **Nghiệm thu.** Nạp một tài liệu mẫu và hỏi một câu có trích dẫn trước và sau khi khởi động lại. Nếu dùng Docker để bàn giao, kiểm tra thêm bằng cách tạo lại container và gắn cùng thư mục và volume. Xác nhận tệp nguồn và trích dẫn đúng phiên bản vẫn dùng được.
- **Sao lưu và khôi phục.** Script tạm ngừng nhận thao tác ghi và nhận tác vụ nạp mới. Chờ tác vụ đang chạy kết thúc rồi dừng backend an toàn trước khi sao chép thư mục dữ liệu (ChromaDB chạy nhúng trong backend, không có tiến trình riêng). Dump PostgreSQL và sao chép `uploads/`, vùng tạm của tác vụ còn chờ và dữ liệu ChromaDB vào cùng thư mục có dấu thời gian. Tiếp tục ghi sau khi kiểm tra bộ sao lưu đủ thành phần. Thử khôi phục trên môi trường tách biệt. Dựng BM25 và, khi cần, dựng lại ChromaDB từ chunk cùng cấu hình embedding đã lưu.

## 7. Tài khoản và vận hành

- Admin cấp tài khoản bằng email riêng lẻ hoặc theo lô, chọn role, nhập khóa tuyển sinh nếu có, khóa, mở khóa hoặc cấp lại mật khẩu tạm. Trong mọi lần đăng nhập có `is_change_pass=false`, người dùng chỉ được đổi mật khẩu hoặc đăng xuất. Tự đăng ký bị tắt. [Bảo mật tài khoản](SECURITY.md#1-xác-thực-và-phân-quyền)
- Áp dụng giới hạn đăng nhập theo IP và định danh. Áp dụng giới hạn chat theo IP, tài khoản và quota. Khi vượt giới hạn, trả `429` trước các bước gọi mô hình.
- Admin xem thống kê theo role và trạng thái tài khoản, kho tài liệu và số lượt hỏi, lượt nạp, lượt nạp lỗi theo ngày Việt Nam.
- Ghi nhật ký thao tác quản trị. Liên kết đánh giá người dùng với câu trả lời và các nguồn đã dùng. Kiểm thử thu hồi phiên, từ chối vượt quota, đối chiếu nhật ký với thao tác xóa tài liệu và truy vết phản hồi trên một câu trả lời mẫu.
