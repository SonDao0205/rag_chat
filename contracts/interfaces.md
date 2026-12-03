# Hợp đồng dùng chung

Thư mục này chứa ví dụ request, response và lỗi cho các API của [docs/API.md](../docs/API.md), cùng các biên trao đổi dữ liệu giữa module backend. Mọi tệp là JSON hợp lệ, UTF-8, thụt 2 dấu cách, không comment. Dữ liệu trong ví dụ là giả lập, không chứa thông tin cá nhân hay bí mật thật.

Trạng thái `draft` nghĩa là hợp đồng chưa được duyệt. Người dùng duyệt qua PR. Chỉ tệp có trạng thái `approved` mới được dùng làm căn cứ nghiệm thu.

## 1. Mẫu hợp đồng HTTP

Mỗi thao tác HTTP nằm trong một tệp `contracts/<area>/<ten_thao_tac>.json`.

| Khóa | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `contract` | chuỗi | Mã hợp đồng dạng `<area>.<ten_thao_tac>`, ví dụ `auth.login`. |
| `kind` | chuỗi | Cố định là `http`. |
| `version` | chuỗi | Phiên bản hợp đồng theo semver, hiện là `0.1.0`. |
| `status` | chuỗi | `draft` hoặc `approved`. |
| `source` | mảng | Các mục tài liệu làm căn cứ, dạng `docs/API.md#...`. |
| `request` | đối tượng | `method`, `path`, `headers`, `body`. Với multipart có thêm `content_type` và `parts`. |
| `responses` | mảng | Mỗi phần tử có `name`, `status`, `headers`, `body`. |

Với multipart, `request.content_type` là `multipart/form-data`, `request.parts` liệt kê từng phần. Phần tệp có `type` là `file`, kèm `filename` và `media_type`. Phần văn bản có `type` là `text` và `value`.

Mọi phản hồi lỗi HTTP có `body` gồm `code`, `message` và `request_id`. Lỗi `429` luôn có header `Retry-After` tính bằng giây, giá trị trong ví dụ là minh họa.

Đường dẫn trong `request.path` giữ đúng như [docs/API.md](../docs/API.md), không thêm tiền tố `/api`. Tham số đường dẫn đặt trong ngoặc nhọn, ví dụ `/documents/{doc_id}`.

## 2. Mẫu hợp đồng nội bộ

Mỗi biên trao đổi giữa module nằm trong `contracts/<area>/internal/<ten>.json` và không phải HTTP.

| Khóa | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `contract` | chuỗi | Mã hợp đồng dạng `chat.internal.<ten>`. |
| `kind` | chuỗi | Cố định là `internal`. |
| `version` | chuỗi | Phiên bản theo semver. |
| `status` | chuỗi | `draft` hoặc `approved`. |
| `source` | mảng | Mục tài liệu làm căn cứ. |
| `producer` | chuỗi | Module tạo dữ liệu. |
| `consumers` | mảng | Các module đọc dữ liệu. |
| `examples` | mảng | Các ví dụ dạng `{"name": "...", "value": {...}}`. Dùng ít nhất một ví dụ đường thành công và một ví dụ lỗi hoặc biên khi có. |

## 3. Danh sách hợp đồng

| Hợp đồng | Tệp | Version | Status | Nhóm dùng ở phase |
| --- | --- | --- | --- | --- |
| `auth.login` | `contracts/auth/login.json` | 0.1.0 | draft | P1-B, P1-C |
| `auth.password_change` | `contracts/auth/password_change.json` | 0.1.0 | draft | P1-B, P1-C |
| `auth.logout` | `contracts/auth/logout.json` | 0.1.0 | draft | P1-B, P1-C |
| `auth.password_reset` | `contracts/auth/password_reset.json` | 0.1.0 | draft | P1-B, P1-C |
| `auth.users_list` | `contracts/auth/users_list.json` | 0.1.0 | draft | P1-A, P1-C |
| `auth.users_create` | `contracts/auth/users_create.json` | 0.1.0 | draft | P1-A, P1-C |
| `auth.users_import` | `contracts/auth/users_import.json` | 0.1.0 | draft | P1-A, P1-C |
| `auth.users_update` | `contracts/auth/users_update.json` | 0.1.0 | draft | P1-A, P1-C |
| `auth.users_password_reset` | `contracts/auth/users_password_reset.json` | 0.1.0 | draft | P1-A, P1-C |
| `auth.uploads_get` | `contracts/auth/uploads_get.json` | 0.1.0 | draft | P2-F, P3-H |
| `auth.uploads_head` | `contracts/auth/uploads_head.json` | 0.1.0 | draft | P2-F |
| `documents.upload` | `contracts/documents/upload.json` | 0.1.0 | draft | P2-E, P2-G |
| `documents.job_status` | `contracts/documents/job_status.json` | 0.1.0 | draft | P2-E, P2-G |
| `documents.list` | `contracts/documents/list.json` | 0.1.0 | draft | P2-D, P2-G |
| `documents.versions_list` | `contracts/documents/versions_list.json` | 0.1.0 | draft | P2-D, P2-G |
| `documents.update` | `contracts/documents/update.json` | 0.1.0 | draft | P2-D, P2-G |
| `documents.version_update` | `contracts/documents/version_update.json` | 0.1.0 | draft | P2-D, P2-G |
| `documents.delete` | `contracts/documents/delete.json` | 0.1.0 | draft | P2-D, P2-G |
| `documents.restore` | `contracts/documents/restore.json` | 0.1.0 | draft | P2-D, P2-G |
| `chat.post` | `contracts/chat/post.json` | 0.1.0 | draft | P3-G, P3-H |
| `chat.continue` | `contracts/chat/continue.json` | 0.1.0 | draft | P3-F, P3-G, P3-H |
| `chat.feedback` | `contracts/chat/feedback.json` | 0.1.0 | draft | P3-G, P3-H |
| `chat.internal.chunk` | `contracts/chat/internal/chunk.json` | 0.1.0 | draft | P2-B, P2-C, P3-C |
| `chat.internal.retrieval_result` | `contracts/chat/internal/retrieval_result.json` | 0.1.0 | draft | P3-C, P3-G, P3-E |
| `chat.internal.planner_output` | `contracts/chat/internal/planner_output.json` | 0.1.0 | draft | P3-B, P3-C, P3-G |
| `chat.internal.generator_draft` | `contracts/chat/internal/generator_draft.json` | 0.1.0 | draft | P3-D, P3-E |
| `chat.internal.validator_result` | `contracts/chat/internal/validator_result.json` | 0.1.0 | draft | P3-E, P3-G |

`POST /chat` có hai dạng yêu cầu nên được tách thành hai tệp: `chat.post` cho câu mới với `question` và `chat.continue` cho câu đang chờ làm rõ với `clarification_id` và `supplement`. Cả hai dùng chung một đường dẫn và cùng tập phản hồi nghiệp vụ.

## 4. Quy tắc tăng version

- Sửa tương thích ngược, ví dụ thêm trường tùy chọn hoặc thêm một phản hồi lỗi mới, tăng minor. Ví dụ `0.1.0` lên `0.2.0`.
- Sửa phá vỡ, ví dụ đổi tên trường bắt buộc, bỏ trường, đổi mã trạng thái hoặc đổi đường dẫn, tăng major và cần người dùng duyệt. Ví dụ `0.1.0` lên `1.0.0`.
- Sửa lỗi mô tả không đổi cấu trúc tăng patch.
- Mọi tệp vừa sửa đặt lại `status` thành `draft` cho tới khi được duyệt.
- Fixture phát hành cho phase sau ghi kèm mã hợp đồng và version đã duyệt.

## 5. Điểm cần duyệt

Các mục dưới đây là tên trường hoặc hành vi tài liệu chưa quy định rõ. Hợp đồng đang đề xuất giá trị trong ví dụ, chờ người dùng chốt.

### Xác thực và tài khoản

1. **Phản hồi đăng nhập.** Tài liệu chỉ nói trả JWT, vai trò và nhóm đọc. Đề xuất `access_token`, `token_type`, `expires_at`, `role`, `read_groups`, `cohort` và đối tượng `user`. Tên claim JWT và thời hạn token chưa quy định, đề xuất claim `sub`, `role`, `sid`, `iat`, `exp`, thời hạn cấu hình 8 giờ.
2. **Cookie phiên tệp.** Tài liệu quy định thuộc tính `HttpOnly`, `Secure`, `SameSite=Lax`, đường dẫn `/uploads/`. Tên cookie chưa quy định, đề xuất `uploads_session`. Thời hạn cookie bám theo phiên, đề xuất trùng hạn JWT.
3. **Cấm đăng nhập.** Sai thông tin và tài khoản khóa dùng cùng thông báo. Đề xuất cùng mã `invalid_credentials` và cùng nội dung để không lộ trạng thái tài khoản.
4. **Đổi mật khẩu.** Tài liệu chưa nêu tên trường. Đề xuất `current_password` và `new_password`. Chưa quy định chính sách độ mạnh, đề xuất tối thiểu 10 ký tự. Đề xuất thu hồi mọi phiên sau khi đổi, người dùng đăng nhập lại.
5. **Đặt lại mật khẩu bằng mã.** Tài liệu chưa nêu tên trường. Đề xuất `reset_code` và `new_password`. Chưa quy định hạn mã, đề xuất 7 ngày và cấu hình được. Mã sai, hết hạn hoặc đã dùng trả cùng mã lỗi `invalid_reset_code`.
6. **Tạo tài khoản.** Tài liệu chưa nêu mã trạng thái. Đề xuất `201` kèm đối tượng `user`. Trùng định danh đề xuất `409` với mã `username_exists`. Chưa quy định có trả mật khẩu tạm hay chỉ mã đặt lại, đề xuất Admin cấp tài khoản rồi gọi thao tác cấp mã đặt lại.
7. **Nhập tài khoản theo lô.** Tài liệu chỉ nêu kết quả theo dòng gồm lỗi và trùng. Đề xuất đầu vào CSV có cột `username`, `full_name`, `role`, `read_groups`, `cohort`. Đề xuất phản hồi `results` với `row`, `status` là `created`, `duplicate` hoặc `error`, và `summary` với `total`, `created`, `duplicate`, `errors`. Tài liệu chưa quy định định dạng, mã hóa và giới hạn kích thước tệp nhập, cũng chưa nói áp dụng `413` và `415` cho thao tác này hay không. Hợp đồng đang đề xuất CSV UTF-8 và dùng chung `413`/`415`, cần chốt.
8. **Cấp mã đặt lại.** Tài liệu nói lưu bản băm, vì vậy mã gốc chỉ trả một lần lúc tạo. Đề xuất phản hồi `201` gồm `reset_code` và `expires_at`. Tài liệu chưa quy định mã trạng thái này.
9. **Sửa tài khoản.** Tài liệu nêu sửa nhóm, khóa tuyển sinh, khóa tài khoản. Đề xuất trường `read_groups`, `cohort`, `status` với giá trị `active` và `locked`. Chưa quy định có được đổi định danh hay họ tên, đề xuất không cho đổi.
10. **Liệt kê tài khoản.** Tài liệu chưa quy định phân trang. Đề xuất phản hồi `items` và `total`, chưa có phân trang.
11. **Tệp ngoài quyền.** Tài liệu nói phiên vắng mặt trả `404`, yêu cầu thiếu phiên trả `401`. Với `HEAD`, phần thân không có nội dung, đề xuất chỉ trả mã trạng thái và header.
12. **Mã lỗi chung.** Tài liệu chỉ yêu cầu `code`, `message`, `request_id`. Bộ mã trong ví dụ là đề xuất, gồm `unauthenticated`, `forbidden`, `not_found`, `invalid_input`, `invalid_credentials`, `invalid_reset_code`, `username_exists`, `rate_limited`, `file_too_large`, `unsupported_media_type`. Cần chốt danh mục chính thức, kể cả mã cho lỗi kiểm tra dữ liệu của FastAPI vốn mặc định trả cấu trúc `detail`.

### Tài liệu

13. **Trường multipart khi nạp.** Tài liệu nêu tệp, `doc_id`, `version`, `cohorts`, `effective_date`, `expires_on`, nhóm được đọc và nguồn. Đề xuất tên `file`, `doc_id`, `version`, `title`, `issuer`, `cohorts`, `read_groups`, `effective_date`, `expires_on`, `source_note`. Mảng `cohorts` và `read_groups` đề xuất gửi dạng chuỗi JSON trong phần văn bản. Cần chốt cách mã hóa mảng trong multipart.
14. **Quyền đọc khi nạp thêm phiên bản.** Tài liệu nói lấy từ tài liệu hiện có. Đề xuất `read_groups` chỉ bắt buộc khi tạo tài liệu mới, tùy chọn và bị bỏ qua khi `doc_id` đã tồn tại.
15. **Phản hồi `202`.** Tài liệu chỉ nêu `job_id` và `status`. Đề xuất trả thêm `doc_id` và `version` để client đối chiếu. Phản hồi `200` khi phiên bản đã sẵn sàng đề xuất thêm `version_id`, `effective_date`, `expires_on`, `cohorts`, `read_groups`, `file_url`.
16. **Xung đột khi nạp.** Đề xuất mã `version_conflict` cho cùng `doc_id` và `version` nhưng hash khác. Tài liệu chưa đặt tên mã lỗi cho các ca xung đột khác.
17. **Theo dõi tác vụ.** Tài liệu nêu ba trạng thái và `error.code` khi lỗi. Đề xuất thêm `doc_id`, `version`, `version_id`, `chunk_count`, `requested_at`, `finished_at` và các mã lỗi `no_extractable_text`, `parser_failed`, `indexing_failed`, `source_rejected`. Cần chốt danh mục mã lỗi tác vụ.
18. **Danh sách tài liệu.** Tài liệu nêu hiệu lực, tình trạng nạp, tình trạng truy xuất. Đề xuất `items`, `total`, `current_version`, `latest_job`, `removed`, `retrievable`, `publish_status`. Đề xuất danh sách gồm cả tài liệu đã gỡ với `removed` là `true`.
19. **Lịch sử phiên bản.** Đề xuất `version`, `version_id`, `effective_date`, `expires_on`, `cohorts`, `read_groups`, `publish_status`, `retrievable`, `file_hash`, `file_url`, `job_id`, `created_at`. Định dạng hash đề xuất `sha256:<hex>`. Cần chốt có trả `file_hash` cho Admin hay không.
20. **Sửa metadata phiên bản.** Đề xuất cho sửa `title`, `cohorts`, `effective_date`, `expires_on`. Định danh, `version` và tệp giữ nguyên. `expires_on` không sau `effective_date` trả `422` với mã `invalid_input`. Trùng ngày bắt đầu trong cùng phạm vi khóa trả `409` với mã `effective_date_conflict`.
21. **Gỡ và khôi phục.** Đề xuất `204` cho thành công. Gỡ lại tài liệu đã gỡ và khôi phục tài liệu chưa gỡ đề xuất xử lý idempotent, trả `204`. Thiếu dữ liệu khôi phục trả `409` với mã `restore_conflict`. Tài liệu chưa quy định các ca này.
22. **Đường dẫn tệp.** `file_url` là đường dẫn tương đối bắt đầu bằng `/uploads/` như tài liệu yêu cầu. Tên tệp lưu do backend tạo. Cần chốt quy tắc đặt tên tệp và cách xử lý trùng tên.
23. **Định dạng ngày giờ.** Đề xuất ngày hiệu lực dạng `YYYY-MM-DD` theo múi giờ Việt Nam, mốc thời gian dạng ISO 8601 UTC với hậu tố `Z`.
24. **Giới hạn tệp.** Tài liệu nêu đề xuất 20 MB. Đề xuất giữ 20 MB nhưng cần duyệt trước khi áp dụng. Chưa quy định giới hạn riêng cho TXT, DOCX hay số trang.

### Hỏi đáp và nội bộ

25. **Trạng thái hỏi đáp.** Đề xuất dùng đúng `answered`, `clarification_required`, `refused` trong `status`. Lỗi nghiệp vụ mã làm rõ đề xuất `404` với `clarification_not_found` và `409` với `clarification_conflict`.
26. **Trường trích dẫn.** Tài liệu nêu các thông tin cần hiển thị nhưng chưa chốt tên trường. Đề xuất `citation_id`, `doc_id`, `version`, `chunk_id`, `title`, `effective_date`, `expires_on`, `excerpt`, `location` với `page`, `section`, `paragraph`, và `file_url`. Cần chốt cấu trúc `location` và có bắt buộc `file_url` hay không.
27. **Định danh ví dụ.** Tài liệu đã dùng `cl_example`, `ans_example_01`, `req_example`. Đề xuất thêm `usr_example_01`, `doc_example_01`, `ver_example_01`, `job_example_01`, `chk_example_01`, `cit_example_01`, `draft_example_01`, `claim_example_01`. Cần chốt tiền tố cho trích dẫn và phiên bản.
28. **Hạn mã làm rõ.** Tài liệu chỉ nói có hạn. Đề xuất 15 phút và cấu hình được. Cần chốt giá trị.
29. **Tiếp tục làm rõ.** Đề xuất cùng `POST /chat` với `clarification_id` và `supplement`. Cần chốt `supplement` là chuỗi tự do hay đối tượng theo trường cần bổ sung.
30. **Đánh giá câu trả lời.** Đề xuất `rating` nhận `helpful` và `not_helpful`, `reason` tùy chọn. Tài liệu chưa quy định tập giá trị. Chỉ người nhận được gửi, người khác trả `403`. Đề xuất `PUT` idempotent và trả `204`.
31. **Tên module nội bộ.** Đề xuất `documents.parsing`, `indexing.dense`, `indexing.bm25`, `retrieval`, `chat.routing`, `chat.generation`, `chat.verification`, `chat.service`. Cần đối chiếu với tên module thực tế của P2 và P3.
32. **Chunk.** Đề xuất `chunk_id`, `version_id`, `doc_id`, `version`, `chunk_index`, `text`, `location`, `token_count`, `table`, `cohorts`, `effective_date`, `expires_on`. Kích thước chunk và chồng lắp nằm trong tài liệu dữ liệu, hợp đồng chỉ giữ biên.
33. **Kết quả truy xuất.** Đề xuất `query`, `version_ids`, `candidates`, `top_score`, `supplemental_round_used`, `insufficient_evidence`. Điểm trong `candidates` đề xuất `dense`, `bm25`, `rrf`, `rerank`. Ngưỡng τ1 và τ2 chưa chốt.
34. **Đầu ra Planner.** Đề xuất `classification` nhận `direct`, `multi_intent`, `ambiguous`, `out_of_scope`, `scope.cohort_source` nhận `question`, `profile`, `none`, cùng `queries`, `clarification`, `plan_valid`, `repair_attempted`, `fallback_to_original`.
35. **Bản nháp Generator.** Đề xuất `draft_id`, `answer_markdown`, `claims`, `context_chunk_ids`, `model`, `generated_at`. Mỗi claim có `claim_id`, `text`, `citation_ids`.
36. **Kết quả Validator.** Đề xuất `verdict` nhận `accepted`, `rejected`, `error`, `reason` nhận `missing_evidence`, `wrong_version`, `conflicting_sources`, `unsupported_claim`, `validator_unavailable`, cùng `score` và `threshold`.
37. **Ngân sách hỏi đáp.** Tài liệu chốt 20 giây. Đề xuất `429` và `504` giữ mã `rate_limited` và `deadline_exceeded`, kèm `Retry-After` chỉ cho `429`.
38. **Chính sách nguồn hạn chế nhóm.** Ví dụ dùng `read_groups` là `student` hoặc `staff`. Cần chốt danh mục nhóm chính thức và quy tắc tài khoản thuộc nhiều nhóm.

## 6. Phần cần người ghép xử lý

- P0-D viết `scripts/verify.sh` đọc đúng cấu trúc trong mục 1 và 2. Script cần kiểm tra mọi tệp `.json` dưới `contracts/` parse được, có đủ khóa bắt buộc, `contract` khớp tên tệp và `kind` khớp thư mục.
- P0-D đăng ký các đích `auth`, `documents`, `chat` trỏ tới nhóm fixture tương ứng.
- Người ghép backend đăng ký router theo đúng đường dẫn trong hợp đồng và chuẩn hóa lỗi về một phong bì `code`, `message`, `request_id`.
- P1-B chốt tên cookie, claim JWT và hạn phiên theo mục 5 rồi cập nhật fixture trước khi P2-F dùng cookie cho `/uploads/`.
- P2-E chốt cách mã hóa mảng trong multipart và danh mục mã lỗi tác vụ trước khi P2-G làm giao diện.
- P3-G chốt cấu trúc `location` của trích dẫn và tập giá trị `rating` trước khi P3-H làm giao diện.
- Các hợp đồng đang `draft`. Sau khi người dùng duyệt qua PR, đổi `status` thành `approved` và ghi version vào nhật ký kế hoạch.

