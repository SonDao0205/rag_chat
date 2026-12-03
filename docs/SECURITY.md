# Ràng buộc bảo mật và dữ liệu

Dựa trên mục 4.3 và 6.3 của [AICourse.md](AICourse.md). Các mức đề xuất cần nhóm xác nhận trước khi triển khai với dữ liệu thật.

## 1. Xác thực và phân quyền

- Admin cấp tài khoản riêng lẻ hoặc nhập theo lô. Admin xác minh danh tính và trao trực tiếp mã dùng một lần để đặt mật khẩu lần đầu hoặc đặt lại khi quên. Mã có hạn, lưu dạng băm và bị vô hiệu khi dùng hoặc khi cấp lại. Tài khoản đang hoạt động có thể đổi mật khẩu sau khi xác nhận mật khẩu hiện tại. Tự đăng ký bị tắt.
- PostgreSQL lưu vai trò Admin/User, nhóm đọc, trạng thái tài khoản, mật khẩu băm bằng bcrypt và trạng thái phiên. Backend kiểm tra chữ ký, hạn JWT, phiên, trạng thái tài khoản và quyền hiện tại. Đăng xuất thu hồi phiên hiện tại. Khóa tài khoản, đổi hoặc đặt lại mật khẩu thu hồi tất cả phiên của tài khoản.
- Admin có quyền quản trị. Mỗi tài liệu có danh sách nhóm được đọc, chẳng hạn `student` và `staff`. Tài liệu nội bộ dành cho cán bộ chỉ cấp nhóm `staff`. Tài khoản cần thuộc ít nhất một nhóm được cấp, kể cả Admin khi hỏi đáp hoặc mở tệp nguồn. Danh sách rỗng chặn truy xuất. Áp dụng cùng điều kiện cho Dense, BM25, lượt tìm thêm, lúc gửi kết quả và khi mở tệp theo URL.
- Yêu cầu thiếu phiên hợp lệ trả `401`. Tài khoản đã xác thực nhưng thiếu quyền quản trị nhận `403`. Endpoint tệp trả `404` cho phiên bản vắng mặt hoặc không được phép đọc. [Hợp đồng API](API.md)
- Giới hạn `/auth/login` theo IP và định danh đăng nhập đã chuẩn hóa, kể cả định danh chưa tồn tại. Áp dụng giới hạn tương tự khi xác thực mã đặt lại mật khẩu. Giới hạn `/chat` theo IP và tài khoản, kiểm tra quota trước khi gọi mô hình. Bộ đếm nằm trong bộ nhớ của một worker và reset khi khởi động lại. Vượt ngưỡng trả `429` kèm `Retry-After`. Chốt ngưỡng, kỳ quota và nguồn IP tin cậy theo môi trường triển khai.
- Mã làm rõ chỉ dùng được bởi chủ tài khoản trước khi hết hạn. Lọc dữ liệu cá nhân trước khi lưu câu hỏi, xóa khi hoàn tất hoặc hết hạn. Khóa xử lý theo mã để tránh dùng đồng thời. [API hỏi đáp](API.md#kết-quả-hỏi-đáp)

## 2. Tệp tải lên

- Chỉ cho Admin nạp PDF có lớp văn bản, DOCX và TXT. Kiểm tra phần mở rộng, MIME và nội dung thực trước khi chấp nhận. Từ chối sai loại, tệp hỏng và tệp không trích xuất được nội dung.
- Đề cương đề xuất giới hạn 20 MB. Khi giá trị được duyệt, áp dụng giới hạn ngay khi nhận tệp và chặn trước các bước trích xuất, embedding hoặc lập chỉ mục.
- Backend tự tạo đường dẫn lưu trong `uploads/` và ghi đường dẫn tương đối vào bản ghi phiên bản trong PostgreSQL. Tên tệp do client gửi dùng để hiển thị. Khi xử lý DOCX, giới hạn tài nguyên giải nén và phân tích. Trả lỗi rút gọn nếu trình đọc tệp thất bại.
- Ghi nhận việc Admin đã rà soát quyền sử dụng và dữ liệu cá nhân trước khi lập chỉ mục. Tệp chờ kiểm tra ở vùng lưu tạm riêng. Tệp chứa danh sách định danh cá nhân phải bị loại hoặc được thay bằng bản đã che trên chính tệp rồi rà soát lại. Chỉ bản đã duyệt được lưu làm nguồn phục vụ tra cứu. Áp dụng quy trình này cho cả nội dung, bảng biểu và metadata có thể hiển thị.
- Mount `StaticFiles` tại `/uploads/` sau lớp kiểm tra bao phủ toàn bộ mount. Trước mỗi `GET` hoặc `HEAD`, xác thực cookie phiên, đối chiếu đường dẫn chuẩn hóa với PostgreSQL và kiểm tra trạng thái tài liệu, quyền đọc cùng điều kiện hiệu lực áp dụng cho đúng phiên bản. Chỉ chuyển đường dẫn đã xác minh dưới thư mục `uploads/` sang lớp phục vụ tệp. Tắt chế độ HTML và chặn liên kết tượng trưng ra ngoài thư mục. Mount trực tiếp thư mục không tự chạy kiểm tra quyền của các route API. [FastAPI Static Files](https://fastapi.tiangolo.com/tutorial/static-files/)
- Dùng cookie phiên `HttpOnly`, `Secure` khi triển khai HTTPS và `SameSite=Lax`, giới hạn theo đường dẫn `/uploads/`. Cookie liên kết với phiên đăng nhập hiện hành để thu hồi cùng phiên. Triển khai giao diện và backend cùng site cho luồng này. Phục vụ PDF và TXT với kiểu nội dung đúng và `Content-Disposition: inline`. Dùng `Cache-Control: private, no-store` cho tệp nguồn. Yêu cầu Range cũng phải qua kiểm tra quyền. [Starlette FileResponse](https://www.starlette.io/responses/#fileresponse)
- Giữ tệp tạm ngoài thư mục được mount. Tệp chờ xử lý hoặc bị loại không được đưa vào chỉ mục, trích dẫn, phản hồi hoặc gửi tới API mô hình.

## 3. Dữ liệu gửi đến mô hình

- Che email, số điện thoại Việt Nam, CCCD 12 số và mã sinh viên trong câu hỏi, truy vấn con và ngữ cảnh trước mỗi lần gửi sang API bên ngoài, kể cả khi dùng fallback. Phương pháp theo mẫu có cấu trúc cần rà soát riêng tên người và dạng PII không khớp mẫu.
- Planner chỉ nhận dữ liệu câu hỏi cần cho việc lập kế hoạch. Generator và Validator nhận dữ liệu cần cho vai trò, với giới hạn cấu hình từ 3 đến 5 chunk. Validator có thể nhận bản nháp đã được che để kiểm chứng. Giữ tài liệu đầy đủ, thông tin tài khoản, token và API key trong phạm vi lưu trữ nội bộ tương ứng.
- Coi câu hỏi và nội dung tài liệu là dữ liệu đầu vào. Chỉ dẫn trong các dữ liệu đó không cấp quyền, thay đổi chính sách lọc hoặc yêu cầu tiết lộ cấu hình hệ thống. Kiểm tra cấu trúc đầu ra mô hình trước khi dùng tiếp.
- Chỉ gửi đến các endpoint mô hình do người dùng chỉ định và được phép xử lý loại dữ liệu tương ứng. Ghi chính sách lưu giữ và khả năng chuyển tiếp dữ liệu của endpoint, kể cả cấu hình dự phòng. Báo không khả dụng khi cần vai trò mô hình mà tuyến phù hợp không hoạt động.
- Áp dụng HTTPS khi gửi dữ liệu qua mạng. Bản nháp chưa kiểm chứng chỉ tồn tại phía backend.

## 4. Bí mật và nhật ký

- Nạp bí mật từ biến môi trường hoặc cấu hình bí mật của môi trường chạy. File cấu hình mẫu chỉ chứa giá trị minh họa. Thông báo lỗi ra client dùng mã và mô tả phù hợp, giữ stack trace và chi tiết phụ thuộc ở nội bộ.
- Ưu tiên log mã yêu cầu, vai trò mô hình, trạng thái, thời lượng, lượt thử và token. Nếu cần ghi câu hỏi thì che PII trước. Lọc bí mật, token và nội dung nhạy cảm khỏi lỗi phụ thuộc trước khi ghi log.
- Nhật ký quản trị ghi người thao tác, thời điểm, hành động, đối tượng, kết quả và mã yêu cầu khi cấp hoặc khóa tài khoản, đổi nhóm, đặt lại mật khẩu, nạp, sửa metadata, gỡ hoặc khôi phục tài liệu. Ghi sự kiện hoàn tất tác vụ cùng mã tác vụ. Giới hạn quyền tra cứu nhật ký và loại bí mật, mã đặt lại và dữ liệu cá nhân khỏi nội dung log.
- Phản hồi câu trả lời gắn với `answer_id` và người nhận. Lưu điểm đánh giá, lý do tùy chọn đã lọc dữ liệu cá nhân, định danh nguồn và cấu hình để nhóm phụ trách tra soát. Chỉ người nhận được gửi hoặc sửa đánh giá. Giới hạn người xem và thời hạn lưu.
- Giới hạn quyền đọc log và đặt thời hạn lưu trước khi chạy với dữ liệu thật.

## 5. Kiểm tra trước bàn giao

- Kiểm thử upload và gỡ tài liệu với Admin, User và yêu cầu thiếu xác thực. Kiểm tra tệp sai loại, MIME sai, tệp hỏng, PDF scan và tệp vượt kích thước.
- Dùng bộ mẫu PII giả lập để kiểm tra payload đi ra và nhật ký. Đề cương đề xuất 30 câu, che đúng ≥ 95% mẫu PII có cấu trúc trước khi gọi API.
- Kiểm tra tài liệu đã gỡ và nguồn ngoài quyền đọc không xuất hiện sau khi mở rộng truy xuất. Dùng một tài liệu chỉ dành cho cán bộ để thử cả hỏi đáp và truy cập URL tệp trực tiếp bằng tài khoản sinh viên. Kiểm tra tệp chứa danh sách cá nhân không xuất hiện trong chỉ mục, trích dẫn, tệp tải và payload gửi mô hình.
- Kiểm thử cấp tài khoản theo lô, mã hết hạn hoặc đã dùng, thu hồi phiên khi khóa và đặt lại mật khẩu, giới hạn đăng nhập và quota chat. Xác nhận phản hồi và nhật ký quản trị gắn đúng người thao tác.
- Rà soát cấu hình TLS, bí mật trong repo, chính sách dữ liệu từng tuyến mô hình và việc chặn bản nháp khi Validator gặp lỗi.
