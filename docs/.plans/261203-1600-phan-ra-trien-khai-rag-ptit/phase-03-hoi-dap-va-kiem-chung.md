# Phase 03 · Hỏi đáp và kiểm chứng

## Mục tiêu

Trả lời từ kho đã công bố, xử lý hỏi bổ sung đúng tài khoản và đưa ra một phản hồi cuối có trích dẫn đã kiểm chứng.

## Phạm vi

- P3-A sở hữu `backend/app/models/`. P3-B sở hữu `backend/app/chat/routing/`. P3-C sở hữu `backend/app/retrieval/`.
- P3-D sở hữu `backend/app/chat/generation/`. P3-E sở hữu `backend/app/chat/verification/`. P3-F sở hữu `backend/app/chat/clarification/` và đề xuất migration câu hỏi chờ.
- P3-G sở hữu `backend/app/chat/service.py`, `backend/app/chat/routes.py`, `backend/app/chat/feedback/` và đề xuất migration feedback. Người ghép đăng ký route và thứ tự migration.
- P3-H sở hữu `frontend/src/chat/`. Mỗi nhóm thêm kiểm thử cùng module trong thư mục test tương ứng.

## Điều kiện bắt đầu và ghép

| Nhóm | Được bắt đầu khi | Được ghép khi | Song song |
| --- | --- | --- | --- |
| P3-A Client mô hình | P0-A và interface vai trò P0-C | Qua kiểm thử phản hồi giả lập. Xác minh endpoint để chạy thật | P3-B đến P3-F |
| P3-B Phân loại và Planner | P0-A, fixture Planner P0-C | P3-A cho phần gọi Planner | P3-C đến P3-F |
| P3-C Truy xuất | P0-A, fixture chunk và nguồn P0-C | P2-C, P2-D và corpus đã công bố từ P2-E | P3-A, P3-B, P3-D đến P3-F |
| P3-D Generator | P0-A, fixture nguồn và bản nháp P0-C | P3-A; đối chiếu đầu ra với P3-E | P3-E dùng bản nháp fixture |
| P3-E Validator | P0-A, fixture bản nháp P0-C | P3-A và xác nhận tương thích với P3-D | P3-D dùng interface kết quả đã duyệt |
| P3-F Làm rõ | P0-A và fixture `clarification_id` P0-C | P1-B để kiểm tra chủ thể và phiên | P3-A đến P3-E |
| P3-G Điều phối, API và feedback | P0-A, fixture phân nhánh và lỗi P0-C | P1-B và P3-A đến P3-F | Có thể viết và kiểm thử điều phối trước bằng fixture |
| P3-H Giao diện chat | P0-B và fixture chat P0-C | P1-C, P2-F và P3-G để nghiệm thu trình duyệt | P3-A đến P3-G |

## Đầu việc

### P3-A · Client mô hình và bảo vệ dữ liệu

- [ ] **P3-A.1** Cấu hình Base URL và endpoint mô hình ở backend. Dùng `/models` để kiểm tra định danh và thử `/chat/completions` từ môi trường chạy bằng dữ liệu giả lập, xác minh xác thực và cấu trúc phản hồi.
- [ ] **P3-A.2** Nối client dùng chung với ba vai trò, kiểm tra schema phản hồi và lọc dữ liệu cá nhân trước khi gửi. Ghi mã yêu cầu và thời lượng theo chính sách log.
- [ ] **P3-A.3** Áp dụng timeout, retry và dự phòng khi đã được cấu hình hợp lệ. Chuẩn hóa kết quả lỗi và kiểm thử tình huống lỗi nhà cung cấp bằng phản hồi giả lập.

### P3-B · Phân loại và lập kế hoạch

- [ ] **P3-B.1** Dùng quy tắc nhận diện câu trực tiếp, câu nhiều ý hoặc so sánh, câu thiếu đối tượng và yêu cầu rõ ràng ngoài phạm vi. Câu chưa phân loại chắc thử truy xuất trực tiếp.
- [ ] **P3-B.2** Gọi Planner cho câu phức tạp. Kiểm tra 1–4 truy vấn con theo cấu trúc, liên quan và phạm vi. Loại trùng.
- [ ] **P3-B.3** Thử sửa kế hoạch một lần rồi dùng câu gốc khi vẫn lỗi. Bàn giao tín hiệu làm rõ và các đường phân nhánh cho P3-G.

### P3-C · Truy xuất và xếp hạng

- [ ] **P3-C.1** Dùng PostgreSQL chọn tập `version_id` theo quyền, hiệu lực và khóa. Khi tập rỗng, bỏ qua tìm kiếm. Lọc cả Dense và BM25 theo cùng tập phiên bản.
- [ ] **P3-C.2** Hợp nhất theo `chunk_id` bằng RRF, đọc nội dung nguồn và xếp hạng lại bằng Cross-Encoder. Giữ metadata trích dẫn và lọc nguồn đã mất quyền.
- [ ] **P3-C.3** Triển khai đầu ra có điểm và chứng cứ theo từng truy vấn. Kiểm thử số hiệu, tài liệu theo khóa và lượt tìm thêm tăng số ứng viên mà vẫn giữ tập quyền.

### P3-D · Generator

- [ ] **P3-D.1** Tạo bản nháp qua endpoint riêng từ câu hỏi và đoạn đã lọc. Gắn trích dẫn nội dòng theo mã nguồn mà backend cấp.
- [ ] **P3-D.2** Chuẩn hóa bản nháp và kiểm tra biểu diễn của các khẳng định, số liệu và liên kết nguồn để P3-E kiểm chứng.
- [ ] **P3-D.3** Chạy mẫu tiếng Việt trên tập phát triển, gồm Llama 3 nếu endpoint hỗ trợ. Ghi độ đúng số liệu, trích dẫn và độ trễ để chọn Generator.

### P3-E · Validator và dựng trích dẫn

- [ ] **P3-E.1** Đối chiếu từng khẳng định với đoạn nguồn và đúng phiên bản. Kiểm tra tính hợp lệ của mã trích dẫn.
- [ ] **P3-E.2** Trả kết quả đạt, thiếu bằng chứng, cần sửa hoặc lỗi kỹ thuật theo interface. Dựng dữ liệu trích dẫn từ metadata backend cho bản đạt.
- [ ] **P3-E.3** Kiểm thử nguồn sai phiên bản, số liệu thiếu căn cứ, nguồn mâu thuẫn và lỗi Validator. Xác nhận kết quả lỗi không đưa bản nháp sang frontend.

### P3-F · Làm rõ câu hỏi

- [ ] **P3-F.1** Lưu mã làm rõ, chủ tài khoản, câu hỏi đã lọc và thời hạn. Chuẩn bị migration và dọn nội dung khi hoàn tất hoặc hết hạn.
- [ ] **P3-F.2** Ghép phần bổ sung với câu gốc trước khi phân loại. Ưu tiên khóa nêu trong câu, sau đó mới dùng khóa trong hồ sơ.
- [ ] **P3-F.3** Kiểm tra mã hết hạn, mã thuộc tài khoản khác, gửi đồng thời, làm rõ tiếp và thử lại sau lỗi kỹ thuật.

### P3-G · Điều phối, API chat và đánh giá trả lời

- [ ] **P3-G.1** Ghép chuẩn bị câu hỏi, phân loại, truy xuất, kiểm tra bao phủ, Generator và Validator. Giới hạn một lần truy xuất thêm và một lượt sửa bản nháp khi đủ căn cứ.
- [ ] **P3-G.2** Áp dụng xác thực, quota và deadline tổng 20 giây. Ánh xạ `200`, `429`, `503`, `504` và kiểm tra lại quyền nguồn trước khi trả phản hồi cuối.
- [ ] **P3-G.3** Cấp `answer_id` và xử lý feedback của đúng người nhận. Chỉ ghi nội dung phản hồi đã lọc cùng định danh nguồn theo chính sách lưu.

### P3-H · Giao diện hỏi đáp

- [ ] **P3-H.1** Gửi câu hỏi, hiển thị đang xử lý và một phản hồi cuối. Thêm câu nhắc tham khảo theo yêu cầu giao diện.
- [ ] **P3-H.2** Hiển thị yêu cầu làm rõ và gửi `supplement` với `clarification_id`. Hiển thị từ chối, hết hạn, lỗi dịch vụ và thời gian chờ quota.
- [ ] **P3-H.3** Hiển thị trích dẫn, mở `file_url` theo origin backend và gửi đánh giá theo `answer_id`. Kiểm tra đường tạo phiên và mở PDF trên UI tích hợp.

## Tiêu chí nghiệm thu

Một câu số hiệu, một câu nhiều ý và một câu hỏi tiếp nhận đúng kết quả. Khi thiếu nguồn, Planner lỗi hoặc Validator lỗi, hệ thống thực hiện đường xử lý đã định và không gửi bản nháp. Giao diện mở đúng nguồn còn quyền, hiển thị lỗi kỹ thuật riêng và gửi feedback được.

## Kiểm tra

- `zsh scripts/verify.sh chat`
- `git diff --check`
- Chạy kiểm thử với endpoint mô hình giả lập để xác minh lỗi. Chạy lại các ca đại diện qua endpoint riêng khi kết nối và quyền dữ liệu đã được xác nhận. Ghi trạng thái, trích dẫn, độ trễ và cấu hình mô hình vào [nhật ký kế hoạch](SUMMARY.md#tiến-độ).

## Chạy lại và phục hồi

Dùng kho kiểm thử riêng cho case xử lý đồng thời và fixture quyết định cho response mô hình. Sau lỗi tích hợp, giữ hợp đồng hiện hành và chạy lại nhóm test bị ảnh hưởng. Xác nhận bản nháp và dữ liệu ngoài quyền vẫn bị chặn trước khi ghép lại.

## Điều kiện hoàn tất

API chat và frontend hoạt động qua kho đã công bố. Đã kiểm tra làm rõ, thiếu quyền, deadline và Validator lỗi. Nếu endpoint thật còn vướng, ghi riêng kết quả giả lập và phần nghiệm thu thực tế cần hoàn tất.
