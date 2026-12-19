# Hợp đồng dùng chung

Thư mục này chứa ví dụ request, response và lỗi cho các API của [docs/API.md](../docs/API.md), cùng các biên trao đổi dữ liệu giữa module backend. Mọi tệp là JSON hợp lệ, UTF-8, thụt 2 dấu cách, không comment. Dữ liệu trong ví dụ là giả lập, không chứa thông tin cá nhân hay bí mật thật.

Trạng thái `draft` nghĩa là hợp đồng chưa được duyệt. Người dùng duyệt qua PR. Chỉ tệp có trạng thái `approved` mới được dùng làm căn cứ nghiệm thu.

## 1. Mẫu hợp đồng HTTP

Mỗi thao tác HTTP nằm trong một tệp `contracts/<area>/<ten_thao_tac>.json`.

| Khóa | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `contract` | chuỗi | Mã hợp đồng dạng `<area>.<ten_thao_tac>`, ví dụ `auth.login`. |
| `kind` | chuỗi | Cố định là `http`. |
| `version` | chuỗi | Phiên bản theo semver. Bảng danh mục ghi version của từng hợp đồng. |
| `status` | chuỗi | `draft` hoặc `approved`. |
| `source` | mảng | Các mục tài liệu làm căn cứ, dạng `docs/API.md#...`. |
| `request` | đối tượng | `method`, `path`, `headers`, `body`. Với multipart có thêm `content_type` và `parts`. |
| `responses` | mảng | Mỗi phần tử có `name`, `status`, `headers`, `body`. |

Với multipart, `request.content_type` là `multipart/form-data`, `request.parts` liệt kê từng phần. Phần tệp có `type` là `file`, kèm `filename` và `media_type`. Phần văn bản có `type` là `text` và `value`.

Với tham số truy vấn, `request.query` ghi ví dụ các cặp khóa và giá trị. Mẫu phản hồi lỗi HTTP có `body` gồm `code`, `message` và `request_id`. Lỗi `429` luôn có header `Retry-After` tính bằng giây, giá trị trong ví dụ là minh họa.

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
| `auth.login` | `contracts/auth/login.json` | 1.0.0 | approved | P1-B, P1-C |
| `auth.password_change` | `contracts/auth/password_change.json` | 1.0.0 | approved | P1-B, P1-C |
| `auth.logout` | `contracts/auth/logout.json` | 1.0.0 | approved | P1-B, P1-C |
| `auth.users_list` | `contracts/auth/users_list.json` | 1.0.0 | approved | P1-A, P1-C |
| `auth.users_create` | `contracts/auth/users_create.json` | 1.0.0 | approved | P1-A, P1-C |
| `auth.users_import` | `contracts/auth/users_import.json` | 1.0.0 | approved | P1-A, P1-C |
| `auth.users_update` | `contracts/auth/users_update.json` | 1.0.0 | approved | P1-A, P1-C |
| `auth.users_password_reset` | `contracts/auth/users_password_reset.json` | 1.0.0 | approved | P1-A, P1-C |
| `auth.uploads_get` | `contracts/auth/uploads_get.json` | 1.0.0 | approved | P2-F, P3-H |
| `auth.uploads_head` | `contracts/auth/uploads_head.json` | 1.0.0 | approved | P2-F |
| `admin.stats` | `contracts/admin/stats.json` | 1.0.0 | approved | P1-D, P1-C, P2-G |
| `documents.upload` | `contracts/documents/upload.json` | 1.0.0 | approved | P2-E, P2-G |
| `documents.job_status` | `contracts/documents/job_status.json` | 1.0.0 | approved | P2-E, P2-G |
| `documents.list` | `contracts/documents/list.json` | 1.0.0 | approved | P2-D, P2-G |
| `documents.versions_list` | `contracts/documents/versions_list.json` | 1.0.0 | approved | P2-D, P2-G |
| `documents.update` | `contracts/documents/update.json` | 1.0.0 | approved | P2-D, P2-G |
| `documents.version_update` | `contracts/documents/version_update.json` | 1.0.0 | approved | P2-D, P2-G |
| `documents.delete` | `contracts/documents/delete.json` | 1.0.0 | approved | P2-D, P2-G |
| `document_groups.list` | `contracts/document_groups/list.json` | 1.0.0 | approved | P2-D, P2-G |
| `document_groups.create` | `contracts/document_groups/create.json` | 1.0.0 | approved | P2-D, P2-G |
| `document_groups.update` | `contracts/document_groups/update.json` | 1.0.0 | approved | P2-D, P2-G |
| `document_groups.delete` | `contracts/document_groups/delete.json` | 1.0.0 | approved | P2-D, P2-G |
| `chat.post` | `contracts/chat/post.json` | 1.0.0 | approved | P3-G, P3-H |
| `chat.continue` | `contracts/chat/continue.json` | 1.0.0 | approved | P3-F, P3-G, P3-H |
| `chat.sessions_list` | `contracts/chat/sessions_list.json` | 1.0.0 | approved | P3-G, P3-H |
| `chat.sessions_get` | `contracts/chat/sessions_get.json` | 1.0.0 | approved | P3-G, P3-H |
| `chat.feedback` | `contracts/chat/feedback.json` | 1.0.0 | approved | P3-G, P3-H |
| `chat.internal.chunk` | `contracts/chat/internal/chunk.json` | 1.0.0 | approved | P2-B, P2-C, P3-C |
| `chat.internal.retrieval_result` | `contracts/chat/internal/retrieval_result.json` | 1.0.0 | approved | P3-C, P3-G, P3-E |
| `chat.internal.planner_output` | `contracts/chat/internal/planner_output.json` | 1.0.0 | approved | P3-B, P3-C, P3-G |
| `chat.internal.generator_draft` | `contracts/chat/internal/generator_draft.json` | 1.0.0 | approved | P3-D, P3-E |
| `chat.internal.validator_result` | `contracts/chat/internal/validator_result.json` | 1.0.0 | approved | P3-E, P3-G |

`POST /chat` có hai dạng yêu cầu nên được tách thành hai tệp: `chat.post` cho câu mới với `question` và `chat.continue` cho câu đang chờ làm rõ với `clarification_id` và `supplement`. Cả hai dùng chung một đường dẫn, nhận `session_id` tùy chọn và trả `session_id` trong kết quả nghiệp vụ.

## 4. Quy tắc tăng version

- Sửa tương thích ngược, ví dụ thêm trường tùy chọn hoặc thêm một phản hồi lỗi mới, tăng minor. Ví dụ `0.1.0` lên `0.2.0`.
- Sửa phá vỡ, ví dụ đổi tên trường bắt buộc, bỏ trường, đổi mã trạng thái hoặc đổi đường dẫn, tăng major và cần người dùng duyệt. Ví dụ `0.1.0` lên `1.0.0`.
- Sửa lỗi mô tả không đổi cấu trúc tăng patch.
- Mọi tệp vừa sửa đặt lại `status` thành `draft` cho tới khi được duyệt.
- Fixture phát hành cho phase sau ghi kèm mã hợp đồng và version đã duyệt.

## 5. Điểm cần duyệt

Các mục dưới đây là tên trường hoặc hành vi tài liệu chưa quy định rõ. Hợp đồng đang đề xuất giá trị trong ví dụ, chờ người dùng chốt.

### Xác thực và tài khoản

- **Đăng nhập.** Email được chuẩn hóa về chữ thường. Phản hồi thành công gồm JWT, role, `is_change_pass`, `cohort` và hồ sơ. Role nhận `student`, `lecturer`, `admin`. Sai thông tin và tài khoản khóa dùng chung `401 invalid_credentials`. Tên claim JWT và thời hạn cấu hình 8 giờ vẫn là đề xuất.
- **Phiên và mật khẩu.** Cookie `uploads_session` có phạm vi `/uploads/`, `HttpOnly`, `SameSite=Lax`, thêm `Secure` khi dùng HTTPS. Với `is_change_pass=false`, chỉ cho đổi mật khẩu và đăng xuất trong nhóm API bảo vệ. Đổi thành công đặt cờ `true`, thu hồi mọi phiên và yêu cầu đăng nhập lại. Đề xuất mật khẩu tối thiểu 10 ký tự.
- **Cấp và nhập tài khoản.** Cấp lẻ nhận mật khẩu tạm từ admin, trùng email trả `409 email_exists`. Nhập lô đề xuất CSV UTF-8 với `email`, `full_name`, `role`, `cohort`. Máy chủ sinh mật khẩu tạm cho từng dòng tạo thành công và chỉ trả một lần. Giới hạn CSV cần chốt.
- **Quản trị tài khoản.** Admin sửa họ tên, role, khóa tuyển sinh và trạng thái `active` hoặc `locked`. Khi khóa, đổi role hoặc cấp lại mật khẩu tạm, hủy các phiên cũ. Bản nháp trả số phiên đã thu hồi bằng `revoked_sessions`.
- **Thống kê.** Chỉ admin gọi được `GET /admin/stats`. Dữ liệu gồm số hiện tại theo tài khoản và tài liệu, bộ đếm theo ngày Việt Nam và trạng thái thu thập. Bản nháp đề xuất các ngày thiếu dữ liệu có dòng giá trị 0 và có trường `collectors` để phân biệt tính sẵn có của bộ thu thập. Phase 01 trả 7 ngày theo ngày Việt Nam, gồm hôm nay. API nhận yêu cầu không có tham số lọc ngày.
- **Lỗi tệp.** Thiếu phiên trả `401`, không đủ quyền hoặc tệp vắng mặt trả `404`. Phản hồi `HEAD` trên đường truyền chỉ có mã trạng thái và header.

### Tài liệu

- **Nạp tài liệu.** Multipart nhận tệp tối đa 30 MB cùng metadata. Với tài liệu mới, gửi `group_id`, `access_role` và `context_enabled`. Tài liệu đã tồn tại giữ các giá trị hiện hành. Bản nháp dùng chuỗi JSON cho `cohorts` và kiểu văn bản cho các phần metadata.
- **Hàng chờ.** Yêu cầu mới trả `202` cùng `job_id`, trạng thái `queued` và `queue_position`. Tác vụ trùng trả lại tác vụ đang chờ hoặc đang chạy. Khi phiên bản đã sẵn sàng trả `200`. Vị trí bắt đầu từ 1 và tính cả tác vụ đang chạy. `ready` và `failed` có `queue_position=null`.
- **Theo dõi và sửa.** API danh sách phản ánh nhóm, role và cờ context. Theo dõi tác vụ dùng `queued`, `processing`, `ready`, `failed`. Phản hồi lỗi tác vụ gồm mã và thông báo. Khi sửa metadata phiên bản, giữ định danh và tệp. Hạn kết thúc không hợp lệ trả `422`. Trùng ngày công bố trong cùng phạm vi khóa trả `409`.
- **Nhóm và xóa.** Nhóm đặt cờ `context_enabled`, trùng tên trả `409 group_exists`, nhóm còn tài liệu trả `409 group_not_empty`. Xóa vĩnh viễn tài liệu trả `204` khi hoàn tất hoặc `409 document_busy` khi còn tác vụ chờ hoặc đang chạy.
- **Tệp và thời gian.** `file_url` là đường dẫn tương đối dưới `/uploads/`. Ngày hiệu lực dùng `YYYY-MM-DD` theo ngày Việt Nam. Mốc thời gian dùng ISO 8601 UTC. Bản nháp dùng hash dạng `sha256:<hex>`.

### Hỏi đáp và nội bộ

- `GET /chat/sessions` liệt kê phiên của người gọi, có thể tìm theo tên bằng `q`. `GET /chat/sessions/{session_id}` trả chi tiết phiên. Phiên vắng mặt hoặc thuộc tài khoản khác trả `404 session_not_found`. Thời hạn lưu đã chốt 90 ngày kể từ tin nhắn cuối. Khi mở lại phiên, trích dẫn tới nguồn đã đổi quyền hoặc đã xóa chỉ hiển thị khi người gọi còn quyền mở, nếu không `file_url` bị bỏ và mở tệp trả `404`.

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
38. **Phạm vi context.** Áp dụng ngưỡng `access_role`, cờ context của nhóm và tài liệu, hiệu lực và phạm vi khóa trước khi xếp hạng.

## 6. Phần cần người ghép xử lý

- P0-D viết `scripts/verify.sh` đọc đúng cấu trúc trong mục 1 và 2. Script cần kiểm tra mọi tệp `.json` dưới `contracts/` parse được, có đủ khóa bắt buộc, `contract` khớp tên tệp và `kind` khớp thư mục.
- P0-D đăng ký các đích `auth`, `documents`, `chat` trỏ tới nhóm fixture tương ứng.
- Người ghép backend đăng ký router theo đúng đường dẫn trong hợp đồng và chuẩn hóa lỗi về một phong bì `code`, `message`, `request_id`.
- P1-B chốt tên cookie, claim JWT và hạn phiên theo mục 5 rồi cập nhật fixture trước khi P2-F dùng cookie cho `/uploads/`.
- P2-E chốt cách mã hóa mảng trong multipart và danh mục mã lỗi tác vụ trước khi P2-G làm giao diện.
- P3-G chốt cấu trúc `location` của trích dẫn và tập giá trị `rating` trước khi P3-H làm giao diện.
- Danh mục ghi trạng thái từng hợp đồng. Khi người dùng duyệt, đổi `status` thành `approved` và ghi version vào nhật ký kế hoạch.
