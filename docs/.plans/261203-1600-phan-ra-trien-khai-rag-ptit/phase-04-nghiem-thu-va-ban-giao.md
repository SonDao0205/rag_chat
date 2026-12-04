# Phase 04 · Nghiệm thu và bàn giao

## Mục tiêu

Nghiệm thu chức năng, quyền, chất lượng và khả năng phục hồi trên bản tích hợp. Bàn giao bằng chứng đo và hướng dẫn tái lập.

## Phạm vi

- P4-A sở hữu dữ liệu đánh giá trong `evaluation/data/` và hồ sơ nguồn đánh giá.
- P4-B sở hữu bộ chấm và cấu hình trong `evaluation/`, trừ dữ liệu của P4-A.
- P4-C sở hữu các ca đầu cuối trong `tests/e2e/`. Chuyển lỗi nghiệp vụ về đúng worker phụ trách module.
- P4-D sở hữu tài liệu vận hành và script sao lưu, phục hồi trong `scripts/`. Người ghép cập nhật đích kiểm tra tổng, hướng dẫn chạy và báo cáo bàn giao.

## Điều kiện bắt đầu và ghép

| Nhóm | Được bắt đầu khi | Được ghép khi | Song song |
| --- | --- | --- | --- |
| P4-A Tập phát triển và kiểm thử | Kế hoạch được duyệt | P2-A bàn giao nguồn đã duyệt và định danh nguồn | P0 đến P3 |
| P4-B Bộ chấm và phép đo | Đã thống nhất dạng dữ liệu với P4-A và fixture chat từ P0-C | P4-A có tập đóng băng và P3-G đã ghép để đo thật | P4-A, P4-C, P4-D |
| P4-C Kiểm thử đầu cuối | Các hợp đồng cần thiết đã có fixture P0-C | P1, P2 và P3 đã tích hợp để nghiệm thu | P4-A, P4-B, P4-D |
| P4-D Vận hành và bàn giao | Có quy trình khởi động P0-D và cấu hình kho | P2 và P3 để thử phục hồi, P4-A đến P4-C để chốt gói | Chuẩn bị song song, chốt cuối |

## Đầu việc

### P4-A · Tập phát triển và tập kiểm thử

- [ ] **P4-A.1** Soạn tập phát triển 30–50 câu phủ tra cứu trực tiếp, nhiều ý, hỏi bổ sung và ngoài phạm vi. Ghi nguồn và nhãn dự kiến.
- [ ] **P4-A.2** Soạn tập kiểm thử độc lập 80–100 mẫu. Gắn nhãn trả lời, từ chối hoặc làm rõ, thêm ca quyền đọc, ngày hiệu lực và khóa.
- [ ] **P4-A.3** Kiểm tra ranh giới giữa hai tập, đối chiếu tham chiếu nguồn và lưu phiên bản tập kiểm thử trước khi đo cuối.

### P4-B · Chất lượng, độ trễ và chi phí

- [ ] **P4-B.1** Dựng bộ đo Ragas và kiểm tra trích dẫn thủ công theo quy tắc đã chốt. Báo mẫu số, độ bao phủ và từ chối nhầm cùng Faithfulness.
- [ ] **P4-B.2** Chốt cấu hình dựa trên tập phát triển. Đo độ trễ p50/p95, lỗi kỹ thuật sau retry và chi phí theo lượt, ghi rõ số lượt và môi trường.
- [ ] **P4-B.3** Chạy trên tập kiểm thử độc lập đã đóng băng. Đối chiếu ngưỡng trong yêu cầu và ghi kết quả, cấu hình cùng các chỉ số chưa đo được.

### P4-C · Kiểm thử nghiệp vụ và bảo mật

- [ ] **P4-C.1** Chạy luồng Admin cấp tài khoản bằng email với mật khẩu tạm, người dùng đổi mật khẩu ở lần đăng nhập đầu, Admin nạp tài liệu vào hàng chờ và gán nhóm, role. Sinh viên và giảng viên hỏi theo khóa, mở trích dẫn, đánh giá, mở lại phiên cũ. Sinh viên thử tài liệu `lecturer` và tài liệu thuộc nhóm đã tắt context.
- [ ] **P4-C.2** Kiểm tra nạp dở, hàng chờ nhiều tệp, tài liệu đã xóa vĩnh viễn hoặc hết hiệu lực, tài khoản bị khóa, bỏ qua đổi mật khẩu tạm rồi đăng nhập lại, thu hồi phiên, truy cập phiên hỏi đáp của người khác, PII trong lịch sử phiên, hạn API và Validator lỗi. Đối chiếu UI, API, thống kê và trạng thái kho.
- [ ] **P4-C.3** Tạo danh sách lỗi theo mã nhóm, chuyển cho worker sở hữu, chạy lại ca lỗi sau khi ghép và ghi bằng chứng trên bản cuối.

### P4-D · Sao lưu, phục hồi và bàn giao

- [ ] **P4-D.1** Tạo script sao lưu nhất quán khi tạm ngừng ghi và nhận tác vụ mới. Ghi lại PostgreSQL, tệp đã duyệt, vùng tạm cần giữ và ChromaDB.
- [ ] **P4-D.2** Thử phục hồi trên môi trường tách biệt, dựng BM25 và kiểm tra hỏi đáp cùng quyền tệp. Nếu bàn giao Docker, tạo lại container và đối chiếu dữ liệu.
- [ ] **P4-D.3** Tổng hợp gói bàn giao theo kế hoạch dự án gồm hướng dẫn cài đặt và vận hành, dữ liệu mẫu được phép, kết quả đánh giá và báo cáo. Ghi điều kiện cấu hình còn phụ thuộc môi trường.

## Tiêu chí nghiệm thu

Có kết quả chất lượng trên tập kiểm thử cố định, bằng chứng về phân quyền và phục hồi, cùng một hướng dẫn để người khác chạy lại. Các phép thử chưa chạy được ghi với nguyên nhân và ảnh hưởng đến nghiệm thu.

## Kiểm tra

- `zsh scripts/verify.sh delivery`
- `zsh scripts/verify.sh all`
- `git diff --check`
- Ghi vị trí dữ liệu, cấu hình mô hình, kết quả chất lượng, báo cáo restore và kết quả lint, kiểm tra kiểu, test, build vào [nhật ký kế hoạch](SUMMARY.md#tiến-độ).

## Chạy lại và phục hồi

Gắn phiên bản vào corpus, cấu hình mô hình và tập câu hỏi cho mỗi lần đo. Sao lưu và phục hồi trên đích riêng có dấu thời gian. Các thao tác phục hồi dùng môi trường được xác nhận để tránh ghi đè dữ liệu đang phục vụ.

## Điều kiện hoàn tất

Kiểm tra toàn repo đã hoàn thành, kết quả nghiệp vụ và bộ đo đã ghi, gói bàn giao truy xuất được và phần vướng còn lại đã nêu rõ. Cập nhật kết quả cuối và báo cáo thực thi sau khi hoàn tất xác nhận của người dùng.
