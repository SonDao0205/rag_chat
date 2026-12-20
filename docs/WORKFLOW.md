# Luồng xử lý và quy trình triển khai

Luồng nghiệp vụ dựa trên mục 3.1–3.5 của [AICourse.md](AICourse.md). Controller tiếp nhận yêu cầu, xác thực và kiểm tra dữ liệu. Service điều phối nghiệp vụ. Repository đọc và ghi kho dữ liệu. [Quy tắc kiến trúc](ARCHITECTURE.md)

## 1. Luồng nạp tài liệu

1. Controller kiểm tra quyền Admin, giới hạn 30 MB và metadata. Service kiểm tra trùng hoặc xung đột, lưu tệp vào vùng tạm riêng và ghi tác vụ `queued` vào PostgreSQL. Khi tác vụ mới đã được ghi, trả `202` kèm `job_id` và `queue_position`.
2. Một luồng nạp nền lấy tác vụ cũ nhất trong hàng chờ, chuyển sang `processing` và xử lý tuần tự. Luồng kiểm tra nội dung tệp và kết quả rà soát dữ liệu cá nhân. Chỉ dùng tệp đã duyệt để trích xuất, làm sạch, chia đoạn, lưu tệp nguồn trong `uploads/` và tạo chỉ mục Dense cùng BM25.
3. Khi cả hai chỉ mục sẵn sàng, cập nhật trạng thái công bố và tác vụ `ready` trong PostgreSQL. Bản đã nạp có thể chờ đến ngày hiệu lực. Tác vụ bị lỗi trả `failed` qua API theo dõi và kho vẫn dùng bản khác đủ điều kiện. Tệp tạm bị loại được dọn theo chính sách lưu.
4. Admin theo dõi tiến độ qua `job_id`, sửa metadata hoặc xóa vĩnh viễn tài liệu. API xóa trả `409 document_busy` nếu còn tác vụ `queued` hoặc `processing`. Ghi nhật ký người yêu cầu, kết quả nạp và thao tác xóa. [Thiết kế dữ liệu](DATABASE.md), [kiểm tra tệp tải lên](SECURITY.md#2-tệp-tải-lên)
5. Khi backend khởi động lại, luồng nạp đưa tác vụ đang chạy dở về hàng chờ và tiếp tục với cùng `job_id`. Tác vụ đã hoàn tất giữ nguyên kết quả. [Thiết kế dữ liệu](DATABASE.md)

## 2. Luồng hỏi đáp trực tuyến

API xác thực phiên, kiểm tra giới hạn tần suất và trừ quota cho lượt hỏi được chấp nhận trước khi chạy pipeline. Lượt kết thúc bằng `503` hoặc `504` được hoàn lại một đơn vị quota ngày.

| Bước | Điều kiện và chuyển tiếp |
| --- | --- |
| Chuẩn bị câu hỏi | Nếu có `clarification_id`, đọc câu đang chờ thuộc tài khoản và ghép phần bổ sung trước khi phân loại. Dùng khóa nêu trong câu hỏi, hoặc dùng khóa trong hồ sơ khi câu hỏi để trống. |
| Phân loại bằng quy tắc | Chặn yêu cầu rõ ràng ngoài phạm vi, ví dụ truy vấn lịch thi cá nhân. Yêu cầu làm rõ khi thiếu thông tin có thể đổi đáp án, ví dụ quy chế khác theo khóa. Nhận diện dấu hiệu so sánh hoặc nhiều ý riêng để gọi Planner. Câu đơn có số hiệu và ca chưa phân loại chắc thì thử truy xuất trực tiếp. |
| Lập và kiểm tra kế hoạch | Planner trả JSON có 1–4 truy vấn con. Plan Validator kiểm tra cấu trúc, mức liên quan, trùng lặp và phạm vi. Có một lần sửa kế hoạch lỗi. Nếu vẫn không hợp lệ, truy xuất bằng câu hỏi gốc. |
| Truy xuất | Dùng PostgreSQL để xác định tập `version_id` theo `access_role`, nhóm và tài liệu bật context, trạng thái công bố, hiệu lực và phạm vi khóa. Dùng cùng tập để lọc ChromaDB và BM25. Nếu tập rỗng, bỏ qua hai nhánh. Hợp nhất theo `chunk_id` bằng RRF và đọc nguồn từ PostgreSQL. Cross-Encoder xếp hạng lại khoảng 10–15 ứng viên nếu đủ. Giữ 3–5 đoạn tốt nhất nếu đủ ứng viên. |
| Decision Gate sau truy xuất | Nếu điểm cao nhất đạt τ₁, kiểm tra bằng chứng cho từng ý. Nếu nguồn cho thấy thiếu khóa áp dụng, trả yêu cầu làm rõ. Điểm thấp hoặc thiếu bằng chứng kích hoạt lượt truy xuất bổ sung nếu còn. Lượt bổ sung tăng số ứng viên trong tập phiên bản đủ điều kiện. |
| Kiểm tra bao phủ | Đủ bằng chứng và phân giải được mâu thuẫn thì sinh câu trả lời. Thiếu bằng chứng thì dùng lượt bổ sung nếu còn. Nếu vẫn thiếu hoặc metadata hiệu lực không phân giải được mâu thuẫn, từ chối kết luận. |
| Sinh và kiểm chứng | Generator nhận câu hỏi và ngữ cảnh đã chọn, trả bản nháp có trích dẫn nội dòng. Validator kiểm tra từng khẳng định chính, liên kết trích dẫn và ngưỡng τ₂. |
| Decision Gate đầu ra | Nếu đạt, trả câu trả lời và nguồn. Nếu đủ căn cứ nhưng sai câu trả lời hoặc trích dẫn, cho sửa một lần với cùng ngữ cảnh rồi kiểm chứng lại. Nếu Validator phát hiện thiếu căn cứ, dùng lượt truy xuất bổ sung nếu còn và quay lại kiểm tra bao phủ. Nếu vẫn chưa đạt và hết lượt phù hợp, từ chối an toàn. |

Ngân sách toàn request gồm tối đa một lượt truy xuất bổ sung, một lượt sửa kế hoạch và một lượt sinh lại với cùng ngữ cảnh. Có thể tạo bản nháp từ ngữ cảnh mới sau lượt bổ sung nếu ngữ cảnh đó qua kiểm tra bao phủ. Tổng thời gian xử lý tối đa 20 giây, bao gồm retry và fallback. Khi hết thời gian, dừng pipeline và trả trạng thái quá hạn. Chọn τ₁ và τ₂ trên tập phát triển rồi cố định khi chạy tập kiểm thử.

Khi cần làm rõ, lưu câu đã lọc dữ liệu cá nhân cùng trường cần bổ sung, chủ tài khoản và hạn sử dụng. Câu “điều kiện tốt nghiệp là gì?” có thể nhận `clarification_id`. Khi người dùng bổ sung “khóa 2022”, backend xử lý hai phần như một câu hỏi. Nếu phải hỏi tiếp, lưu ngữ cảnh đã bổ sung vào yêu cầu mới. [API hỏi đáp](API.md#kết-quả-hỏi-đáp)

Lịch sử hỏi đáp lưu câu hỏi đã lọc dữ liệu cá nhân, phản hồi cuối và trích dẫn theo tài khoản. Người dùng có thể tìm phiên theo tên và mở lại phiên của mình. Bản ghi chờ làm rõ vẫn được dọn khi hoàn tất hoặc hết hạn. Lịch sử phiên được lưu 90 ngày kể từ tin nhắn cuối (`CHAT_HISTORY_RETENTION_DAYS`) rồi bị dọn.

## 3. Lỗi phụ thuộc và fallback

Planner, Generator và Validator gọi API mô hình riêng do người dùng cung cấp. Chỉ chuyển dự phòng nếu vai trò có endpoint dự phòng do người dùng chỉ định.

| Tình huống | Hành vi |
| --- | --- |
| Timeout hoặc HTTP 5xx từ Planner/Generator | Thử lại tối đa một lần với backoff trong thời gian còn lại, sau đó chuyển sang cấu hình dự phòng đã duyệt cho vai trò đó. |
| HTTP 429 từ API mô hình | Dùng endpoint dự phòng nếu có. Khi hết phương án, Planner có thể dùng câu gốc theo quy tắc. Generator và Validator báo lỗi dịch vụ. |
| Lỗi phản hồi JSON của Planner | Áp dụng lượt sửa kế hoạch. Khi hết lượt hoặc không còn Planner khả dụng, tiếp tục bằng câu hỏi gốc nếu còn thời gian. |
| PostgreSQL, ChromaDB, BM25 hoặc embedding lỗi | Báo lỗi dịch vụ và ghi nhận nguyên nhân đã che dữ liệu nhạy cảm. |
| Validator lỗi | Thử mô hình dự phòng đã duyệt tối đa một lần trong thời gian còn lại. Nếu vẫn lỗi, trả trạng thái dịch vụ lỗi. Bản nháp luôn ở phía backend. |
| Generator và các cấu hình dự phòng đều lỗi | Trả trạng thái dịch vụ tạm thời không khả dụng. |

Frontend nhận một phản hồi cuối với kết quả nghiệp vụ `200`, giới hạn ứng dụng `429`, lỗi phụ thuộc `503` hoặc quá hạn `504`. Chỉ gửi nội dung câu trả lời và trích dẫn khi đã qua Validator và kiểm tra lại quyền nguồn. [Hợp đồng API](API.md), [quy tắc xuất dữ liệu](SECURITY.md#3-dữ-liệu-gửi-đến-mô-hình)

## 4. Quy trình triển khai

1. Đọc [AGENTS.md](../AGENTS.md), [kiến trúc](ARCHITECTURE.md), [quy ước](CONVENTIONS.md) và tài liệu đúng phạm vi công việc.
2. Đối chiếu [mốc triển khai](PLAN.md) với hành vi và phần mã nguồn hiện có. Chốt thay đổi hợp đồng API hoặc schema trước khi triển khai chúng.
3. Kiểm tra hành vi chính, lỗi phụ thuộc và đường fallback. Ghi rõ cấu hình, lệnh và kết quả thực tế khi chạy kiểm tra.
4. Cập nhật tài liệu liên quan cùng thay đổi nghiệp vụ. Báo cáo kiểm tra chưa thể chạy và các quyết định còn mở khi bàn giao.
