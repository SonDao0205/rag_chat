# Quy ước phát triển

Áp dụng cùng [AGENTS.md](../AGENTS.md) và [ARCHITECTURE.md](ARCHITECTURE.md) khi triển khai bản thiết kế.

## Backend Python

- Dùng `snake_case` cho module, biến và hàm, `PascalCase` cho class, `UPPER_SNAKE_CASE` cho hằng số. Khai báo kiểu ở public interface và dữ liệu trao đổi giữa các module.
- Controller kiểm tra request, xác thực, phân quyền và ánh xạ phản hồi. Service xử lý nghiệp vụ. Repository đóng gói lưu trữ và truy xuất. Các khối tích hợp mô hình dùng interface của vai trò được định nghĩa trong pipeline.
- Khởi tạo Service, Repository và client dùng chung tại điểm khởi động của worker. Mỗi request có ngữ cảnh riêng gồm quyền, deadline và số lượt thử còn lại. [Cấu hình tiến trình](ARCHITECTURE.md#tiến-trình-chạy-bản-đầu)
- Kiểm tra cấu hình lúc khởi động. Quản lý prompt, tham số chunking, top-k, ngưỡng và cấu hình mô hình theo phiên bản để tái lập phép đo.
- Chuẩn hóa lỗi ở biên API và kiểm tra dữ liệu tại biên với mô hình, kho tri thức và hệ thống tệp. Áp dụng lỗi, quyền và tên trường theo [API.md](API.md) sau khi hợp đồng được duyệt.

## Frontend React

- Dùng `PascalCase` cho component và `camelCase` cho biến, hàm, hook. Tách xử lý gọi API khỏi phần hiển thị. Tái sử dụng UI và trạng thái đã có.
- Render nội dung câu trả lời và trích dẫn như dữ liệu. Lấy chi tiết nguồn từ dữ liệu phản hồi đã xác thực. Hiển thị quyền và trạng thái được backend xác nhận.
- Xử lý trạng thái đang chờ, cần làm rõ, từ chối, lỗi và thành công theo [yêu cầu nghiệp vụ](REQUIREMENTS.md).

## Phụ thuộc và kiểm tra

- Tái sử dụng công nghệ và thành phần đã duyệt. Khi cần công nghệ mới, giải thích mục đích, cách hoạt động, phương án thay thế, phiên bản, cách cài trên macOS, lệnh kiểm tra và cấu hình tối thiểu trước khi sử dụng. Cài đặt sau khi được người dùng đồng ý.
- Viết kiểm tra nhắm vào hành vi thay đổi, chú ý phiên bản tài liệu, retry, quyền truy cập và điều kiện chặn đầu ra. Dùng dữ liệu giả lập trong các kiểm tra chứa PII hoặc bí mật.
- Ghi lệnh build, type checking, lint và test theo cấu hình thực tế khi có mã nguồn. Áp dụng [quy trình bàn giao](WORKFLOW.md#4-quy-trình-triển-khai).
