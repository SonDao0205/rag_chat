# Bàn giao hệ thống hỏi đáp tài liệu PTIT

Trạng thái: bản nháp của W4 (P4-D). Các phần đánh dấu `[ĐIỀN SAU: ...]` do W2/W3 và người vận hành hoàn tất; không coi là đã xong.

## 1. Gói bàn giao

| Thành phần | Vị trí | Ghi chú |
| --- | --- | --- |
| Mã nguồn backend, frontend | `backend/`, `frontend/` | |
| Hợp đồng API | `contracts/` | |
| Dữ liệu mẫu | `fixtures/documents/` | `[ĐIỀN SAU: W2 — tập đánh giá trong evaluation/data/ nếu có]` |
| Kết quả đánh giá | `evaluation/results/` | `[ĐIỀN SAU: W2 — số liệu Faithfulness, Relevancy, Precision/Recall, trích dẫn, từ chối, độ trễ, lỗi, chi phí]` |
| Kết quả e2e | `tests/e2e/FINDINGS.md` | `[ĐIỀN SAU: W3 — tóm tắt phát hiện e2e]` |
| Hướng dẫn cài đặt, vận hành, sự cố | `README.md`, `docs-ops/RUNBOOK.md` | |
| Sao lưu, phục hồi | `scripts/backup.sh`, `scripts/restore.sh`, `scripts/verify_restore.py` | |
| Báo cáo thử phục hồi | `docs-ops/RESTORE_REPORT.md` | thử thật, ghi rõ phần chưa thử |
| Tài liệu thiết kế, yêu cầu, bảo mật | `docs/` | |

## 2. Điều kiện môi trường để chạy đúng

- Một tiến trình duy nhất (`uvicorn --workers 1`): giới hạn tốc độ và hạn mức nằm trong bộ nhớ, ChromaDB nhúng.
- API mô hình: `MODEL_API_BASE_URL`, `MODEL_API_KEY`; `PLANNER_MODEL`, `GENERATOR_MODEL`, `VALIDATOR_MODEL`, `EVALUATOR_MODEL` và `*_FALLBACK_MODEL`. Chưa có thì hỏi đáp không chạy được; bộ kiểm hạ tầng dùng mô hình giả. `[ĐIỀN SAU: người vận hành — endpoint và tên mô hình thật]`
- Tải được `BAAI/bge-m3` và `BAAI/bge-reranker-v2-m3` (cần mạng hoặc cache Hugging Face; máy bàn giao chưa có cache).
- Thư mục `UPLOADS_DIR`, `TEMP_DIR`, `CHROMA_PATH` bền vững, nằm ngoài repo, nằm trong lịch sao lưu.
- Bảo mật: đặt `AUTH_JWT_SECRET` riêng, `AUTH_COOKIE_SECURE=true` khi chạy HTTPS, `CORS_ALLOWED_ORIGINS` đúng origin frontend. Không commit `.env`.
- Ngưỡng: `RETRIEVAL_TAU1`, `VALIDATOR_TAU2` phải là giá trị đã chốt trên tập phát triển. `[ĐIỀN SAU: W2 — giá trị đã chốt]`
- `CHAT_HISTORY_RETENTION_DAYS=90`.
- Đơn giá token để tính chi phí. `[ĐIỀN SAU: người vận hành — đơn giá theo mô hình]`

## 3. Danh mục nghiệm thu (theo `docs/REQUIREMENTS.md`)

Ghi kết quả thật vào cột cuối; để trống nếu chưa kiểm.

| Mục | Nội dung | Cách kiểm | Kết quả |
| --- | --- | --- | --- |
| 1 | Quản lý kho tài liệu: nạp, phiên bản, công bố, xóa | `[ĐIỀN SAU: W3 — e2e]` | |
| 2 | Hỏi đáp và định tuyến (trả lời, làm rõ, từ chối) | `[ĐIỀN SAU: W2/W3]` | |
| 3 | Kiểm chứng và trích dẫn đúng quyền đọc | verify_restore pha online kiểm quyền đọc file; phần còn lại `[ĐIỀN SAU: W3]` | |
| 4 | Giao diện | `[ĐIỀN SAU: W3]` | |
| 5 | Chất lượng (bảng bên dưới) | `[ĐIỀN SAU: W2]` | |
| 6 | Lưu trữ, sao lưu, phục hồi | `RESTORE_REPORT.md`; nạp một tài liệu, hỏi, khởi động lại, hỏi lại | Phục hồi: đạt trên dữ liệu mẫu với mô hình giả. Docker: chưa thử |
| 7 | Tài khoản, giới hạn, thống kê, nhật ký | `[ĐIỀN SAU: W3]` | |

### Mốc chất lượng (mục 5)

| Chỉ tiêu | Mốc | Kết quả đo |
| --- | --- | --- |
| Faithfulness | ≥ 0,85 | `[ĐIỀN SAU: W2]` |
| Answer Relevancy | ≥ 0,80 | `[ĐIỀN SAU: W2]` |
| Context Precision / Recall | ≥ 0,75 mỗi chỉ số | `[ĐIỀN SAU: W2]` |
| Trích dẫn đúng | ≥ 95% (đề xuất; đề cương ghi 100%, cần chốt) | `[ĐIỀN SAU: W2/W3]` |
| Từ chối đúng | ≥ 90%; từ chối nhầm < 10% | `[ĐIỀN SAU: W2]` |
| Độ trễ | p50 ≤ 4,5 s (tra cứu trực tiếp), p95 ≤ 10 s | `[ĐIỀN SAU: W2]` |
| Tỷ lệ lỗi | < 1% trên 200 lượt | `[ĐIỀN SAU: W2]` |
| Chi phí | ghi token và chi phí theo mô hình | `[ĐIỀN SAU: W2]` |

## 4. Việc vận hành hằng ngày và khi có sự cố

Xem `docs-ops/RUNBOOK.md`: khởi động, sao lưu (dừng backend vài giây), phục hồi vào môi trường tách biệt, bảng xử lý sự cố.

## 5. Rủi ro và điểm cần quyết định

- Sao lưu cần dừng backend (không có chế độ bảo trì, ChromaDB nhúng). Thời gian dừng với dữ liệu thật chưa đo. `docs/REQUIREMENTS.md` mục 6 cần sửa chữ "dừng ChromaDB".
- Chưa có lệnh dựng lại ChromaDB từ `document_chunks`.
- Bản phục hồi thử bằng mô hình giả; chưa thử với API và bge-m3 thật, chưa thử Docker.
- Không thể mở rộng nhiều tiến trình mà không đổi thiết kế giới hạn tốc độ.
- README (Python 3.13) và tài liệu (3.10+) lệch nhau.
