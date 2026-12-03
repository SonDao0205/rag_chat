# Trợ lý hỏi đáp tài liệu PTIT

Ứng dụng web tra cứu tài liệu PTIT bằng RAG, kiểm chứng câu trả lời và hiển thị trích dẫn nguồn theo quyền đọc.

[Tài liệu dự án](docs/SUMMARY.md) · [Thiết kế giao diện](https://stitch.google.com/projects/11178388996932139917)

## Chạy nền local

Cần PostgreSQL 17, Python 3.13 và Node.js có npm. Tạo hai cơ sở dữ liệu `rag_chat_dev` cho dev và `rag_chat_test` cho kiểm thử.

```zsh
brew services start postgresql@17
createdb rag_chat_dev
createdb rag_chat_test
```

Backend chạy trong `backend/`. Sao chép `.env.example` thành `.env` rồi điền giá trị. Các biến `MODEL_*` và tên model để trống được ở Phase 00. Không commit tệp `.env`.

```zsh
cd backend
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env
.venv/bin/python -m app.core.migrate
.venv/bin/uvicorn app.main:app --workers 1
```

Backend nghe ở `http://localhost:8000` và `GET /health` trả 200 khi sẵn sàng.

Frontend chạy trong `frontend/` ở `http://localhost:5173`. Sao chép `.env.example` thành `.env` nếu backend chạy ở origin khác. Origin của frontend phải có trong `CORS_ALLOWED_ORIGINS` của backend.

```zsh
cd frontend
npm ci
cp .env.example .env
npm run dev
```

## Kiểm tra

Chạy từ gốc repo sau khi đã cài môi trường backend và frontend.

```zsh
TEST_DATABASE_URL=postgresql://localhost:5432/rag_chat_test zsh scripts/verify.sh foundation
```

Đích `foundation` kiểm tra hợp đồng trong `contracts/`, chạy ruff, mypy và pytest cho backend, chạy lint, typecheck, test và build cho frontend, rồi kiểm tra khoảng trắng của diff. Test cần cơ sở dữ liệu sẽ bỏ qua khi thiếu `TEST_DATABASE_URL`. Mã thoát 0 là đạt, 1 là có bước lỗi, 2 là sai cú pháp hoặc đích chưa có bước nào. Phase sau đăng ký bước mới theo hướng dẫn ở đầu `scripts/verify.sh`.
