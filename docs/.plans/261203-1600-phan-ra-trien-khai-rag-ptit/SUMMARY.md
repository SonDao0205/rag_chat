# Kế hoạch triển khai trợ lý hỏi đáp PTIT

> Tạo ngày 2026-12-03 16:00:27 +07

## Mục đích

Admin cấp tài khoản và quản lý tài liệu PTIT. Người dùng tra cứu thông báo chung và quy chế áp dụng, nhận câu trả lời đã kiểm chứng, mở nguồn theo quyền và đánh giá kết quả.

## Mục tiêu

Chia công việc thành các nhóm có phạm vi tệp, đầu ra và điều kiện tích hợp rõ ràng. Mỗi nhóm có các đầu việc nhỏ để giao worker và theo dõi độc lập.

## Bối cảnh

- Repository hiện có tài liệu thiết kế, hai thư mục `backend/` và `frontend/` đang trống. Các đường dẫn mã trong kế hoạch là đích triển khai. [Điểm đọc tài liệu](../../SUMMARY.md), [quy tắc dự án](../../../AGENT.md), [kế hoạch cấp dự án](../../PLAN.md)
- Dùng Modular Monolith, một worker Uvicorn, luồng nạp nền, BM25 trong bộ nhớ, PostgreSQL và ChromaDB. Worker triển khai trong kế hoạch là người hoặc agent phụ trách một nhóm mã. [Kiến trúc](../../ARCHITECTURE.md), [quy ước](../../CONVENTIONS.md)
- API mô hình riêng có Base URL `http://monback-server:13765/v1`, dùng `/chat/completions` và `/models`. Kiểm tra khả năng kết nối, xác thực, định dạng payload và định danh mô hình trước khi nghiệm thu thực tế. [Hợp đồng API](../../API.md)

## Phạm vi

### Trong phạm vi

- Nền mã, tài khoản và quyền, nạp và quản trị tài liệu, truy xuất và hỏi đáp, đánh giá và bàn giao.
- API chat một phản hồi, làm rõ qua mã, phạm vi chung hoặc theo khóa, mở tệp đã duyệt qua `/uploads/`, xác thực và kiểm tra quyền mỗi lần truy cập.
- Chạy local, sao lưu và phục hồi. Kiểm tra Docker nếu chọn bàn giao bằng container.

### Ngoài phạm vi

- Tự đăng ký, tích hợp hệ thống quản lý sinh viên, lịch cá nhân, chat streaming, PDF scan và mở rộng backend đa worker.

## Kiến trúc và cách triển khai

Phát hành từng hợp đồng đủ dùng cho nhóm liên quan ngay khi đã duyệt, kèm fixture và tên tệp sở hữu. Giao worker dùng dữ liệu giả lập để viết và kiểm thử những phần có giao diện ổn định. Cột **Được bắt đầu khi** trong mỗi phase áp dụng cho code độc lập. Cột **Được ghép khi** yêu cầu đầu ra thật hoặc điều kiện kiểm tra đã ghi.

- Mỗi worker sửa phạm vi được giao trên một nhánh hoặc worktree riêng. Một người ghép chịu trách nhiệm cho điểm khởi động, đăng ký route, điều hướng frontend, tệp phụ thuộc, lệnh kiểm tra chung và thứ tự migration. Worker bàn giao đề xuất cho các tệp này.
- Nền tảng ghép trước, sau đó chuỗi tích hợp chính đi từ phiên và quyền → công bố tài liệu → truy xuất và kiểm chứng → API chat → nghiệm thu. Giao diện, fixture kiểm thử và bộ chấm đi song song theo hợp đồng.
- Duyệt qua checkpoint của `execute-plan` trước khi ghép thay đổi liên quan đến xác thực, quyền mở tệp, dữ liệu và migration. Các yêu cầu sửa API hoặc schema tuân theo quy tắc dự án.

## Tiến độ

- [ ] Kế hoạch được duyệt để triển khai.
- [ ] Các nhóm bàn giao và tích hợp theo điều kiện từng phase.
- [ ] Chạy kiểm tra cuối và ghi kết quả.

## Các phase

Số đầu việc chỉ đếm các ô kiểm có mã dạng `P2-B.1` trong mục **Đầu việc**. Các bước nghiệm thu và điều kiện ghép nằm ngoài số đếm.

| Phase | Nhóm | Đầu việc | Có thể làm song song |
| --- | ---: | ---: | --- |
| [00 · Nền mã và hợp đồng](phase-00-nen-ma-va-hop-dong.md) | 4 | 12 | Backend, frontend và hợp đồng bắt đầu riêng. Chuẩn bị nguồn mẫu và tập câu hỏi ở nhánh tài liệu. |
| [01 · Tài khoản và phân quyền](phase-01-tai-khoan-va-phan-quyen.md) | 3 | 9 | Tài khoản, xác thực và giao diện dùng chung hợp đồng. Giao diện bắt đầu bằng phản hồi mẫu. |
| [02 · Nạp và quản trị tài liệu](phase-02-nap-va-quan-tri-tai-lieu.md) | 7 | 21 | Nguồn mẫu, parser, chỉ mục, vòng đời, phục vụ tệp và giao diện tách việc. Ghép luồng nạp sau các đầu ra cần thiết. |
| [03 · Hỏi đáp và kiểm chứng](phase-03-hoi-dap-va-kiem-chung.md) | 8 | 24 | Client mô hình, Planner, truy xuất, Generator, Validator, làm rõ và giao diện có thể viết riêng theo fixture. |
| [04 · Nghiệm thu và bàn giao](phase-04-nghiem-thu-va-ban-giao.md) | 4 | 12 | Chuẩn bị bộ câu hỏi, bộ đo, kiểm thử đầu cuối và sao lưu theo nhóm tệp riêng. |
| **Tổng** | **26** | **78** | Một worker có thể nhận nhiều nhóm theo thứ tự phụ thuộc. |

## Thay đổi chính

- Backend theo nhóm trong `backend/app/`, migration trong `backend/migrations/`, kiểm thử trong `backend/tests/`.
- Frontend theo tính năng trong `frontend/src/`. Fixture hợp đồng dùng chung trong `contracts/`, mô tả kế hoạch trong thư mục hiện tại.
- PostgreSQL lưu trạng thái phiên, việc cấp tài khoản, phiên bản, tác vụ nạp, câu hỏi chờ làm rõ và phản hồi. ChromaDB có metadata `version_id`. Mỗi phase ghi rõ nhóm chịu trách nhiệm soạn migration và tệp cần ghép.

## Kiểm tra và nghiệm thu

`scripts/verify.sh` là đích tạo ở P0-D. Các lệnh `zsh scripts/verify.sh ...` trong plan là giao diện kiểm tra dự kiến sau khi mở nền mã. P0-D ánh xạ từng đích sang các lệnh lint, kiểm tra kiểu, test và build thực tế của stack đã duyệt. Mỗi phase đăng ký bộ kiểm tra của mình và trả mã lỗi khác 0 khi điều kiện kiểm tra thất bại.

- Chạy từng bộ kiểm tra theo phase, sau đó chạy `zsh scripts/verify.sh all` trên bản tích hợp. Ghi lệnh, kết quả, phạm vi fixture và môi trường đã dùng.
- Nghiệm thu thực tế có nạp tài liệu, đăng nhập theo vai trò, truy xuất theo khóa, hỏi bổ sung, mở nguồn đúng quyền, khởi động lại và kiểm tra khôi phục từ bản sao lưu.
- Báo kết quả Ragas và các chỉ số độ bao phủ, từ chối nhầm, trích dẫn, độ trễ, lỗi và chi phí trên tập dữ liệu, cấu hình đã ghi nhận. [Tiêu chí nghiệm thu](../../REQUIREMENTS.md)

## Chạy lại và phục hồi

- Chạy các hộp kiểm thao tác ghi trên môi trường kiểm thử riêng. Dùng fixture có định danh ổn định. Tác vụ nạp phục hồi giữ `job_id`, tránh tạo trùng chunk và vector khi thử lại.
- Nếu tích hợp lỗi, giữ nhóm ở trạng thái đang làm và quay lại bản ghép đã kiểm tra. Đối với trạng thái kho và migration, ưu tiên thử sửa tiến và phục hồi từ snapshot kiểm thử theo tài liệu phase.

## Phụ thuộc

- Giữ stack hiện có trong tài liệu. Chốt phiên bản, lệnh cài và bộ kiểm tra thực tế ở phase nền. Công nghệ mới nếu phát sinh tuân theo quy tắc đồng ý trước khi cài.
- Dữ liệu PTIT đã duyệt, quyền dùng endpoint mô hình và môi trường kiểm thử phụ thuộc cấu hình của nhóm.

## Rủi ro và cách xử lý

| Rủi ro | Cách xử lý |
| --- | --- |
| Worker ghi đè tệp chung | Một người ghép giữ quyền sửa tệp chung, nhận phần đăng ký route, migration và dependency từ từng nhóm. |
| Worker triển khai theo schema hoặc API khác nhau | Phát hành fixture cùng hợp đồng duyệt, kiểm tra fixture ở biên frontend và backend trước khi ghép. |
| Endpoint mô hình chưa khả dụng | Dùng dữ liệu giả lập để tiếp tục viết và kiểm thử. Ghi rõ phép thử thật còn thiếu trong nghiệm thu. |
| Chỉ mục và trạng thái tài liệu lệch khi lỗi giữa chừng | Tiêm lỗi trong kiểm thử nội bộ, phục hồi theo `job_id` và đối chiếu phiên bản đã công bố. |
| Nhầm quyền đọc tài liệu hoặc lộ bản nháp | Kiểm tra phân quyền ở lớp tệp và trước khi trả lời, chỉ dùng đầu ra đã kiểm chứng. |

## Phát hiện khi triển khai

Chưa có kết quả triển khai.

## Nhật ký quyết định

- 2026-12-03 16:00:27 +07 — Tách phase nền mã và chốt hợp đồng ra riêng theo lựa chọn của người dùng.
- 2026-12-03 16:00:27 +07 — Đếm mỗi đầu việc có mã đúng một lần. Dùng bảng phụ thuộc thay cho dự báo thời gian.

## Kết quả và bàn giao

Điền sau triển khai, gồm kết quả kiểm tra, sai lệch đã được duyệt và phần cần theo dõi.

## Điểm cần chốt khi thực hiện

- P0-C ghi các chi tiết còn mở của schema, ví dụ payload và cách tích hợp đã duyệt. Chốt từng phần trước khi worker viết dựa trên phần đó.
- P3-A xác nhận xác thực, định danh mô hình, định dạng endpoint và tuyến truyền được phép trước khi gửi dữ liệu thật.
- P4-A và P4-B chốt corpus, ngưỡng hoặc số lượt còn ở mức đề xuất và cấu hình nghiệm thu trước khi chạy bộ kiểm thử độc lập.
