# Phase 00 · Nền mã và hợp đồng

## Mục tiêu

Tạo điểm khởi động backend và frontend; bàn giao hợp đồng, fixture và lệnh kiểm tra để các nhóm bắt đầu độc lập.

## Phạm vi

- P0-A sở hữu `backend/app/main.py`, `backend/app/core/`, cơ chế migration nền trong `backend/migrations/` và tệp phụ thuộc backend.
- P0-B sở hữu `frontend/src/app/`, tệp khởi động, tệp phụ thuộc frontend và bố cục chung.
- P0-C sở hữu `contracts/auth/`, `contracts/documents/`, `contracts/chat/` và `contracts/interfaces.md`.
- P0-D sở hữu `scripts/verify.sh`, hướng dẫn chạy nền trong `README.md` và kiểm tra tích hợp nền. Kế hoạch này chỉ định phạm vi cho triển khai sau khi duyệt.

## Điều kiện bắt đầu và ghép

| Nhóm | Được bắt đầu khi | Được ghép khi | Song song |
| --- | --- | --- | --- |
| P0-A Backend nền | Kế hoạch được duyệt | Chạy được backend local theo cấu hình mẫu | P0-B, P0-C |
| P0-B Frontend nền | Kế hoạch được duyệt | Build được giao diện nền và cấu hình origin backend | P0-A, P0-C |
| P0-C Hợp đồng dùng chung | Kế hoạch được duyệt | Từng hợp đồng đã duyệt có fixture đúng cấu trúc | P0-A, P0-B |
| P0-D Lệnh kiểm tra và ghép nền | Biết vị trí đích từ P0-A và P0-B | P0-A, P0-B và các fixture P0-C đã bàn giao | Có thể viết trước khi A–C ghép |

P2-A có thể chuẩn bị nguồn và P4-A có thể chuẩn bị cấu trúc câu hỏi trong lúc phase này chạy.

## Đầu việc

### P0-A · Backend nền

- [x] **P0-A.1** Khởi tạo điểm vào FastAPI và cấu hình một worker Uvicorn. Thiết lập điểm khởi tạo tài nguyên chung và thread pool có giới hạn.
- [x] **P0-A.2** Tạo cấu hình mẫu cho PostgreSQL, ChromaDB, URL mô hình, thư mục tạm và `uploads/`. Kiểm tra cấu hình khi khởi động và giữ bí mật ngoài repo.
- [x] **P0-A.3** Tạo cơ chế migration nền và cơ chế đăng ký module. Bàn giao cách truyền kết nối, chủ thể đăng nhập và deadline qua ngữ cảnh request.

### P0-B · Frontend nền

- [x] **P0-B.1** Khởi tạo ứng dụng React, entry point và bố cục khung cho đăng nhập, quản trị và hỏi đáp.
- [x] **P0-B.2** Tạo client gọi API và chuẩn hóa lỗi chung ở tầng giao tiếp. Ghép cấu hình origin cho cả request và URL tệp, theo bố trí cùng site.
- [x] **P0-B.3** Bàn giao điểm đăng ký tính năng và cách nạp fixture hợp đồng để các màn hình kiểm thử độc lập.

### P0-C · Hợp đồng dùng chung

- [x] **P0-C.1** Soạn ví dụ request, response và lỗi cho đăng nhập, phiên mở tệp, quản lý người dùng và đặt lại mật khẩu.
- [x] **P0-C.2** Soạn mẫu multipart, trạng thái tác vụ nạp, metadata hiệu lực, nguồn hạn chế nhóm và đường dẫn tệp.
- [x] **P0-C.3** Soạn ví dụ cho chat và feedback, biên trao đổi chunk, truy xuất, Planner, bản nháp Generator và kết quả Validator. Ghi phiên bản mỗi hợp đồng đã duyệt để các worker dùng cùng fixture.

### P0-D · Lệnh kiểm tra và ghép nền

- [x] **P0-D.1** Tạo `scripts/verify.sh`, ánh xạ đích `foundation` và `all` sang các bước lint, kiểm tra kiểu, test và build của bộ công cụ đã duyệt. Bàn giao cách đăng ký đích `auth`, `documents`, `chat`, `delivery`.
- [x] **P0-D.2** Ghép backend và frontend thành nền chạy local. Ghi lệnh khởi động và cách chuẩn bị môi trường thử. Nếu nhóm chọn Docker, ghi lưu trữ bền vững theo yêu cầu repo.
- [x] **P0-D.3** Kiểm tra fixture chung và ghi quy trình nhận bản bàn giao theo mã nhóm. Phát hành nền và các phần hợp đồng đã duyệt cho phase sau.

## Tiêu chí nghiệm thu

Backend khởi động một worker với cấu hình mẫu trên môi trường thử. Frontend build được và đọc được cấu hình origin. Fixture dùng được độc lập bởi các worker. Đích kiểm tra nền chạy được và lỗi được báo bằng mã thoát.

## Kiểm tra

- `zsh scripts/verify.sh foundation`
- `git diff --check`
- Ghi lệnh khởi động thực tế, kết quả từng bước kiểm tra và phiên bản fixture được phát hành vào [nhật ký kế hoạch](SUMMARY.md#tiến-độ).

## Chạy lại và phục hồi

Giữ cấu hình mẫu tách bí mật, dùng kho riêng cho kiểm thử và chạy được từ checkout sạch. Nếu ghép lỗi, quay về bản nền trước lần ghép rồi áp dụng lại thay đổi của nhóm liên quan.

## Điều kiện hoàn tất

Các đích chạy nền đã kiểm tra. Mỗi hợp đồng cần dùng ở phase tiếp theo có ví dụ và trạng thái duyệt rõ ràng. Tệp dùng chung đã có một người chịu trách nhiệm ghép.
