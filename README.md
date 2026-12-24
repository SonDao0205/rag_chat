# Trợ lý hỏi đáp tài liệu PTIT

Ứng dụng web tra cứu tài liệu PTIT bằng RAG, kiểm chứng câu trả lời và hiển thị trích dẫn nguồn theo quyền đọc.

[Tài liệu dự án](docs/SUMMARY.md) · [Thiết kế giao diện](https://stitch.google.com/projects/11178388996932139917) · [Bàn giao](docs-ops/HANDOVER.md) · [Sổ tay vận hành](docs-ops/RUNBOOK.md)

## Chạy thử MVP trên máy cá nhân

MVP gồm: tạo quản trị viên đầu tiên, đổi mật khẩu tạm và cấp tài khoản; nạp tài liệu có phân quyền; hỏi đáp có trích dẫn và mở nguồn theo quyền; lịch sử phiên và đánh giá câu trả lời.

Các bước dưới đây được rà theo mã nguồn, **chưa được chạy thử** và hệ thống chưa nghiệm thu. Đường này không cần Docker. `compose.yaml` là tùy chọn, chưa được thử và mặc định không truyền các biến `MODEL_*` vào backend.

### 1. Chuẩn bị

- PostgreSQL 17.
- Python 3.13.
- Node.js 22.22.2+, 24.15+ hoặc 26, kèm npm.
- Một API mô hình tương thích OpenAI mà bạn được phép gửi dữ liệu tới (cho phần hỏi đáp).
- Mạng và dung lượng đĩa cho thư viện Python (có PyTorch) và hai mô hình ở mục 5.

```zsh
brew services start postgresql@17
createdb rag_chat_dev
```

Nếu `rag_chat_dev` đã có dữ liệu cũ, tạo database tên khác, sửa `DATABASE_URL`, và trỏ `CHROMA_PATH`, `TEMP_DIR`, `UPLOADS_DIR` sang thư mục trống: database mới phải đi cùng dữ liệu tệp và chỉ mục mới.

### 2. Cấu hình backend

```zsh
cd backend
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
[ -f .env ] || cp .env.example .env    # giữ .env đã có; không commit, không in nội dung ra log
```

Sửa `backend/.env`:

| Nhóm | Biến | Ghi chú |
| --- | --- | --- |
| Bắt buộc để khởi động | `DATABASE_URL` | Mẫu trỏ `rag_chat_dev` trên localhost |
| Giữ như mẫu khi chạy local | `CORS_ALLOWED_ORIGINS=http://localhost:5173`, `AUTH_COOKIE_SECURE=false` | Thiếu origin thì trình duyệt không gọi được API |
| Giữ như mẫu khi chạy local | `CHROMA_PATH`, `TEMP_DIR`, `UPLOADS_DIR` | Mặc định nằm trong `backend/.var/` |
| Nên đặt | `AUTH_JWT_SECRET` (từ 32 ký tự) | Để trống thì mỗi lần khởi động lại backend phải đăng nhập lại |
| **Bắt buộc để hỏi đáp** | `MODEL_API_BASE_URL` (gồm `/v1`), `MODEL_API_KEY`, `PLANNER_MODEL`, `GENERATOR_MODEL`, `VALIDATOR_MODEL` | Endpoint cần `/chat/completions` và `response_format` kiểu `json_object` |
| Tùy chọn | `PLANNER_FALLBACK_MODEL`, `GENERATOR_FALLBACK_MODEL`, `VALIDATOR_FALLBACK_MODEL` | Dùng khi mô hình chính lỗi |
| Không cần để tự thử | `EVAL_JUDGE_*`, `EVALUATOR_MODEL`, `TEST_DATABASE_URL` | `EVAL_JUDGE_*` là judge Ragas cho nghiệm thu; ứng dụng không gọi `EVALUATOR_MODEL` |

Endpoint mô hình nhận câu hỏi và trích đoạn tài liệu, nên chỉ đặt endpoint do bạn chỉ định và được phép xử lý loại dữ liệu đó, kể cả khi dùng mô hình dự phòng; ghi lại chính sách lưu giữ và chuyển tiếp dữ liệu của nó ([SECURITY.md](docs/SECURITY.md) mục 3). Gửi dữ liệu qua mạng phải dùng HTTPS; ứng dụng không tự chặn `http://`. `http://localhost` trong hướng dẫn này chỉ là kết nối web giữa trình duyệt, frontend và backend trên cùng máy, không áp dụng cho API mô hình qua mạng.

Chưa có cấu hình mô hình thì ứng dụng vẫn khởi động, tài khoản và nạp tài liệu vẫn dùng được, nhưng câu hỏi cần gọi mô hình sẽ báo lỗi dịch vụ không khả dụng. Sản phẩm không có chế độ mô hình giả.

### 3. Tạo bảng, quản trị viên đầu tiên và chạy backend

Vẫn trong `backend/`:

```zsh
.venv/bin/python -m app.core.migrate
.venv/bin/python -m app.accounts.bootstrap --email admin@example.com --full-name "Quản trị mẫu"
.venv/bin/uvicorn app.main:app --workers 1
```

- Lệnh bootstrap hỏi mật khẩu tạm hai lần, không hiện trên màn hình; không truyền mật khẩu qua tham số. Mật khẩu từ 10 ký tự, không có khoảng trắng ở đầu hoặc cuối. Email đã tồn tại thì lệnh báo lỗi và không đổi tài khoản.
- Chỉ chạy một tiến trình Uvicorn (`--workers 1`).
- Ở terminal khác, `curl http://localhost:8000/health` phải có `"database":"ok"`. Mã HTTP 200 chưa đủ, vì endpoint vẫn trả 200 khi database lỗi.

### 4. Chạy frontend

Mở terminal thứ hai từ gốc repo:

```zsh
cd frontend
npm ci
[ -f .env ] || cp .env.example .env    # giữ .env đã có
npm run dev
```

Mở `http://localhost:5173`. `VITE_API_ORIGIN` mặc định là `http://localhost:8000`. Dùng `localhost` cho cả frontend, backend và `CORS_ALLOWED_ORIGINS`; không trộn với `127.0.0.1`, nếu không cookie mở tệp nguồn hoặc CORS sẽ hỏng.

### 5. Lần dùng đầu: tải mô hình truy xuất

`BAAI/bge-m3` được tải ở lần nạp tài liệu đầu (tác vụ sẽ ở "Đang xử lý" lâu). `BAAI/bge-reranker-v2-m3` được tải ở câu hỏi đầu cần truy xuất, trong khi mỗi câu hỏi chỉ có 20 giây (`CHAT_DEADLINE_SECONDS`), nên câu đầu có thể báo quá hạn; đợi tải xong rồi thử lại. Cần mạng, hoặc cache Hugging Face đã có hai mô hình.

Có thể tải trước (tùy chọn), trong `backend/`:

```zsh
.venv/bin/python -c "from sentence_transformers import CrossEncoder, SentenceTransformer; SentenceTransformer('BAAI/bge-m3'); CrossEncoder('BAAI/bge-reranker-v2-m3')"
```

## Checklist tự thử

Chỉ dùng tệp giả lập trong `fixtures/documents/files/` và tài khoản giả, không dùng dữ liệu cá nhân thật. Các dòng dưới là kết quả **mong đợi**, chưa được xác nhận. Nội dung câu trả lời phụ thuộc mô hình bạn cấu hình.

### Quản trị viên

- [ ] Đăng nhập bằng `admin@example.com` và mật khẩu tạm; ứng dụng buộc đổi mật khẩu (từ 10 ký tự), sau đó đăng nhập lại bằng mật khẩu mới.
- [ ] Trang "Tài khoản & Phân quyền": cấp tài khoản vai trò Sinh viên, email `sv@example.com`, khóa tuyển sinh đúng dạng `K2022`, kèm mật khẩu tạm.
- [ ] Trang "Tài liệu" → "Phạm vi AI Context": thêm một nhóm và để nhóm **bật** context. Phải có nhóm trước khi nạp.
- [ ] "Thêm tài liệu", chọn `quy-che-dao-tao-mau-2026.1.txt` và điền:

  | Trường | Giá trị |
  | --- | --- |
  | Tên tài liệu | Quy chế đào tạo mẫu |
  | Đơn vị ban hành | Học viện mẫu |
  | Mã tài liệu | `doc_quy_che_dao_tao` |
  | Phiên bản | `2026.1` |
  | Nhóm tài liệu | nhóm vừa tạo |
  | Ai được đọc tài liệu | Sinh viên, Giảng viên và Quản trị viên |
  | Cho phép dùng làm AI Context | bật |
  | Khóa tuyển sinh áp dụng | `K2022` |
  | Ngày hiệu lực | 2026-09-01 |
  | Ngày hết hiệu lực | để trống |

- [ ] Nạp thêm `quy-trinh-cham-diem-giang-vien-mau.txt`: tên "Quy trình chấm điểm và phúc khảo", đơn vị "Học viện mẫu", mã `doc_cham_diem`, phiên bản `2026.1`, cùng nhóm, quyền "Giảng viên và Quản trị viên", bật AI Context, không điền khóa, hiệu lực 2026-06-01, không hết hạn.
- [ ] Cả hai tài liệu chuyển "Đang chờ" → "Đang xử lý" → "Sẵn sàng". Nếu "Lỗi nạp", xem thông báo trên giao diện và log backend.

### Sinh viên

Dùng cửa sổ riêng tư hoặc trình duyệt khác, vì cookie mở tệp nguồn dùng chung giữa các tab thường.

- [ ] Đăng nhập `sv@example.com`, đổi mật khẩu tạm, đăng nhập lại và vào trang hỏi đáp.
- [ ] Hỏi: "Sinh viên khóa 2022 cần tích lũy bao nhiêu tín chỉ để xét tốt nghiệp?" → trả lời nêu **145 tín chỉ** (Điều 2), có nguồn "Quy chế đào tạo mẫu" phiên bản 2026.1.
- [ ] Bấm nguồn trích dẫn: tệp mở ở tab mới và đúng nội dung.
- [ ] Hỏi: "Giảng viên chấm phúc khảo trong bao nhiêu ngày làm việc?" → không nhận được câu trả lời hay trích dẫn nào từ tài liệu chỉ dành cho giảng viên.
- [ ] Hỏi: "Lịch thi của em là ngày nào?" → từ chối vì ngoài phạm vi.
- [ ] Bấm "Hữu ích" hoặc "Chưa hữu ích" → hiện "Đã ghi nhận đánh giá của bạn."
- [ ] Mở lại phiên từ lịch sử ở thanh bên, tạo "Phiên hỏi đáp mới".
- [ ] Gõ `http://localhost:5173/admin/users` → không vào được trang quản trị.

### Đối chiếu quyền

- [ ] Trong cửa sổ quản trị viên, mở `http://localhost:5173/chat` và hỏi lại câu phúc khảo → trả lời nêu **5 ngày làm việc**, có nguồn là tài liệu giảng viên.
- [ ] Sao chép liên kết "Mở tệp" của tài liệu giảng viên ở trang "Tài liệu", dán vào cửa sổ sinh viên → không mở được tệp.
- [ ] Tắt context của nhóm trong "Phạm vi AI Context", sinh viên hỏi lại câu tín chỉ → không còn câu trả lời dựa trên tài liệu đó. Bật lại sau khi thử.

## Kiểm tra

Chạy từ gốc repo sau khi đã cài môi trường backend và frontend. Cần thêm database riêng cho kiểm thử (`createdb rag_chat_test`).

```zsh
TEST_DATABASE_URL=postgresql://localhost:5432/rag_chat_test zsh scripts/verify.sh foundation
```

Đích `foundation` kiểm tra hợp đồng trong `contracts/`, chạy ruff, mypy và pytest cho backend, chạy lint, typecheck, test và build cho frontend, rồi kiểm tra khoảng trắng của diff. Test cần cơ sở dữ liệu sẽ bỏ qua khi thiếu `TEST_DATABASE_URL`. Mã thoát 0 là đạt, 1 là có bước lỗi, 2 là sai cú pháp hoặc đích chưa có bước nào. Phase sau đăng ký bước mới theo hướng dẫn ở đầu `scripts/verify.sh`.
