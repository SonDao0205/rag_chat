# Tài liệu trợ lý hỏi đáp PTIT

Ứng dụng web tra cứu văn bản nội bộ PTIT bằng RAG có điều phối và kiểm chứng nguồn. Backend dùng Modular Monolith, giao diện ReactJS, PostgreSQL cho dữ liệu nghiệp vụ và ChromaDB cho vector. Các tài liệu thiết kế đang ở trạng thái để review.

## Agent Context Guide

Đọc trang này trước khi lập kế hoạch hoặc triển khai. Nạp tài liệu theo phạm vi công việc và ưu tiên quy ước phát triển khi viết mã. Hỏi người dùng trước khi thay đổi rộng nếu tài liệu xung đột với mã hoặc yêu cầu. [Quy tắc dự án](../AGENTS.md)

## Kiến trúc

| Tài liệu | Nội dung |
| --- | --- |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Modular Monolith, một worker backend và luồng nạp nền. |
| [WORKFLOW.md](WORKFLOW.md) | Phục hồi tác vụ nạp, phân loại, làm rõ, truy xuất và xử lý lỗi. |
| [DATABASE.md](DATABASE.md) | Lưu trữ, tác vụ nạp, nhóm đọc, hiệu lực và thứ tự phiên bản. |
| [SECURITY.md](SECURITY.md) | Cấp tài khoản, quyền đọc, giới hạn tần suất, dữ liệu cá nhân và nhật ký. |

## Mã nguồn và tích hợp

| Tài liệu | Nội dung |
| --- | --- |
| [API.md](API.md) | Hợp đồng hỏi đáp, quản trị, mở tệp và tổng quan tích hợp endpoint mô hình riêng. |

## Quy ước phát triển

| Tài liệu | Nội dung |
| --- | --- |
| [CONVENTIONS.md](CONVENTIONS.md) | Quy ước backend, frontend, phụ thuộc và kiểm tra. |

## Yêu cầu dự án

| Tài liệu | Nội dung |
| --- | --- |
| [PROJECT.md](PROJECT.md) | Đối tượng, phạm vi và công nghệ theo đề cương. |
| [REQUIREMENTS.md](REQUIREMENTS.md) | Hành vi nghiệp vụ, tiêu chí nghiệm thu, cách đo và lưu trữ khi chạy local hoặc Docker. |

## Báo cáo, kế hoạch và tài liệu nguồn

| Tài liệu | Nội dung |
| --- | --- |
| [PLAN.md](PLAN.md) | Mốc triển khai, phân công, đầu ra và điểm cần review. |
| [AICourse.md](AICourse.md) | Báo cáo thiết kế và phương pháp nghiệm thu. |
| [CHECK.md](CHECK.md) | Rà soát tính khả thi và vị trí các mục đã cập nhật trong thiết kế. |
| [AI Course.docx](AI%20Course.docx) | Đề cương dạng Word. |
| [AI Course.pdf](AI%20Course.pdf) | Đề cương dạng PDF. |
