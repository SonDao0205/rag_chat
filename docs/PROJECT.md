# Trợ lý hỏi đáp tài liệu PTIT

Bản thiết kế dựa trên mục 1, 3.6 và 4 của [AICourse.md](AICourse.md). Ứng dụng web giúp sinh viên, giảng viên và cán bộ tra cứu quy chế, học phí, học bổng, thủ tục hành chính và thông báo lịch học hoặc lịch thi chung từ tài liệu chính thức.

## Đối tượng và chức năng

- **User** dùng tài khoản do Admin cấp để hỏi, xem đoạn trích, mở tệp nguồn được cấp quyền và đánh giá câu trả lời. Nhóm đọc gồm sinh viên và cán bộ. Mỗi tài liệu có danh sách nhóm được đọc.
- **Admin** cấp tài khoản riêng lẻ hoặc theo lô, quản lý nhóm đọc, khóa và hỗ trợ đặt lại mật khẩu. Admin quản lý PDF có lớp văn bản, DOCX, TXT qua tác vụ nạp bất đồng bộ, xem lịch sử, sửa metadata, gỡ và khôi phục tài liệu. Tự đăng ký bị tắt.
- Hệ thống làm rõ câu hỏi mơ hồ, từ chối khi thiếu căn cứ hoặc ngoài phạm vi và thông báo riêng khi dịch vụ lỗi. Thông tin trong câu trả lời hỗ trợ tra cứu. Quyết định và xử lý thủ tục vẫn thuộc cán bộ có thẩm quyền.

## Kiến trúc và công nghệ theo đề cương

Backend là Modular Monolith với luồng phụ thuộc `Controller → Service → Repository → Database`. Giao diện web gọi API của backend. Luồng nạp tài liệu và luồng hỏi đáp có trách nhiệm riêng, dùng chung kho tri thức. [Quy tắc kiến trúc](ARCHITECTURE.md), [luồng xử lý](WORKFLOW.md)

| Thành phần | Công nghệ nêu trong đề cương | Trách nhiệm |
| --- | --- | --- |
| Giao diện | ReactJS | Chat, trạng thái xử lý, trích dẫn và quản trị tài liệu. |
| Backend | Python 3.10+, FastAPI, Uvicorn | Một worker phục vụ API xác thực, hỏi đáp, quản trị và mở tài liệu trong trình duyệt. |
| Pipeline và gọi mô hình | LangChain và API mô hình riêng do người dùng cung cấp | LangChain hỗ trợ nạp tài liệu. Backend gọi endpoint riêng cho Planner, Generator và Validator. |
| Dữ liệu nghiệp vụ | PostgreSQL | Lưu tài khoản, vai trò, mật khẩu băm, bản ghi tài liệu và phiên bản, đường dẫn đến tệp gốc, văn bản chunk và metadata. |
| Tệp tài liệu gốc | Thư mục cục bộ `uploads/` | Lưu tệp PDF, DOCX và TXT trên máy chạy backend. |
| Kho vector và truy xuất | ChromaDB Persistent, BM25, RRF, Cross-Encoder | Lưu vector, `chunk_id` và mã phiên bản trong ChromaDB. Dựng BM25 trong bộ nhớ từ PostgreSQL, tìm kiếm kết hợp và xếp hạng lại. |
| Mô hình | BAAI/bge-m3, bge-reranker-v2-m3, mô hình do endpoint riêng cung cấp | Tạo embedding và xếp hạng lại cục bộ. Đánh giá ứng viên Generator, gồm Llama 3 nếu endpoint hỗ trợ, trên tập phát triển trước khi chốt. |
| Đánh giá | Ragas | Đo chất lượng truy xuất và trả lời trên tập nghiệm thu độc lập. |
| Môi trường chạy tùy chọn | Docker | Đóng gói ứng dụng và kiểm thử lưu trữ bền vững khi chạy bằng container. Có thể phát triển và chạy trực tiếp trên máy. |

Phân công phần backend theo nghiệp vụ quản trị tài liệu, hỏi đáp và xác thực. Khối đánh giá dùng tập câu hỏi riêng để chạy nghiệm thu. [Quy ước phát triển](CONVENTIONS.md), [hợp đồng API dự kiến](API.md)

## Ngoài phạm vi

- Huấn luyện LLM từ đầu hoặc fine-tuning.
- Tích hợp trực tiếp LMS, hệ thống quản lý sinh viên và cơ sở dữ liệu nghiệp vụ PTIT.
- Tra cứu lịch học, lịch thi hoặc hồ sơ theo cá nhân.
- Xử lý ảnh, PDF scan, chữ viết tay phức tạp, âm thanh, video và hỏi đáp bằng giọng nói.
- Trả lời ngoài kho tài liệu đã duyệt hoặc thay thế tư vấn và quyết định chính thức của trường.
