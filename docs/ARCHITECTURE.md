# Architecture

## Architecture Style

Modular Monolith

## Dependency Flow

Controller -> Service -> Repository -> Database

## Lưu trữ dữ liệu

Backend lưu tệp gốc trong thư mục `uploads/` trên máy chạy ứng dụng. Repository lưu đường dẫn tệp, tài khoản và dữ liệu tài liệu trong PostgreSQL, đồng thời dùng ChromaDB cho vector embedding. ChromaDB liên kết với PostgreSQL qua `chunk_id`. PostgreSQL xác định trạng thái công bố, quyền đọc, nội dung đoạn và metadata. [Thiết kế dữ liệu](DATABASE.md)

API ghi tác vụ nạp vào PostgreSQL để một luồng xử lý nền trong cùng backend nhận và chạy. API theo dõi trạng thái qua mã tác vụ. Luồng hỏi đáp chỉ lấy các đoạn thuộc phiên bản đã công bố, đủ hiệu lực và quyền đọc. Backend phục vụ tệp đã duyệt tại `/uploads/` sau khi kiểm tra phiên truy cập và quyền nguồn. [Luồng xử lý](WORKFLOW.md), [quyền xem tệp](SECURITY.md#2-tệp-tải-lên)

## Tiến trình chạy bản đầu

- Chạy FastAPI với một worker Uvicorn. Khởi tạo Service, Repository, client dùng chung, bge-m3 và reranker một lần trong tiến trình. Giữ kết nối và dữ liệu theo request riêng biệt.
- Thực hiện suy luận cục bộ và các bước đồng bộ tốn thời gian trong thread pool có giới hạn. Dùng chung một bản chỉ mục BM25 trong bộ nhớ và đồng bộ lúc thay chỉ mục. Bộ đếm tần suất theo phút nằm trong bộ nhớ, reset khi backend khởi động lại. Quota ngày nằm trong bảng `chat_daily_usage` của PostgreSQL nên giữ qua lần khởi động lại.
- Một luồng nạp đọc tác vụ bền vững trong PostgreSQL. Khi khởi động, đưa tác vụ đang chạy dở về hàng chờ sau khi xác nhận tiến trình cũ đã dừng. Dựng chỉ mục BM25 từ PostgreSQL trước khi nhận hỏi đáp. [Tác vụ và phục hồi](DATABASE.md#4-vòng-đời-phiên-bản)

## Rules

- Controller không được truy vấn database trực tiếp.
- Business logic phải nằm trong Service.
- Repository chịu trách nhiệm truy vấn database.
- Module không được phụ thuộc vòng tròn.
- Các module giao tiếp qua interface đã định nghĩa.
- Không tự ý thay đổi kiến trúc sang Microservices.
- Tái sử dụng thành phần hiện có trước khi tạo mới.
- Sử dụng OOP
