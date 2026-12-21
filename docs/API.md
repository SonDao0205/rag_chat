# Hợp đồng API dự kiến

Hợp đồng ở mức thiết kế. Các thay đổi về mã làm rõ, khóa trong hồ sơ, mã phiên bản và đường dẫn tệp đã được duyệt. Xem URL kết nối trong mục [API mô hình do người dùng cung cấp](#api-mô-hình-do-người-dùng-cung-cấp). [Quyết định thiết kế](PLAN.md#các-quyết-định-trong-bản-thảo)

## Thao tác và quyền

| Thao tác dự kiến | Vai trò | Đầu vào và kết quả |
| --- | --- | --- |
| `POST /auth/login` | Chưa cần JWT | Nhận email và mật khẩu. Trả JWT, role, `is_change_pass` và cookie phiên cho `/uploads/`. Sai thông tin hoặc tài khoản khóa trả cùng `401`. |
| `POST /auth/password/change`, `POST /auth/logout` | Tài khoản đã xác thực | Đổi mật khẩu bằng mật khẩu hiện tại hoặc đăng xuất phiên hiện tại. Thành công trả `204`. |
| `GET /users`, `POST /users`, `POST /users/import` | Admin | Liệt kê, cấp tài khoản bằng email và mật khẩu tạm, hoặc nhập CSV và nhận kết quả từng dòng. Mật khẩu tạm do máy chủ sinh cho dòng tạo mới chỉ hiển thị một lần. |
| `PATCH /users/{user_id}`, `POST /users/{user_id}/password-reset` | Admin | Sửa họ tên, role, khóa tuyển sinh hoặc trạng thái khóa. Cấp lại mật khẩu tạm đặt `is_change_pass=false` và thu hồi phiên. |
| `GET /admin/stats` | Admin | Trả số liệu tài khoản, tài liệu, bộ đếm theo ngày và trạng thái bộ thu thập. |
| `POST /chat` | Tài khoản đã xác thực | Nhận `question` hoặc `clarification_id` và `supplement`. Có thể gửi `session_id`. Trả kết quả nghiệp vụ cùng mã phiên trong ngân sách 20 giây. |
| `GET /chat/sessions`, `GET /chat/sessions/{session_id}` | Chủ tài khoản | Liệt kê phiên của người gọi, có thể tìm tên qua `q`, hoặc lấy chi tiết một phiên. Phiên vắng mặt hoặc thuộc tài khoản khác trả `404 session_not_found`. |
| `PUT /chat/answers/{answer_id}/feedback` | Người nhận câu trả lời | Gửi hoặc cập nhật đánh giá với `rating` (`helpful` hoặc `not_helpful`) và lý do tùy chọn. Thành công trả `204`. Câu trả lời không tồn tại hoặc của người khác trả `404`. |
| `GET /documents`, `GET /documents/{doc_id}/versions` | Admin | Liệt kê tài liệu và lịch sử phiên bản, gồm hiệu lực, tình trạng nạp và khả năng truy xuất. |
| `POST /documents` | Admin | Nhận multipart tối đa 30 MB mỗi tệp, cùng metadata phiên bản, phạm vi khóa, `group_id`, `access_role` và `context_enabled` khi tạo tài liệu. `cohorts` rỗng áp dụng chung. Tác vụ mới trả `202` với `job_id`, `status` và `queue_position`. |
| `GET /documents/jobs/{job_id}` | Admin | Trả `200` với trạng thái `queued`, `processing`, `ready` hoặc `failed`. Vị trí hàng chờ tính từ 1, gồm tác vụ đang chạy. Tác vụ kết thúc trả vị trí `null`. |
| `PATCH /documents/{doc_id}` | Admin | Sửa nhóm, ngưỡng role và cờ context. Thành công trả `200`. |
| `PATCH /documents/{doc_id}/versions/{version}` | Admin | Sửa metadata và kiểm tra hiệu lực. Thành công trả `200`. Định danh và nội dung tệp giữ nguyên. |
| `DELETE /documents/{doc_id}` | Admin | Xóa vĩnh viễn. Trả `204` khi hoàn tất hoặc `409 document_busy` khi còn tác vụ đang chờ hoặc đang chạy. |
| `GET /document-groups`, `POST /document-groups` | Admin | Liệt kê hoặc tạo nhóm tài liệu có cờ `context_enabled`. |
| `PATCH /document-groups/{group_id}`, `DELETE /document-groups/{group_id}` | Admin | Sửa nhóm hoặc xóa nhóm rỗng. Nhóm còn tài liệu trả `409 group_not_empty`. |
| `GET /uploads/{path}`, `HEAD /uploads/{path}` | Tài khoản được phép đọc bản đã duyệt | Kiểm tra phiên, quyền role và trạng thái nguồn trước khi phục vụ tệp. Phiên bản vắng mặt hoặc ngoài quyền đọc trả `404`. |

Khi lặp lại cùng tài liệu, phiên bản, hash và metadata, tác vụ đang chờ hoặc đang chạy trả lại `202`. Phiên bản đã sẵn sàng trả `200`. Tác vụ lỗi có thể thử lại theo quy tắc nạp. Tài liệu đã tồn tại giữ nhóm và quyền hiện hành. Cùng định danh với tệp khác hoặc thao tác xung đột trả `409`. Lỗi phát hiện sau `202` được ghi vào tác vụ. [Vòng đời nạp tài liệu](DATABASE.md#4-vòng-đời-phiên-bản)

Các API bảo vệ kiểm tra JWT hoặc cookie phù hợp, phiên và quyền hiện tại. Khi `is_change_pass=false`, chỉ cho đổi mật khẩu hoặc đăng xuất. Các thao tác bảo vệ khác trả `403 password_change_required`.

## Kết quả hỏi đáp

| Trạng thái dự kiến | Dữ liệu và hành vi UI |
| --- | --- |
| `answered` | `answer_id`, `answer` chứa trích dẫn nội dòng và `citations` ánh xạ từng trích dẫn tới nguồn đã kiểm chứng. |
| `clarification_required` | `clarification_id`, `message` và `expires_at`. Frontend giữ mã và gửi kèm `supplement` khi người dùng trả lời bổ sung. |
| `refused` | `message` nêu lý do thuộc phạm vi, thiếu bằng chứng hoặc tài liệu mâu thuẫn. |

Backend chỉ đọc yêu cầu làm rõ chưa hết hạn của đúng tài khoản. Ghép câu gốc với phần bổ sung trước khi phân loại và không cho xử lý đồng thời cùng mã. Dùng mã mới khi cần hỏi tiếp. Mã cũ kết thúc khi có kết quả nghiệp vụ. Sau lỗi kỹ thuật, có thể gửi lại nếu mã còn hiệu lực.

Ví dụ người dùng gửi `{"question":"Điều kiện tốt nghiệp là gì?"}`, nhận `clarification_required` kèm mã `cl_example`, rồi gửi `{"clarification_id":"cl_example","supplement":"Khóa 2022"}` qua cùng `POST /chat`.

Một trích dẫn gồm `citation_id`, `doc_id`, `version`, `chunk_id`, `title`, `effective_date`, `expires_on` nếu có, `excerpt` và vị trí nguồn. Nếu tệp đã duyệt có thể mở, trả thêm `file_url` dạng đường dẫn tương đối, ví dụ `/uploads/tailieu.pdf`, được tạo từ đường dẫn lưu trong PostgreSQL. Frontend ghép với origin backend đã cấu hình và mở bằng liên kết thông thường. PDF và TXT được phục vụ để trình duyệt hiển thị trực tiếp. Khả năng hiển thị DOCX gốc phụ thuộc trình duyệt. [Quy tắc trích dẫn](DATABASE.md#3-siêu-dữ-liệu-và-trích-dẫn)

Frontend hiển thị đang xử lý trong lúc chờ một phản hồi. Đọc `status` trong HTTP `200`, hiển thị `503` khi dịch vụ không khả dụng, `504` khi quá hạn và `429` cùng thời gian chờ theo `Retry-After`. Chỉ trả nội dung sau khi Validator chấp nhận. Số `[n]` trong `answer` là số thứ tự trong `citations` (1..k, đúng thứ tự `citation_id`), không phải số thứ tự nguồn đưa cho Generator. Nguồn không còn trong `citations` bị bỏ khỏi câu trả lời. `supplement` là chuỗi tự do. `request_id` là chuỗi hex ngẫu nhiên không có tiền tố.

## API mô hình do người dùng cung cấp

| Cấu hình | URL | Mục đích |
| --- | --- | --- |
| API Base URL | `http://monback-server:13765/v1` | Địa chỉ gốc của API mô hình cho backend. |
| Endpoint chat | `http://monback-server:13765/v1/chat/completions` | Gọi mô hình cho Planner, Generator và Validator theo cấu hình từng vai trò. |
| Endpoint model | `http://monback-server:13765/v1/models` | Lấy danh sách mô hình để chọn định danh cho từng vai trò. |

Base URL đã gồm tiền tố `/v1`. Cần xác nhận từ môi trường chạy backend khả năng kết nối, cơ chế xác thực, định danh mô hình và cấu trúc request/response. Giữ thông tin xác thực ở backend. URL được cung cấp dùng HTTP, còn yêu cầu HTTPS khi gửi dữ liệu qua mạng được quy định trong tài liệu bảo mật. [Bảo mật](SECURITY.md#3-dữ-liệu-gửi-đến-mô-hình), [lỗi và fallback](WORKFLOW.md#3-lỗi-phụ-thuộc-và-fallback)

## Lỗi HTTP dự kiến

| Mã | Điều kiện |
| --- | --- |
| `401` | Thông tin đăng nhập hoặc token không hợp lệ. |
| `403` | Vai trò thiếu quyền hoặc tài khoản chưa đổi mật khẩu tạm. |
| `404` | Không tìm thấy tài liệu hay phiên hỏi đáp của người gọi, tệp ngoài quyền đọc hoặc mã làm rõ không tồn tại, đã dùng, hết hạn hay thuộc tài khoản khác. |
| `409` | Xung đột phiên bản, ngày công bố, trạng thái tài liệu hoặc mã làm rõ đang được xử lý. |
| `413` | Tệp vượt giới hạn upload. |
| `415` | Kiểu tệp không được hỗ trợ. |
| `422` | Dữ liệu đầu vào không hợp lệ, hoặc tệp rỗng. Tệp đúng kiểu nhưng hỏng hay không có văn bản đọc được được nhận (`202`), rồi tác vụ nạp kết thúc `failed` kèm lỗi. |
| `429` | Vượt giới hạn tần suất hoặc quota của ứng dụng. Trả `Retry-After` tính bằng giây. |
| `503` | `service_unavailable` khi phụ thuộc cần thiết vẫn lỗi sau fallback và request còn thời gian. |
| `504` | `deadline_exceeded` khi request hỏi đáp hết ngân sách 20 giây. |

Phản hồi lỗi có `code`, `message` và `request_id`. Lỗi tệp phát hiện sau khi nhận tác vụ có cấu trúc lỗi trong kết quả của tác vụ.
