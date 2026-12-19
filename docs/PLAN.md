# Kế hoạch triển khai trợ lý hỏi đáp PTIT

Bản thiết kế để review, dựa trên mục 5–6 của [AICourse.md](AICourse.md). Các mốc là lịch dự kiến trong đề cương. Ô kiểm thể hiện điều kiện bàn giao cho quá trình triển khai.

## Giai đoạn triển khai

### Phân nhóm công việc trong Orca

- Giao mỗi nhóm có mã một worktree riêng. Dùng cột **Phạm vi và đầu ra** để giao việc, dùng cột **Phụ thuộc khi ghép** để xếp thứ tự tích hợp. Sau khi có nền mã dùng chung và hợp đồng liên quan đã được duyệt, các nhóm có thể viết mã, kiểm thử với dữ liệu giả lập và bàn giao riêng. Nhóm phụ thuộc chỉ ghép với đầu ra thật sau khi đầu ra đó sẵn sàng.
- Chỉ định một người ghép cho mỗi phase. Phase 00 bàn giao nền mã và hợp đồng. Người ghép cập nhật các tệp dùng chung như đăng ký route, điều hướng giao diện và khai báo phụ thuộc khi nhận thay đổi từ các nhóm. Nếu nhiều phase đang chạy, dùng chung một đầu mối cho các tệp này. Các nhóm sửa mã và kiểm thử trong phạm vi đã giao, kèm thay đổi dùng chung cần người ghép áp dụng.
- Khi bàn giao, ghi phạm vi đã hoàn thành, mã nhóm đã ghép, lệnh và kết quả kiểm tra, cùng cấu hình hoặc dữ liệu cần để tái hiện. Chốt phần API hoặc schema liên quan trước khi triển khai dựa trên các hợp đồng đó. Xem [quy trình triển khai](WORKFLOW.md#4-quy-trình-triển-khai).

### Phase 1 — Đăng nhập và phân quyền

**Mục tiêu.** Tài khoản do Admin cấp đăng nhập bằng email và đổi mật khẩu tạm trước khi sử dụng các quyền theo role. P0-E.1 bàn giao hợp đồng đã duyệt cho P1-A đến P1-D. Trong lúc đó có thể khởi động thu thập nguồn P2-A và chuẩn bị dữ liệu đánh giá P4-A. Mốc giao diện và phân quyền trong đề cương là 10–16/12/2026. Đưa nền mã và kiểm tra quyền lên đầu thứ tự triển khai để các nhóm nghiệp vụ dùng chung.

| Nhóm | Phạm vi và đầu ra | Phụ thuộc khi ghép |
| --- | --- | --- |
| [ ] P1-A · Tài khoản | Cấp tài khoản lẻ hoặc theo lô, gán role, khóa, mở khóa và cấp lại mật khẩu tạm. | P0-E.1 |
| [ ] P1-B · Xác thực và phiên | Đăng nhập bằng email, bắt đổi mật khẩu tạm, thu hồi phiên và giới hạn đăng nhập. | P1-A |
| [ ] P1-C · Giao diện tài khoản | Dùng Tailwind và `design/` cho màn đăng nhập, đổi mật khẩu và quản trị tài khoản của RAG. | P1-A, P1-B, P1-D |
| [ ] P1-D · Thống kê | Làm bảng thống kê theo ngày và `GET /admin/stats`. | P1-A, P1-B |

**Điều kiện hoàn tất.** Đăng nhập được bằng cả ba role và bắt đổi mật khẩu tạm cho tới khi đổi thành công. Kiểm thử phân biệt `401` khi thiếu xác thực hợp lệ và `403` khi thiếu quyền. Chạy được các kiểm tra nền và kiểm tra nghiệp vụ tài khoản. [Hợp đồng API](API.md), [bảo mật](SECURITY.md#1-xác-thực-và-phân-quyền)

### Phase 2 — Quản trị kho tài liệu

**Mục tiêu.** Admin đưa tài liệu PTIT vào kho, quản lý phiên bản, nhóm context và xóa vĩnh viễn. Mốc đề cương là 19–25/11/2026 cho thu thập và 26/11–02/12/2026 cho nạp tài liệu. P2-A chạy độc lập. P2-B, P2-C và P2-D có thể làm song song với tệp mẫu, metadata chunk và interface ghi chỉ mục đã chốt. P2-E dùng phản hồi mẫu của API quản trị.

| Nhóm | Phạm vi và đầu ra | Phụ thuộc khi ghép |
| --- | --- | --- |
| [ ] P2-A · Danh mục nguồn PTIT | Thu thập theo nhóm quy chế, học phí/học bổng và thủ tục/thông báo. Rà soát nguồn, đơn vị ban hành, phiên bản, hiệu lực và quyền sử dụng. Bàn giao danh mục và tệp mẫu để đối chiếu trích xuất. | — |
| [ ] P2-B · Đọc tệp và tạo chunk | Kiểm tra và trích xuất các định dạng được hỗ trợ. Chia bảng học phí theo dòng, lặp tiêu đề và đơn vị, đối chiếu vị trí nguồn. | P2-A để đối chiếu tệp PTIT |
| [ ] P2-C · Tạo chỉ mục | Lưu vector, `chunk_id` và `version_id` trong ChromaDB. Dựng BM25 trong bộ nhớ ở lúc khởi động và khi công bố thêm chunk. Kiểm tra tokenizer giữ trọn số hiệu văn bản. | P2-B |
| [ ] P2-D · Phiên bản và API quản trị | Triển khai tác vụ nạp khôi phục được sau khởi động lại, duyệt dữ liệu cá nhân, quản lý phiên bản, quyền context và xóa vĩnh viễn. Bảo vệ mount `/uploads/` theo quyền và hiệu lực. | P1-B, P2-B, P2-C |
| [ ] P2-E · Giao diện quản trị | Theo dõi trạng thái theo `job_id`, hiển thị hiệu lực và lịch sử, sửa metadata, nhóm, ngưỡng role và cờ context, theo dõi nạp tối đa 30 MB và xóa vĩnh viễn. | P1-C, P2-D |

**Điều kiện hoàn tất.** Soát ít nhất 20 tài liệu đại diện, với mục tiêu lỗi font hoặc mã hóa dưới 5%. Đối chiếu bảng học phí với bản gốc. Kiểm thử nạp trùng, nạp đồng thời, lỗi một chỉ mục và khởi động lại khi có tác vụ. Kiểm tra mốc hiệu lực, xóa vĩnh viễn, phạm vi từng khóa, ngưỡng role và cờ context, nguồn chứa PII và tệp mở từ trích dẫn. [Thiết kế dữ liệu](DATABASE.md), [kiểm tra upload](SECURITY.md#2-tệp-tải-lên)

### Phase 3 — Hỏi đáp, kiểm chứng và hiển thị nguồn

**Mục tiêu.** User và Admin hỏi đáp trên kho đã công bố, mở được nguồn của câu trả lời đã kiểm chứng. Mốc đề cương là 03–09/12/2026 cho truy xuất, 03–16/12/2026 cho điều phối và 10–16/12/2026 cho giao diện. P3-A đến P3-H có thể bắt đầu với dữ liệu giả lập sau khi nhóm chốt interface truy xuất, kết quả các vai trò mô hình, trạng thái chat và cấu trúc trích dẫn. Nhóm thực hiện P3-G sở hữu luồng điều phối và ghép các đầu ra backend.

| Nhóm | Phạm vi và đầu ra | Phụ thuộc khi ghép |
| --- | --- | --- |
| [ ] P3-A · Client mô hình và bảo vệ dữ liệu | Client dùng chung cho Planner, Generator và Validator qua endpoint riêng. Kiểm tra schema phản hồi, lọc PII trước khi gửi, timeout, retry và dự phòng đã chỉ định. | P1-A, hợp đồng tích hợp endpoint riêng |
| [ ] P3-B · Phân loại và lập kế hoạch | Dùng quy tắc để phân loại và xác định khi nào thiếu khóa áp dụng. Gọi Planner cho câu phức tạp và kiểm tra 1–4 truy vấn con bằng Plan Validator. | P3-A cho phần gọi Planner |
| [ ] P3-C · Truy xuất và xếp hạng | Lọc Dense và BM25 theo tập `version_id` đủ điều kiện từ PostgreSQL. Hợp nhất bằng RRF rồi xếp hạng lại bằng Cross-Encoder. | P2-C, P2-D |
| [ ] P3-D · Generator | Tạo bản nháp có trích dẫn nội dòng qua endpoint riêng, chạy mẫu tiếng Việt trên tập phát triển và chốt mô hình trước nghiệm thu. | P3-A |
| [ ] P3-E · Validator và trích dẫn | Đối chiếu từng khẳng định với đoạn nguồn và đúng phiên bản. Bàn giao kết quả kiểm chứng, lý do chưa đạt và dữ liệu trích dẫn khi đạt. | P3-A, P3-D |
| [ ] P3-F · Làm rõ câu hỏi | Lưu mã làm rõ, ghép phần bổ sung với câu gốc, kiểm tra hạn, chủ tài khoản và xử lý đồng thời. | P1-B |
| [ ] P3-G · Điều phối, API chat, lịch sử phiên và đánh giá | Ghép luồng hỏi đáp, quota và deadline 20 giây, trả một kết quả cuối, cung cấp API lịch sử phiên và feedback, kiểm tra lại quyền nguồn và tăng bộ đếm lượt hỏi. | P1-B, P1-D, P3-A đến P3-F |
| [ ] P3-H · Giao diện hỏi đáp | Hiển thị lời nhắc tham khảo, gửi phần bổ sung theo mã làm rõ, hiển thị một phản hồi cuối, tìm và mở lại phiên, mở tệp đã duyệt từ liên kết `/uploads/`. | P1-C, P3-G |

**Điều kiện hoàn tất.** Kiểm thử từ giao diện đến kho tài liệu với câu có mã văn bản, câu cần nhiều đoạn bằng chứng, câu mơ hồ, câu ngoài phạm vi và câu có nguồn mâu thuẫn. Nạp bản mới rồi hỏi lại để kiểm tra trích dẫn đổi đúng phiên bản. Kiểm thử giới hạn retry, fallback, deadline và tình huống Validator lỗi. Xác nhận API và giao diện chỉ hiển thị nội dung đã kiểm chứng. [Luồng hỏi đáp](WORKFLOW.md#2-luồng-hỏi-đáp-trực-tuyến), [tiêu chí nghiệp vụ](REQUIREMENTS.md)

### Phase 4 — Đánh giá và bàn giao

**Mục tiêu.** Có kết quả nghiệm thu tái lập được và bộ sản phẩm bàn giao. P4-A và P4-B có thể bắt đầu trong lúc các phase nghiệp vụ đang triển khai. P4-C chuẩn bị ca kiểm thử song song với hai nhóm; P4-D chuẩn bị khung báo cáo và hướng dẫn trong lúc chờ kết quả. Dùng mốc 07–09/12/2026 của đề cương cho chạy thử bộ chấm. Giữ mốc bàn giao dự kiến 15–16/12/2026 và xác nhận lại ngày nghiệm thu cuối theo tiến độ tích hợp.

| Nhóm | Phạm vi và đầu ra | Phụ thuộc khi ghép |
| --- | --- | --- |
| [ ] P4-A · Bộ câu hỏi và nhãn nguồn | Chuẩn bị cấu trúc dữ liệu, soạn tập phát triển và tập kiểm thử độc lập. Gắn đáp án, đoạn tham chiếu hoặc hành vi mong đợi. Bàn giao bản dữ liệu có phiên bản để đóng băng trước nghiệm thu. | P2-A để hoàn tất bộ câu hỏi dựa trên nguồn đã duyệt |
| [ ] P4-B · Đo chất lượng và vận hành | Chuẩn bị bộ chấm Ragas, độ bao phủ trả lời, tỷ lệ từ chối nhầm, độ trễ, tỷ lệ lỗi và chi phí. Chạy thử trên tập phát triển rồi nghiệm thu trên tập kiểm thử đã đóng băng. | P4-A để chạy theo tập câu hỏi, Phase 3 để đo đầu cuối |
| [ ] P4-C · Kiểm thử nghiệp vụ và bảo mật | Kiểm tra hỏi tiếp theo mã, quyền mở tệp, tác vụ nạp dở, xóa vĩnh viễn, phân quyền lịch sử phiên, PII và lỗi endpoint mô hình. Thực hiện sao lưu và thử khôi phục theo môi trường bàn giao. | Phase 2 cho nghiệp vụ quản trị, Phase 3 cho kiểm thử đầu cuối |
| [ ] P4-D · Báo cáo và gói bàn giao | Tổng hợp mã nguồn, kho mẫu gồm dữ liệu ChromaDB, PostgreSQL và tệp trong `uploads/` tương ứng, bộ câu hỏi JSON hoặc CSV, báo cáo kỹ thuật PDF hoặc DOCX, hướng dẫn cài đặt/vận hành, slide PPTX và bảng phân rã công việc. | P4-A, P4-B, P4-C và bản tích hợp cuối |

**Điều kiện hoàn tất.** Đóng băng dữ liệu kiểm thử và cấu hình trước lần nghiệm thu cuối. Báo cáo kết quả theo ngưỡng đã chốt, có đối chiếu trích dẫn thủ công. Chạy build, kiểm tra kiểu, lint và các bài test liên quan trên bản bàn giao. [Tiêu chí chất lượng](REQUIREMENTS.md#5-nghiệm-thu-chất-lượng), [kiểm tra bảo mật](SECURITY.md#5-kiểm-tra-trước-bàn-giao)

## Rủi ro cần kiểm chứng sớm

| Rủi ro                                    | Cách kiểm chứng và xử lý                                                                                                 |
| ----------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| PDF lỗi font hoặc bảng học phí bị đọc sai | Rà soát mẫu trong giai đoạn thu thập và đối chiếu bảng đã chuẩn hóa với tài liệu gốc.                                    |
| LLM hết quota hoặc phản hồi chậm          | Diễn tập lỗi từng vai trò. Đo p50/p95 khi bỏ Planner cho câu đơn và khi chuyển mô hình dự phòng.                         |
| Ragas chấm tiếng Việt thiếu ổn định       | Chạy thử 10 câu, dùng giám khảo độc lập với Validator, đặt nhiệt độ 0 khi cấu hình hỗ trợ và đối chiếu mẫu thủ công.     |
| Validator bỏ lọt hoặc chặn nhầm           | Đo precision/recall trên tập gán nhãn. Chọn ngưỡng trên tập phát triển và kiểm thử tình huống Validator ngừng hoạt động. |
| Lộ dữ liệu qua endpoint mô hình hoặc log | Dùng dữ liệu giả lập để kiểm tra payload đã che PII, nhật ký và chính sách endpoint trước khi gửi tài liệu thật. |

## Điểm cần chốt trong review

- Chỉ tiêu trích dẫn trong đề cương có hai mốc, 100% ở mục 5.2 và đề xuất ≥ 95% ở mục 3.7.4. Bản thảo giữ yêu cầu kiểm chứng cho mọi khẳng định chính khi chạy và giữ mốc ≥ 95% ở trạng thái đề xuất cho phép đo thực nghiệm.
- Xác nhận mốc nghiệm thu tích hợp, các giá trị trong ngoặc vuông của đề cương, ngưỡng chi phí sau khi có baseline và cách tính độ chính xác trích dẫn.
- Đã chốt thời hạn lưu lịch sử hỏi đáp là 90 ngày. JWT giữ 8 giờ. Hạn câu chờ làm rõ, giới hạn tần suất và quota dùng giá trị mặc định đặt qua biến môi trường `CHAT_*` (xem `backend/.env.example`), có thể chỉnh theo môi trường.
- URL API mô hình đã được cung cấp. Kiểm tra kết nối từ backend, xác thực và hợp đồng request/response. Chốt mô hình sau khi chạy tập phát triển và xác nhận chính sách dữ liệu của endpoint. [Tích hợp API mô hình](API.md#api-mô-hình-do-người-dùng-cung-cấp)

## Các quyết định trong bản thảo

- Hybrid Search và Cross-Encoder nằm trong phạm vi triển khai theo mục 1.3, 3.4 và lịch ở mục 6.1. Mục 5.3 của đề cương cũng nhắc các kỹ thuật này như hướng mở rộng.
- Đã duyệt thiết kế hợp đồng làm rõ qua `clarification_id`, trường hồ sơ `cohort`, lọc theo `version_id` và liên kết tệp `/uploads/` có kiểm tra quyền. [Hợp đồng API](API.md), [thiết kế dữ liệu](DATABASE.md)
- Bản đầu chạy một worker, BM25 trong bộ nhớ, phân loại theo quy tắc và trả chat một lần. Phạm vi áp dụng là chung hoặc theo khóa. Docker là lựa chọn triển khai. [Kiến trúc](ARCHITECTURE.md)

## Điều kiện hoàn thành

Áp dụng Definition of Done trong [AGENTS.md](../AGENTS.md). Mỗi hạng mục ghi điều kiện nghiệm thu, cấu hình và bằng chứng kiểm tra. Kết quả các lượt kiểm tra chưa chạy được cần ghi rõ. Trước bàn giao, chạy build, type checking, lint, các test liên quan và bộ đo ở [REQUIREMENTS.md](REQUIREMENTS.md).

## Trạng thái bàn giao tài liệu

Bản báo cáo Markdown và bộ tài liệu thiết kế đã cập nhật theo rà soát về vòng đời tài liệu, kiểm soát truy cập và nghiệm thu. Bản đề cương Word và PDF được lưu làm tài liệu nguồn. Nền mã P0-A đến P0-D đã ghép. Các hợp đồng G1–G11 của P0-E đang chờ duyệt trước khi nhóm nghiệp vụ phụ thuộc triển khai.
