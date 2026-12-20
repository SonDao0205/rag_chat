# Báo cáo thử phục hồi

Ngày thử: 2026-12-20, máy macOS arm64, PostgreSQL 17, Python venv của `backend/`. Mọi số liệu dưới đây lấy từ lần chạy thật trong phiên này; dữ liệu thử ở `/tmp/p4w4-*` và các database tạm đã được xóa sau khi thử.

## 1. Phạm vi và giới hạn (đọc trước)

Đã thử: sao lưu thật, phục hồi thật vào database và thư mục mới, kiểm tra offline và online, các trường hợp từ chối.

**Chưa thử / không chứng minh:**

- API mô hình thật (`MODEL_API_BASE_URL`): pha online chạy `--fake-models` (`ScriptedModel`, `LexicalFakeReranker`, `HashingEmbedder(256)`). Việc "trả lời có trích dẫn" chỉ chứng minh đường đi dữ liệu (BM25, vector, file nguồn, quyền đọc), **không** chứng minh chất lượng.
- `BAAI/bge-m3` và `BAAI/bge-reranker-v2-m3` thật (máy chưa có cache Hugging Face). Embedder trong manifest là `hashing-256`.
- Frontend.
- Docker compose: **chưa thử** (lệnh nằm trong `RUNBOOK.md`).
- `shellcheck` chưa cài, không chạy; chỉ `zsh -n`.
- Dữ liệu mẫu rất nhỏ (2 tài liệu, 7 chunk): thời gian dừng và dung lượng không ngoại suy được cho dữ liệu thật.

## 2. Dữ liệu nguồn

Database nguồn riêng, backend chạy cổng 18080 với mô hình giả; nạp 2 tài liệu (một cho sinh viên, một cho giảng viên) qua API `POST /documents`.

| Mục | Giá trị |
| --- | --- |
| Schema (`schema_migrations`) | v9 |
| Tài liệu / phiên bản / đã công bố | 2 / 2 / 2 |
| Chunk / đã công bố | 7 / 7 |
| Vector ChromaDB (embedder) | 7 (`hashing-256`) |
| Tài khoản | 3 |

## 3. Sao lưu

```zsh
zsh scripts/backup.sh --env-file <env nguồn> --target-dir <thư mục sao lưu> \
    --pid-file <pid backend> --start-cmd <lệnh khởi động lại>
```

Kết quả: thoát 0; tổng 2,26 giây; **dịch vụ dừng 2 giây**; thư mục sao lưu 372 KB; `MANIFEST.json` 8 tệp (`db.dump`, 2 tệp `uploads/`, `chroma/...`), `Manifest khớp: mọi tệp đúng sha256`. Backend khởi động lại và `/health` trả `{"status":"ok","database":"ok"}`. `--dry-run` thoát 0 và không ghi gì.

## 4. Phục hồi

```zsh
zsh scripts/restore.sh --backup <thư mục sao lưu> --target-env <env đích> \
    --serving-env <env nguồn> --confirm-target <database đích> --fake-models --port 18081
```

Thoát 0, "XONG sau 5s" (tường 4,5 giây). Dữ liệu vào đúng chỗ sau 1 giây. Pha offline **12 OK, 0 FAIL**; pha online **8 OK, 0 FAIL**:

| Pha | Kiểm tra | Kết quả |
| --- | --- | --- |
| offline | sha256 theo manifest | OK |
| offline | migration, documents, versions, published_versions, chunks, published_chunks, accounts | 9/9, 2/2, 2/2, 2/2, 7/7, 7/7, 3/3 |
| offline | ChromaDB: có collection, embedder khớp, số vector, mọi chunk đã công bố có vector | OK, `hashing-256`, 7/7, 7 chunk |
| online | `GET /health` | OK, database ok |
| online | BM25 dựng lại khi khởi động | 7 chunk, 2 phiên bản (khớp PG 7/2) |
| online | Hỏi đáp | HTTP 200, `answered`, 1 trích dẫn |
| online | `file_url` của trích dẫn | 200 |
| online | Sinh viên đọc tài liệu `student` (khớp hash) / tài liệu `lecturer` | 200 / 404 |
| online | Giảng viên đọc tài liệu `lecturer` | 200 |
| online | Xóa tài khoản thăm dò | OK |

Số tài khoản nguồn = bản phục hồi = 3 (đối chiếu trực tiếp bằng `psql`). Database nguồn và backend nguồn vẫn khỏe sau khi phục hồi (`/health` ok).

## 5. Các trường hợp từ chối và lỗi

| Trường hợp | Kết quả |
| --- | --- |
| Đích = môi trường đang phục vụ | Thoát 4, liệt kê DB và 3 thư mục bị từ chối, không đổi gì |
| Chạy lại vào đích đã có bảng | Thoát 4, "đã có bảng" |
| `--dry-run` | Thoát 0, không tạo database |
| Bản sao lưu bị sửa 1 tệp | Thoát 3, "sai băm sha256" |
| `--force-empty-target` | Xóa đích, phục hồi lại, thoát 0, offline 12 OK, online 8 OK |

## 6. Kiểm thử tự động

`backend/.venv/bin/pytest scripts/tests -q -p no:cacheprovider`: 19 test đạt (stub PostgreSQL trong tmp; một test dùng PostgreSQL thật qua `TEST_DATABASE_URL`). Bao gồm manifest, phát hiện sửa/thừa tệp, dry-run, lỗi giữa chừng phải khởi động lại dịch vụ, mật khẩu không lộ, luồng `--pid-file`, các điều kiện từ chối của restore, che DSN, đọc ChromaDB.

## 7. Phát hiện cần báo

- `docs/REQUIREMENTS.md` mục 6 nói "dừng ChromaDB an toàn", nhưng ChromaDB nhúng trong backend; script dừng cả backend (SIGTERM).
- README ghi Python 3.13, `docs/` ghi 3.10+.
- Ứng dụng chưa có lệnh dựng lại ChromaDB từ `document_chunks`; BM25 thì tự dựng lúc khởi động.
- Chưa phát hiện lỗi nghiệp vụ Phase 01–03 trong lần thử này.
