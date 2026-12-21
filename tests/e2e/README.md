# Kiểm thử đầu cuối (P4-C)

Chạy nghiệp vụ và bảo mật qua `create_app(settings)` thật bằng `TestClient`, đi qua API như frontend.
Không dùng Playwright, không gọi mạng.

## Chạy

```bash
export TEST_DATABASE_URL=postgresql://localhost:5432/rag_chat_test
backend/.venv/bin/pytest tests/e2e -q -rs
```

- Thiếu `TEST_DATABASE_URL` hoặc không kết nối được PostgreSQL: mọi test bị bỏ qua kèm lý do.
- Mỗi test tạo một schema `p4w3_<hex>` riêng, chạy migration của backend rồi `DROP SCHEMA ... CASCADE`
  ở teardown, nên các test độc lập và chạy lặp lại không để lại gì.
  Kiểm: `psql "$TEST_DATABASE_URL" -Atc "select nspname from pg_namespace where nspname like 'p4w3_%'"` phải trống.
- Test tài khoản chậm vì bcrypt thật (khoảng 30 giây cho cả bộ).
- Không cần phụ thuộc mới: dùng pytest, FastAPI TestClient, psycopg, ChromaDB đã có trong `backend/.venv`.

## Thiết kế

| Thành phần | Thật hay giả |
| --- | --- |
| FastAPI app, auth, router, middleware, lỗi | Thật |
| PostgreSQL, migration, bcrypt, JWT | Thật |
| Parser PDF/DOCX/TXT, chunker, lọc PII, luồng nạp | Thật (chạy tuần tự bằng `worker.run_once()`) |
| ChromaDB + BM25 | Thật, embedder băm cục bộ (`HashingEmbedder`) |
| Mô hình Planner/Generator/Validator | Giả (`FakeModels`), không gọi mạng |
| Reranker | Giả từ vựng (`LexicalFakeReranker`) |

- Tài liệu mẫu lấy từ `fixtures/documents/catalog.json`. Ngày hiệu lực tính từ hôm nay (giờ Việt Nam)
  nên bộ test không hết hạn theo thời gian.
- `FakeModels` ghi lại mọi prompt gửi mô hình, nên test kiểm được nội dung nào tới mô hình
  (phân quyền theo role, PII).
- Luồng nạp nền của app bị dừng ngay sau khi khởi động, test tự gọi `run_once()` để thứ tự xác định.
- Không import `tests.*` của backend; phần sao chép từ test backend ghi nguồn trong chú thích `helpers.py`.

## Tệp

| Tệp | Nội dung |
| --- | --- |
| `conftest.py` | fixture `test_database_url`, `env`, `app` |
| `helpers.py` | `Env`, `E2EApp`, `FakeModels`, dữ liệu mẫu |
| `test_main_flow.py` | luồng chính: đổi mật khẩu tạm, nạp, hỏi đáp, trích dẫn, mở tệp, thống kê |
| `test_accounts_security.py` | khóa, thu hồi phiên, phân quyền, giới hạn đăng nhập |
| `test_documents.py` | hàng chờ, khởi động lại, xóa vĩnh viễn, hết hạn, context, upload xấu |
| `test_chat_bad_cases.py` | phiên người khác, PII, 429, quota, 503, 504 |
| `FINDINGS.md` | phát hiện, trạng thái từng ca, ánh xạ yêu cầu |

## Đấu nối cho điều phối viên (không sửa trong nhánh này)

- Biến môi trường: `TEST_DATABASE_URL`. Không thêm phụ thuộc.
- `scripts/verify.sh`: thêm bước và đưa vào đích `delivery`:

  ```zsh
  step_e2e_tests() ( require_backend_env && cd "$REPO_ROOT" && "$BACKEND_PYTHON" -m pytest -q -rs tests/e2e )
  ```

- Lint: `backend/.venv/bin/ruff check --config backend/pyproject.toml tests/e2e` và `ruff format --check` cùng cấu hình.
- Test `xfail(strict=True)` sẽ báo lỗi khi backend sửa xong lỗi tương ứng; khi đó gỡ dấu xfail và cập nhật `FINDINGS.md`.
