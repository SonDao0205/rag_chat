# Bộ đánh giá RAG (Phase 04, P4-B)

Chạy câu hỏi của bộ dữ liệu qua ứng dụng backend thật (`app.main.create_app`, `POST /chat`) và đo:
chất lượng Ragas, độ trễ p50/p95, tỷ lệ lỗi, token/chi phí và trích dẫn (rà thủ công).
Báo cáo so từng chỉ số với ngưỡng nghiệm thu ở `docs/REQUIREMENTS.md` §5.

## Cài đặt

```bash
backend/.venv/bin/pip install -r backend/requirements-dev.txt   # nếu chưa có venv
backend/.venv/bin/pip install -r evaluation/requirements.txt    # ragas==0.4.4
```

Cần PostgreSQL. Harness tạo một schema tạm (`eval_<hex>`), áp migration, chạy xong thì xóa schema.
Đặt `EVAL_DATABASE_URL` (hoặc `TEST_DATABASE_URL`) trỏ tới một database có quyền tạo schema.

Dữ liệu nằm ở `evaluation/data/` (do nhóm dữ liệu giữ): `dev.jsonl`, `test.jsonl`,
`corpus_manifest.json`, `VERSION.json`, `corpus/`. Đổi thư mục bằng `--data-dir`.

## Chạy mock (không cần khóa, không gọi mạng)

```bash
export TEST_DATABASE_URL=postgresql://localhost:5432/rag_chat_test
backend/.venv/bin/python -m evaluation.run --split dev --label smoke --mock
```

Mock dùng `HashingEmbedder`, reranker từ vựng, mô hình giả tất định (Planner/Generator/Validator
theo quy tắc) và judge giả. **Số liệu mock chỉ chứng tỏ đường ống chạy, "mock, không phải số đo
chất lượng"**; báo cáo mang dòng cảnh báo này.

Khi chưa có `evaluation/data/`, thử đường ống bằng dữ liệu giả của test:
`--data-dir evaluation/tests/fixtures`.

## Chạy thật

Đặt biến môi trường (thiếu biến nào, chương trình thoát mã 2 và chỉ nêu tên biến):

| Biến | Dùng cho |
| --- | --- |
| `MODEL_API_BASE_URL`, `MODEL_API_KEY` | endpoint tương thích OpenAI của Planner/Generator/Validator |
| `PLANNER_MODEL`, `GENERATOR_MODEL`, `VALIDATOR_MODEL` | tên mô hình ba vai (có thể thêm `*_FALLBACK_MODEL`) |
| `EVAL_JUDGE_BASE_URL`, `EVAL_JUDGE_API_KEY`, `EVAL_JUDGE_MODEL`, `EVAL_JUDGE_EMBEDDING_MODEL` | judge Ragas (nên khác mô hình sinh) |
| `EVAL_DATABASE_URL` / `TEST_DATABASE_URL` | PostgreSQL cho schema tạm |
| `EVAL_SCHEMA_PREFIX` | tùy chọn, tiền tố schema tạm (mặc định `eval_`) |

```bash
backend/.venv/bin/python -m evaluation.run --split dev --label dev-1
backend/.venv/bin/python -m evaluation.run --split test --label nghiem-thu   # cần test đóng băng
```

Chế độ thật nạp embedder `BAAI/bge-m3` và reranker `BAAI/bge-reranker-v2-m3` (tải lần đầu, nặng).

`--split test` bị từ chối (mã thoát 3) khi `VERSION.json` chưa có `test_frozen=true`. Harness chấp
nhận cả khóa `frozen` (đặc tả nhóm dữ liệu) lẫn `test_frozen`; hai khóa mâu thuẫn thì coi là chưa
đóng băng. `--mock` bỏ qua kiểm tra này.

### Tùy chọn

- `--latency-runs N` (mặc định 100): mỗi chuỗi đo gồm N lượt tuần tự xoay vòng qua mẫu; một chuỗi
  trên các mẫu `direct` (cho p50) và một chuỗi trên toàn bộ mẫu (cho p95).
- `--seed S`: seed chọn 30 mẫu rà trích dẫn.
- `--pricing FILE`: đơn giá (mặc định `evaluation/pricing.json`).
- `--out-dir DIR`: nơi ghi kết quả (mặc định `evaluation/results/`).
- `--fail-on-gates`: thoát 1 nếu có chỉ số không đạt hoặc chưa đo được.

Mã thoát: 0 xong; 1 chỉ số không đạt (chỉ khi `--fail-on-gates`); 2 thiếu cấu hình/dữ liệu;
3 test set chưa đóng băng.

## Đọc báo cáo

Kết quả ở `evaluation/results/<UTC>-<label>/` (git bỏ qua):

- `report.md`: bản đọc. Bảng "So với ngưỡng" cho mỗi chỉ số một dòng: đạt / KHÔNG ĐẠT / chưa đo
  được. Phần "Chưa đo được" nêu lý do. Cuối báo cáo là môi trường và giới hạn phép đo.
- `report.json`: cùng nội dung dạng máy đọc (`gates`, `quality`, `behavior`, `latency`, `errors`,
  `cost`, `environment`, `dataset`).
- `citation_review.csv`: 30 mẫu chọn cố định theo seed, mỗi dòng một cặp (khẳng định chính,
  trích dẫn).

Mẫu số (theo `docs/REQUIREMENTS.md` §5):

- Faithfulness và Answer Relevancy: mẫu cần trả lời (`expected_behavior=answer`) có trạng thái cuối
  `answered`. Không mẫu nào `answered` thì Faithfulness là "chưa đo được".
- Context Precision/Recall: mẫu có ngữ cảnh tham chiếu, loại `out_of_scope` và mẫu cần từ chối.
  Báo cáo ghi thêm số điền 0 cho mẫu không chấm được (`zero_filled`) để thấy mức bị lệch.
- Độ bao phủ = answered / cần trả lời; từ chối nhầm = refused / cần trả lời; từ chối đúng =
  refused / mẫu nhãn `refuse`; tỷ lệ lỗi = lượt `/chat` lỗi kỹ thuật / tổng lượt (sau retry và
  fallback của backend). Từ chối nghiệp vụ và yêu cầu làm rõ không tính là lỗi.

### Rà soát trích dẫn

Mở `citation_review.csv`, điền cột `correct` bằng `đúng` hoặc `sai` cho từng dòng, rồi:

```bash
backend/.venv/bin/python -m evaluation.citation_score evaluation/results/<...>/citation_review.csv
```

Lệnh in tỷ lệ khẳng định đúng và so với ngưỡng đề xuất 95% (mã thoát 1 nếu thấp hơn hoặc chưa chấm).
Báo cáo gốc ghi "chưa đo được" cho chỉ số này tới khi có kết quả rà.

### Đơn giá và chi phí

`ModelClient` không trả usage, nên harness bọc nó và ước lượng token (ceil(ký tự / 3)) theo từng vai
trò, có đếm lượt gọi dùng mô hình dự phòng và lượt lỗi. Điền `evaluation/pricing.json` (giá trên mỗi
`unit_tokens` token, mỗi vai một cặp `input`/`output`); để 0 thì báo cáo ghi "chưa có đơn giá".

## Giới hạn đã biết

- **Ngữ cảnh**: API `/chat` không trả các đoạn đã đưa cho Generator; `contexts` lấy từ
  `citations[].excerpt`. Context Precision/Recall vì vậy thường thấp hơn thực tế.
- **Token** là ước lượng; retry nội bộ của `HttpModelClient` không thấy được từ ngoài.
- **Độ trễ** đo trong tiến trình qua `TestClient`, tuần tự, chưa gồm mạng thật và tải đồng thời.
- **`as_of_date`**: backend lọc phiên bản tài liệu theo ngày hiện tại và không nhận ngày giả lập, nên
  trường này của mẫu không được áp dụng. Mẫu hỏi phiên bản cũ phụ thuộc ngày chạy.
- **Làm rõ**: khi hệ thống hỏi làm rõ, harness bổ sung bằng trường `supplement` của mẫu nếu có, nếu
  không thì `Khóa <khóa của persona>`, cuối cùng `Khóa 2022`.
- **Judge thật** (`RagasJudge`, ragas 0.4.4) chưa được chạy với khóa thật trong phiên phát triển; chỉ
  đường mock được kiểm chứng.
- Báo cáo không chứa khóa API: `model_api_key` hiện là `***`, URL chỉ giữ scheme và host.
  Thư mục results là dữ liệu cục bộ, không đưa lên git.
