# Sổ tay vận hành

Dành cho người vận hành hệ thống hỏi đáp tài liệu PTIT. Các lệnh chạy từ gốc repo. Mọi giá trị trong `<...>` do người vận hành điền, không ghi khóa hay mật khẩu vào tài liệu này.

## 1. Cài đặt và khởi động (chạy local)

Cần PostgreSQL 17, Python 3.13 (README ghi 3.13, tài liệu thiết kế ghi 3.10+; lấy 3.13 làm chuẩn) và Node.js có npm.

```zsh
brew services start postgresql@17
createdb rag_chat_dev
cd backend
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env            # điền giá trị, không commit
.venv/bin/python -m app.core.migrate
.venv/bin/uvicorn app.main:app --workers 1
```

- Chỉ chạy **một tiến trình** (`--workers 1`): giới hạn tốc độ, hạn mức hỏi và ChromaDB nhúng nằm trong bộ nhớ của tiến trình.
- `GET /health` trả 200 khi sẵn sàng. Mô hình `BAAI/bge-m3` và `BAAI/bge-reranker-v2-m3` tải về ở lần dùng đầu (cần mạng và dung lượng đĩa).
- Biến môi trường bắt buộc ở môi trường thật: `DATABASE_URL`, `UPLOADS_DIR`, `TEMP_DIR`, `CHROMA_PATH`, `AUTH_JWT_SECRET`, `AUTH_COOKIE_SECURE`, `CORS_ALLOWED_ORIGINS`, `MODEL_API_BASE_URL`, `MODEL_API_KEY`, `PLANNER_MODEL`, `GENERATOR_MODEL`, `VALIDATOR_MODEL`, `EVALUATOR_MODEL` (kèm `*_FALLBACK_MODEL`). Danh sách đầy đủ và giá trị mặc định: `backend/.env.example`.
- Ba thư mục dữ liệu `UPLOADS_DIR`, `TEMP_DIR`, `CHROMA_PATH` phải nằm trên ổ bền vững và nằm ngoài repo.

## 2. Sao lưu

Ứng dụng không có chế độ bảo trì và ChromaDB nằm trong tiến trình backend. Vì vậy "tạm ngừng ghi" nghĩa là **dừng backend bằng SIGTERM**: luồng nạp tài liệu hoàn tất hoặc trả lại tác vụ đang chạy (chờ tối đa 30 giây), lần khởi động sau tự đưa tác vụ `processing` về hàng chờ. (Lưu ý: `docs/REQUIREMENTS.md` mục 6 viết "dừng ChromaDB an toàn"; với kiến trúc hiện tại chỉ có thể dừng cả backend.)

```zsh
zsh scripts/backup.sh --env-file backend/.env --target-dir <thư mục sao lưu> \
    --pid-file <tệp chứa PID của uvicorn> --start-cmd '<lệnh khởi động lại backend>'
```

- Thay `--pid-file` bằng `--stop-cmd '<lệnh dừng>'` nếu chạy dưới launchd/systemd, hoặc `--assume-stopped` nếu bạn đã dừng sẵn.
- `--dry-run` chỉ in kế hoạch, không ghi gì.
- Thứ tự: dừng → `pg_dump -Fc` → thống kê → chép `uploads/`, `temp/`, `chroma/` → ghi và kiểm `MANIFEST.json` (sha256 từng tệp) **khi dịch vụ còn tắt** → khởi động lại → đổi tên `.partial` thành thư mục cuối `rag-backup-<UTC>`.
- Thời gian dịch vụ dừng được in ở dòng cuối. Mẫu thử: 2 giây với 2 tài liệu (xem `RESTORE_REPORT.md`); dữ liệu thật lớn hơn sẽ lâu hơn, chọn giờ thấp điểm.
- Lỗi giữa chừng: dịch vụ vẫn được khởi động lại, thư mục đổi thành `*.failed` (không dùng để phục hồi), mã thoát 1. Mã 3: kiểm manifest/dump thất bại. Mã 5: không khởi động lại được, **xử lý ngay**.
- Biến thay công cụ: `PG_DUMP_BIN`, `PG_RESTORE_BIN`, `PSQL_BIN`, `PYTHON_BIN`, `STOP_TIMEOUT` (giây chờ dừng, mặc định 60).
- Lịch gợi ý: hằng ngày ngoài giờ học, giữ ít nhất 7 bản; chép bản mới nhất sang máy khác. `[ĐIỀN SAU: người vận hành chốt lịch và nơi lưu]`

## 3. Phục hồi

Phục hồi **chỉ vào môi trường đích tách biệt** (database mới, ba thư mục rỗng mới). Script từ chối khi đích trùng hoặc lồng với môi trường đang phục vụ, khi `--confirm-target` sai tên, hoặc khi đích đã có dữ liệu.

```zsh
# 1. tệp env của đích: DATABASE_URL trỏ database MỚI, UPLOADS_DIR/TEMP_DIR/CHROMA_PATH là thư mục MỚI
# 2. thử khô
zsh scripts/restore.sh --backup <thư mục sao lưu> --target-env <env đích> \
    --serving-env backend/.env --confirm-target <tên database đích> --dry-run
# 3. chạy thật
zsh scripts/restore.sh --backup <thư mục sao lưu> --target-env <env đích> \
    --serving-env backend/.env --confirm-target <tên database đích>
```

Các bước: kiểm sha256 → tạo DB → `pg_restore` → chép tệp → migrate → `verify_restore.py --phase offline` → chạy backend ở cổng 18081 → `--phase online` → dừng backend (`--keep-running` để giữ).

- Mã thoát: 0 đạt, 1 lỗi, 2 sai cú pháp/thiếu công cụ, 3 bản sao lưu hỏng, 4 đích bị từ chối, 6 phục hồi xong nhưng có mục FAIL.
- `--force-empty-target` xóa database đích và nội dung thư mục đích rồi phục hồi lại (chỉ sau các kiểm tra từ chối).
- `--fake-models` chạy backend với mô hình giả để diễn tập khi chưa có API mô hình. Đó chỉ là bài diễn tập hạ tầng, **không** chứng minh chất lượng trả lời. Khi có API thật, bỏ cờ này và đặt `MODEL_*` trong env đích.
- Pha online tạo hai tài khoản thăm dò tạm trong **bản phục hồi** (mật khẩu thật không có trong sao lưu) và xóa chúng khi xong.
- Muốn chuyển bản phục hồi thành môi trường chính: dừng backend cũ, trỏ `backend/.env` sang env đích, khởi động lại, rồi hỏi một câu có trích dẫn để xác nhận.

### Dựng lại chỉ mục khi cần

- **BM25** nằm trong bộ nhớ và được dựng lại từ `document_chunks` của các phiên bản đã công bố mỗi lần khởi động (log: `Dựng lại BM25: N chunk của M phiên bản`). Không cần sao lưu riêng.
- **ChromaDB** có trong sao lưu. Nếu mất hoặc `verify_restore.py` báo thiếu vector: ứng dụng **chưa có lệnh dựng lại Chroma** (đã báo coordinator). Cách duy nhất hiện có là nạp lại tài liệu qua giao diện quản trị, hoặc viết script gọi `DenseIndex.upsert` (`backend/app/indexing/dense.py`) với chunk đọc từ `document_chunks` bằng **đúng embedder** ghi ở `chroma.embedder` trong `MANIFEST.json`. Không đổi mô hình embedding giữa chừng. `[ĐIỀN SAU: W2/W3 — lệnh chính thức nếu app bổ sung]`

## 4. Docker compose (chưa thử)

> Toàn bộ mục này **chưa thử** trên máy bàn giao. Các lệnh dựa trên `compose.yaml` (volume `postgres_data`, `uploads`, `ingestion_tmp`, `chroma_data`; backend `--workers 1`).

```zsh
docker compose up --build --wait                 # khởi động
docker compose stop backend                      # tạm ngừng ghi
mkdir -p <thư mục sao lưu>/uploads <thư mục sao lưu>/temp <thư mục sao lưu>/chroma
docker compose exec -T db pg_dump -U rag_chat -Fc --no-owner --no-acl rag_chat_dev > <thư mục sao lưu>/db.dump
# chép volume bằng container tạm, gắn volume chỉ đọc; <project> là tên project compose (docker volume ls)
for pair in uploads:uploads ingestion_tmp:temp chroma_data:chroma; do
  docker run --rm -v "<project>_${pair%%:*}:/src:ro" -v "<thư mục sao lưu>/${pair##*:}:/dst" \
      alpine sh -c 'cp -a /src/. /dst/'
done
docker compose start backend
```

Bản sao lưu bằng Docker **không có** `MANIFEST.json` (chỉ `backup.sh` ghi); nếu cần, lập sha256 tay. Phục hồi: dựng stack mới với tên project khác (`docker compose -p rag_restore up -d db`), `pg_restore` vào database mới, chép ngược vào volume mới, rồi `docker compose -p rag_restore up -d backend` và kiểm bằng `/health` và một câu hỏi có trích dẫn. Cần chạy thử trước khi dựa vào.

## 5. Xử lý sự cố

| Triệu chứng | Nguyên nhân thường gặp | Việc làm |
| --- | --- | --- |
| `backup.sh` thoát 2 | Thiếu `pg_dump`/`psql` hoặc chưa chọn cách dừng dịch vụ | `brew install postgresql@17`; thêm `--pid-file`, `--stop-cmd` hoặc `--assume-stopped` |
| `backup.sh`: "chưa thoát sau 60s" | Tác vụ nạp dài | Tăng `STOP_TIMEOUT`; dịch vụ **không** bị khởi động lại, kiểm tay rồi chạy lại |
| `backup.sh` thoát 3 hoặc 5 | Manifest/dump sai hoặc khởi động lại lỗi | Bản `*.failed`/lỗi không dùng; khởi động backend bằng tay, xem log |
| `restore.sh` thoát 4 | Đích trùng môi trường đang chạy, đích không rỗng, sai `--confirm-target` | Đọc các dòng `TỪ CHỐI`; dùng database và thư mục mới |
| `restore.sh` thoát 3 | Thiếu manifest hoặc sai sha256 | Dùng bản sao lưu khác |
| verify offline FAIL ở ChromaDB | Thiếu vector hoặc embedder khác bản gốc | Xem mục "Dựng lại chỉ mục" |
| `/health` có `database` khác `ok` | PostgreSQL tắt hoặc sai `DATABASE_URL` | `brew services list`, kiểm DSN (mật khẩu không in ra log) |
| Chat trả `429` | Vượt giới hạn tốc độ/hạn mức (trong bộ nhớ) | Chờ hoặc chỉnh `CHAT_RATE_LIMIT_PER_MINUTE`, `CHAT_DAILY_QUOTA`; khởi động lại xóa bộ đếm |
| Chat luôn từ chối | Ngưỡng `RETRIEVAL_TAU1`/`VALIDATOR_TAU2` cao hoặc chưa có tài liệu công bố | Kiểm số chunk đã công bố, ngưỡng, mô hình |
| Tài liệu mở được nhưng trích dẫn sai nội dung | Tệp `uploads/` không khớp phiên bản trong DB | Kiểm `file_hash` trong `document_versions` với sha256 tệp (verify offline đã làm bước này) |

## 6. Kiểm thử bộ script

```zsh
backend/.venv/bin/pytest scripts/tests -q -p no:cacheprovider
```

Test dùng stub PostgreSQL và dữ liệu giả trong thư mục tạm; một test dùng PostgreSQL thật qua `TEST_DATABASE_URL` (database tạm tiền tố `p4w4_`, tự xóa) và tự bỏ qua nếu không truy cập được.
