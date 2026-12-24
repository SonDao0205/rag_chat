# Bàn giao hệ thống hỏi đáp tài liệu PTIT

Trạng thái ngày 2026-12-24: **MVP sẵn sàng bàn giao để tự chạy thử; chưa nghiệm thu thật**. "Sẵn sàng" chỉ áp dụng cho phạm vi mã và đường cài đặt local đã rà tĩnh. Lượt này không chạy ứng dụng, test, Docker hay mô hình, nên chưa có kết quả runtime nào; người dùng chốt tự chạy thử. Cách cài, chạy và checklist tự thử nằm ở [README](../README.md#chạy-thử-mvp-trên-máy-cá-nhân). P4-B.2, P4-B.3 và P4-D.3 vẫn mở. Mọi kết quả "đạt" dưới đây là của các lượt trước, dùng mô hình giả và dữ liệu mẫu tự soạn; chúng không chứng minh chất lượng trả lời.

## 1. Gói bàn giao

| Thành phần | Vị trí | Ghi chú |
| --- | --- | --- |
| Mã nguồn backend, frontend | `backend/`, `frontend/` | |
| Hợp đồng API | `contracts/` | |
| Dữ liệu mẫu | `fixtures/documents/`, `evaluation/data/` | 42 mẫu dev, 92 mẫu test (version `1.0.0`, test đóng băng); văn bản tự soạn, chưa thu thập văn bản PTIT thật (`evaluation/data/SOURCES.md`) |
| Bộ đo đánh giá | `evaluation/` | Chưa có báo cáo thật. `evaluation/results/` không đưa lên git và chỉ chứa đầu ra `--mock` khi chạy smoke |
| Kết quả e2e | `tests/e2e/FINDINGS.md` | 39 ca qua API (ASGI, PostgreSQL thật, mô hình và embedding giả), không dùng trình duyệt. F-1, D-1, D-3 đã sửa; D-2 là quan sát |
| Hướng dẫn cài đặt, vận hành, sự cố | `README.md`, `docs-ops/RUNBOOK.md` | |
| Sao lưu, phục hồi | `scripts/backup.sh`, `scripts/restore.sh`, `scripts/verify_restore.py` | |
| Báo cáo thử phục hồi | `docs-ops/RESTORE_REPORT.md` | thử thật, ghi rõ phần chưa thử |
| Tài liệu thiết kế, yêu cầu, bảo mật | `docs/` | |

## 2. Điều kiện môi trường để chạy đúng

- Một tiến trình duy nhất (`uvicorn --workers 1`): giới hạn theo phút nằm trong bộ nhớ (quota ngày lưu ở bảng `chat_daily_usage` của PostgreSQL), ChromaDB nhúng.
- API mô hình, bắt buộc để hỏi đáp: `MODEL_API_BASE_URL`, `MODEL_API_KEY`, `PLANNER_MODEL`, `GENERATOR_MODEL`, `VALIDATOR_MODEL`. `*_FALLBACK_MODEL` là tùy chọn. `EVAL_JUDGE_*` chỉ dùng khi nghiệm thu bằng Ragas; `EVALUATOR_MODEL` có trong cấu hình nhưng ứng dụng không gọi. Sản phẩm không có chế độ mô hình giả; bộ kiểm hạ tầng tự dùng mô hình giả. Lần kiểm sẵn sàng ngày 2026-12-24 chưa có biến mô hình, `EVAL_JUDGE_*` hay `backend/.env`; endpoint, tên mô hình và quyền gửi dữ liệu do người dùng quyết định.
- Tải được `BAAI/bge-m3` và `BAAI/bge-reranker-v2-m3` (cần mạng hoặc cache Hugging Face; máy bàn giao chưa có cache).
- Thư mục `UPLOADS_DIR`, `TEMP_DIR`, `CHROMA_PATH` bền vững, nằm ngoài repo, nằm trong lịch sao lưu. Riêng tự chạy thử trên máy cá nhân dùng mặc định `backend/.var/` được.
- Bảo mật: đặt `AUTH_JWT_SECRET` riêng, `AUTH_COOKIE_SECURE=true` khi chạy HTTPS, `CORS_ALLOWED_ORIGINS` đúng origin frontend. Không commit `.env`.
- Ngưỡng: `RETRIEVAL_TAU1`, `VALIDATOR_TAU2` phải là giá trị đã chốt trên tập phát triển. Chưa chốt: `backend/.env.example` để 0.5 và 0.8 là giá trị mặc định, chưa chạy dev thật.
- `CHAT_HISTORY_RETENTION_DAYS=90`.
- Đơn giá token để tính chi phí. Chưa có: `evaluation/pricing.json` đang để 0.

## 3. Danh mục nghiệm thu (theo `docs/REQUIREMENTS.md`)

Cột cuối chỉ ghi phần đã kiểm. "Mô hình giả" nghĩa là chỉ chứng minh luồng xử lý và phân quyền.

| Mục | Nội dung | Cách kiểm | Kết quả |
| --- | --- | --- | --- |
| 1 | Quản lý kho tài liệu: nạp, phiên bản, công bố, xóa | `tests/e2e` | Đạt qua API, mô hình giả |
| 2 | Hỏi đáp và định tuyến (trả lời, làm rõ, từ chối) | `tests/e2e`; chất lượng theo bảng dưới | Luồng đạt qua API, mô hình giả. Định tuyến và trả lời với mô hình thật: chưa đo |
| 3 | Kiểm chứng và trích dẫn đúng quyền đọc | `tests/e2e`, pha online của `verify_restore.py` | Quyền đọc và luồng lỗi Validator đạt, mô hình giả. Độ đúng của kiểm chứng và trích dẫn: chưa đo |
| 4 | Giao diện | Frontend `lint`, `typecheck`, `test`, `build` (Phase 03) | Kiểm tự động đạt ở Phase 03, không chạy lại. Chưa nghiệm thu trên trình duyệt, chưa so với `design/client.html` |
| 5 | Chất lượng (bảng bên dưới) | `python -m evaluation.run` với mô hình và judge thật | Chưa chạy |
| 6 | Lưu trữ, sao lưu, phục hồi | `RESTORE_REPORT.md` (2026-12-20) | Phục hồi đạt trên 2 tài liệu mẫu với mô hình giả (offline 12 OK, online 8 OK). Chưa thử khởi động lại với mô hình thật; Docker chưa thử, chỉ cần nếu chọn bàn giao bằng container |
| 7 | Tài khoản, giới hạn, thống kê, nhật ký | `tests/e2e` | Đạt qua API, mô hình giả |

### Mốc chất lượng (mục 5)

| Chỉ tiêu | Mốc | Kết quả đo |
| --- | --- | --- |
| Faithfulness | ≥ 0,85 | chưa đo |
| Answer Relevancy | ≥ 0,80 | chưa đo |
| Context Precision / Recall | ≥ 0,75 mỗi chỉ số | chưa đo |
| Trích dẫn đúng | ≥ 95% (đề xuất; đề cương ghi 100%, cần chốt) | chưa đo, cần người rà `citation_review.csv` |
| Từ chối đúng | ≥ 90%; từ chối nhầm < 10% | chưa đo |
| Độ trễ | p50 ≤ 4,5 s (tra cứu trực tiếp), p95 ≤ 10 s | chưa đo |
| Tỷ lệ lỗi | < 1% trên 200 lượt | chưa đo |
| Chi phí | ghi token và chi phí theo mô hình | chưa đo, chưa có đơn giá |

### Giới hạn của bộ đo, áp dụng khi đọc số sau này

- Ngữ cảnh chấm lấy từ `citations[].excerpt`: chỉ gồm đoạn được trích, mỗi đoạn cắt ở khoảng 300 ký tự. Đây không phải ngữ cảnh truy xuất đã đưa cho Generator, nên Faithfulness và Context Precision/Recall có thể lệch đáng kể.
- Độ trễ đo trong tiến trình qua `TestClient`, tuần tự; không phải HTTP đầu cuối.
- Token ước lượng bằng số ký tự / 3, không phải usage của nhà cung cấp.
- Cổng tỷ lệ từ chối nhầm dùng mốc < 10%, gắn nhãn "(đề xuất)" trong báo cáo vì mốc này còn chờ chốt.
- `RagasJudge` mới khởi tạo được ngoại tuyến, chưa chấm lần nào.
- Lỗi đã sửa ngày 2026-12-24: chế độ thật truyền `auth_jwt_secret` kiểu `str` nên app không khởi động được. Sửa trong `evaluation/harness.py`, có ca hồi quy trong `evaluation/tests/test_end_to_end_mock.py`.

### Ghi chú chất lượng dữ liệu (không sửa tập đóng băng)

Cả 134 mẫu có `as_of_date`, nhưng backend lọc phiên bản theo ngày hiện tại và bộ đo bỏ qua trường này. Ca hỏi theo phiên bản hoặc hiệu lực vì vậy không tái lập được theo ngày; điểm chạy theo ngày hệ thống không được coi là nghiệm thu đúng nhãn thời điểm. Đây là khoảng trống tái lập, chưa phải bằng chứng RAG sai.

- `dataset_tools/check.py` thoát 0 với 7 cảnh báo trên 6 mẫu: dev-018, test-040, test-041, test-042, test-043, test-047. Đáp án dựa vào nguồn nằm ngoài hiệu lực hoặc phạm vi khóa tại ngày nhãn.
- test-006 và test-007 không bị công cụ cảnh báo nhưng cũng không có đủ nguồn: persona không có khóa, câu hỏi không nêu khóa, trong khi cả hai bản quy chế đều giới hạn theo khóa.
- Đối chiếu nguồn tham chiếu với bộ lọc hiệu lực, quyền và khóa của ứng dụng (ước lượng lạc quan, chưa tính truy xuất và Planner): tại ngày nhãn thiếu nguồn ở dev 1/28, test 7/63 mẫu cần nguồn; tại 2026-12-24 là dev 5/28 (dev-005, 013, 017, 018, 024) và test 23/63 (test-001, 003, 005, 006, 007, 010, 011, 012, 013, 016, 017, 018, 019, 026, 027, 028, 039, 040, 041, 042, 043, 047, 050). Số này tăng khi thêm tài liệu hết hạn.

### Điều kiện còn thiếu để nghiệm thu thật

Khóa và cấu hình gửi qua kênh bí mật, không đưa vào git, báo cáo hay tin nhắn điều phối. Danh sách dưới là điều kiện nghiệm thu; tự chạy thử chỉ cần mục 1, quyền gửi dữ liệu tới endpoint mô hình (mục 3) và tải hai mô hình (mục 5). Người dùng tự điền `backend/.env`.

1. `MODEL_API_BASE_URL`, `MODEL_API_KEY`, `PLANNER_MODEL`, `GENERATOR_MODEL`, `VALIDATOR_MODEL` (mô hình dự phòng nếu dùng).
2. `EVAL_JUDGE_BASE_URL`, `EVAL_JUDGE_API_KEY`, `EVAL_JUDGE_MODEL`, `EVAL_JUDGE_EMBEDDING_MODEL`.
3. Xác nhận tuyến mô hình và judge được nhận dữ liệu, kèm chính sách lưu giữ và chuyển tiếp (`docs/SECURITY.md` mục 3).
4. Đơn giá theo vai cho `evaluation/pricing.json`.
5. Cho phép tải `BAAI/bge-m3` và `BAAI/bge-reranker-v2-m3` (chưa có trong cache).
6. Duyệt nhãn dev/test và mẫu kiểm thử độc lập; quyết định cách xử lý `as_of_date`, tài liệu đã hết hạn và test-006/007 trước khi chạy test.
7. Chốt mốc trích dẫn 95% hay 100%, người rà trích dẫn, có bàn giao bằng Docker không, một hay nhiều tiến trình.

Thứ tự khi đủ điều kiện: chạy dev, chốt cấu hình, chạy test một lần, rồi điền bảng trên.

## 4. Việc vận hành hằng ngày và khi có sự cố

Xem `docs-ops/RUNBOOK.md`: khởi động, sao lưu (dừng backend vài giây), phục hồi vào môi trường tách biệt, bảng xử lý sự cố.

## 5. Rủi ro và điểm cần quyết định

- Sao lưu cần dừng backend (không có chế độ bảo trì, ChromaDB nhúng). Thời gian dừng với dữ liệu thật chưa đo.
- Chưa có lệnh dựng lại ChromaDB từ `document_chunks`.
- Bản phục hồi thử bằng mô hình giả; chưa thử với API và bge-m3 thật, chưa thử Docker.
- Không thể mở rộng nhiều tiến trình mà không đổi thiết kế giới hạn tốc độ.
- README (Python 3.13) và tài liệu (3.10+) lệch nhau.
