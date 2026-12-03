# Hợp đồng API dự kiến

Hợp đồng ở mức thiết kế. Các thay đổi về mã làm rõ, khóa trong hồ sơ, mã phiên bản và đường dẫn tệp đã được duyệt. Xem URL kết nối trong mục [API mô hình do người dùng cung cấp](#api-mô-hình-do-người-dùng-cung-cấp). [Quyết định thiết kế](PLAN.md#các-quyết-định-trong-bản-thảo)

## Thao tác và quyền

| Thao tác dự kiến | Vai trò | Đầu vào và kết quả |
| --- | --- | --- |
| `POST /auth/login` | Chưa cần JWT | Trả JWT, vai trò và nhóm đọc. Thiết lập cookie phiên cho đường dẫn `/uploads/` để trình duyệt mở liên kết. Sai thông tin hoặc tài khoản bị khóa trả `401` với cùng thông báo. |
| `POST /auth/password/change`, `POST /auth/logout` | Admin, User | Đổi mật khẩu bằng mật khẩu hiện tại hoặc đăng xuất phiên hiện tại. Thành công trả `204`. |
| `POST /auth/password/reset` | Có mã dùng một lần | Dùng mã do Admin cấp để đặt mật khẩu lần đầu hoặc đặt lại mật khẩu. Thành công trả `204`. |
| `GET /users`, `POST /users`, `POST /users/import` | Admin | Liệt kê, cấp một tài khoản hoặc nhập theo lô. Hồ sơ sinh viên nhận `cohort` tùy chọn. Kết quả nhập theo từng dòng, gồm lỗi và tài khoản trùng. |
| `PATCH /users/{user_id}`, `POST /users/{user_id}/password-reset` | Admin | Sửa nhóm hoặc khóa tuyển sinh, khóa tài khoản hoặc cấp lại mã đặt mật khẩu để Admin trao trực tiếp. Tự đăng ký bị tắt. |
| `POST /chat` | Admin, User | Nhận `question` cho câu mới hoặc cặp `clarification_id` và `supplement` để tiếp tục câu đang chờ làm rõ. Trả một phản hồi cuối trong ngân sách 20 giây. |
| `PUT /chat/answers/{answer_id}/feedback` | Người nhận câu trả lời | Gửi hoặc cập nhật đánh giá với `rating` và lý do tùy chọn. Thành công trả `204`. |
| `GET /documents`, `GET /documents/{doc_id}/versions` | Admin | Liệt kê tài liệu và lịch sử phiên bản, gồm hiệu lực, tình trạng nạp và tình trạng truy xuất. |
| `POST /documents` | Admin | Nhận tệp và metadata bằng multipart, gồm `doc_id`, `version`, danh sách `cohorts` áp dụng, `effective_date`, `expires_on` nếu có, nhóm được đọc khi tạo tài liệu và nguồn. `cohorts` rỗng nghĩa là áp dụng chung. Khi đã lưu tác vụ trả `202` cùng `job_id`, `status`. |
| `GET /documents/jobs/{job_id}` | Admin | Trả `200` với `status` là `processing`, `ready` hoặc `failed`. Khi lỗi kèm `error.code` và thông báo; khi sẵn sàng kèm định danh phiên bản. |
| `PATCH /documents/{doc_id}` | Admin | Sửa danh sách nhóm được đọc của tài liệu. Thành công trả `200`. |
| `PATCH /documents/{doc_id}/versions/{version}` | Admin | Sửa metadata phiên bản và kiểm tra lại các quy tắc hiệu lực. Thành công trả `200`. Định danh và nội dung tệp giữ nguyên. |
| `DELETE /documents/{doc_id}`, `POST /documents/{doc_id}/restore` | Admin | Đổi trạng thái gỡ hoặc khôi phục trong PostgreSQL, giữ dữ liệu đã lập chỉ mục. Trả `204` khi thành công hoặc `409` khi dữ liệu khôi phục thiếu. |
| `GET /uploads/{path}`, `HEAD /uploads/{path}` | Tài khoản được phép đọc bản đã duyệt | Kiểm tra quyền và trạng thái nguồn trước khi chuyển cho Static File Server. Phiên bản vắng mặt hoặc ngoài quyền đọc trả `404`. |

Khi lặp lại cùng tài liệu, phiên bản, hash và metadata, trả lại tác vụ hiện tại. Tác vụ đang xử lý trả `202`, phiên bản đã sẵn sàng trả `200`. Tác vụ đã lỗi có thể được thử lại theo quy tắc nạp. Phiên bản đã nạp với metadata khác dùng thao tác sửa metadata. Phiên bản thuộc tài liệu đã gỡ dùng thao tác khôi phục. Cùng định danh với tệp khác hoặc thao tác xung đột trả `409`. Lỗi phát hiện sau khi đã trả `202` được ghi vào tác vụ. Khi nạp thêm phiên bản, quyền đọc lấy từ tài liệu hiện có. [Vòng đời nạp tài liệu](DATABASE.md#4-công-bố-và-gỡ-phiên-bản)

API bảo vệ kiểm tra JWT, trạng thái phiên và quyền hiện tại trong PostgreSQL. Kiểm tra quyền cả khi gọi trực tiếp API nạp, xem tệp và phản hồi.

## Kết quả hỏi đáp

| Trạng thái dự kiến | Dữ liệu và hành vi UI |
| --- | --- |
| `answered` | `answer_id`, `answer` chứa trích dẫn nội dòng và `citations` ánh xạ từng trích dẫn tới nguồn đã kiểm chứng. |
| `clarification_required` | `clarification_id`, `message` và `expires_at`. Frontend giữ mã và gửi kèm `supplement` khi người dùng trả lời bổ sung. |
| `refused` | `message` nêu lý do thuộc phạm vi, thiếu bằng chứng hoặc tài liệu mâu thuẫn. |

Backend chỉ đọc yêu cầu làm rõ chưa hết hạn của đúng tài khoản. Ghép câu gốc với phần bổ sung trước khi phân loại và không cho xử lý đồng thời cùng mã. Dùng mã mới khi cần hỏi tiếp. Mã cũ kết thúc khi có kết quả nghiệp vụ. Sau lỗi kỹ thuật, có thể gửi lại nếu mã còn hiệu lực.

Ví dụ người dùng gửi `{"question":"Điều kiện tốt nghiệp là gì?"}`, nhận `clarification_required` kèm mã `cl_example`, rồi gửi `{"clarification_id":"cl_example","supplement":"Khóa 2022"}` qua cùng `POST /chat`.

Một trích dẫn gồm `citation_id`, `doc_id`, `version`, `chunk_id`, `title`, `effective_date`, `expires_on` nếu có, `excerpt` và vị trí nguồn. Nếu tệp đã duyệt có thể mở, trả thêm `file_url` dạng đường dẫn tương đối, ví dụ `/uploads/tailieu.pdf`, được tạo từ đường dẫn lưu trong PostgreSQL. Frontend ghép với origin backend đã cấu hình và mở bằng liên kết thông thường. PDF và TXT được phục vụ để trình duyệt hiển thị trực tiếp. Khả năng hiển thị DOCX gốc phụ thuộc trình duyệt. [Quy tắc trích dẫn](DATABASE.md#3-siêu-dữ-liệu-và-trích-dẫn)

Frontend hiển thị đang xử lý trong lúc chờ một phản hồi. Đọc `status` trong HTTP `200`, hiển thị `503` khi dịch vụ không khả dụng, `504` khi quá hạn và `429` cùng thời gian chờ theo `Retry-After`. Chỉ trả nội dung sau khi Validator chấp nhận.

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
| `403` | Vai trò thiếu quyền thực hiện thao tác. |
| `404` | Không tìm thấy tài liệu, tệp ngoài quyền đọc hoặc mã làm rõ không tồn tại, đã dùng, hết hạn hay thuộc tài khoản khác. |
| `409` | Xung đột phiên bản, ngày công bố, trạng thái tài liệu hoặc mã làm rõ đang được xử lý. |
| `413` | Tệp vượt giới hạn upload. |
| `415` | Kiểu tệp không được hỗ trợ. |
| `422` | Dữ liệu đầu vào không hợp lệ, hoặc tệp đúng kiểu nhưng hỏng hay không có văn bản đọc được. |
| `429` | Vượt giới hạn tần suất hoặc quota của ứng dụng. Trả `Retry-After` tính bằng giây. |
| `503` | `service_unavailable` khi phụ thuộc cần thiết vẫn lỗi sau fallback và request còn thời gian. |
| `504` | `deadline_exceeded` khi request hỏi đáp hết ngân sách 20 giây. |

Phản hồi lỗi có `code`, `message` và `request_id`. Lỗi tệp phát hiện sau khi nhận tác vụ có cấu trúc lỗi trong kết quả của tác vụ.
