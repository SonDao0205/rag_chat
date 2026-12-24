# Kế hoạch triển khai trợ lý hỏi đáp PTIT

> Tạo ngày 2026-12-03 16:00:27 +07

## Mục đích

Admin cấp tài khoản theo email và quản lý tài liệu PTIT theo nhóm và role. Người dùng tra cứu thông báo chung và quy chế áp dụng, nhận câu trả lời đã kiểm chứng, mở nguồn theo quyền, xem lại lịch sử phiên hỏi đáp và đánh giá kết quả.

## Mục tiêu

Chia công việc thành các nhóm có phạm vi tệp, đầu ra và điều kiện tích hợp rõ ràng. Mỗi nhóm có các đầu việc nhỏ để giao worker và theo dõi độc lập.

## Bối cảnh

- Phase 00 đã dựng nền backend trong `backend/app/core/` và frontend trong `frontend/src/app/`. Các đường dẫn mã khác trong kế hoạch là đích triển khai. [Điểm đọc tài liệu](../../SUMMARY.md), [quy tắc dự án](../../../AGENTS.md), [kế hoạch cấp dự án](../../PLAN.md)
- Dùng Modular Monolith, một worker Uvicorn, luồng nạp nền, BM25 trong bộ nhớ, PostgreSQL và ChromaDB. Worker triển khai trong kế hoạch là người hoặc agent phụ trách một nhóm mã. [Kiến trúc](../../ARCHITECTURE.md), [quy ước](../../CONVENTIONS.md)
- API mô hình riêng có Base URL `http://monback-server:13765/v1`, dùng `/chat/completions` và `/models`. Kiểm tra khả năng kết nối, xác thực, định dạng payload và định danh mô hình trước khi nghiệm thu thực tế. [Hợp đồng API](../../API.md)
- Thư mục `design/` ở gốc repo chứa bảy màn hình HTML tĩnh làm mẫu giao diện cho P1-C, P2-G và P3-H. Ngày 2026-12-04 người dùng chốt mười một điểm G1–G11 về giao diện, tài khoản, tài liệu và hỏi đáp. Mục [Thiết kế giao diện](#thiết-kế-giao-diện) ghi màn hình của từng nhóm, quy ước áp dụng và cách triển khai từng quyết định.
- Nhiều quyết định trong G1–G11 đổi hợp đồng `0.1.0` và tài liệu thiết kế trong `docs/`. Nhóm P0-E cập nhật các tệp này và trình người dùng duyệt trước khi P1–P3 làm phần phụ thuộc.

## Phạm vi

### Trong phạm vi

- Nền mã, tài khoản và quyền, nạp và quản trị tài liệu, truy xuất và hỏi đáp, đánh giá và bàn giao.
- Đăng nhập bằng email, mật khẩu tạm bắt buộc đổi, role `student`, `lecturer` và `admin`, khóa và mở khóa tài khoản.
- Nhóm tài liệu bật hoặc tắt làm context, quyền theo role trên từng tài liệu, hàng chờ nạp xử lý tuần tự và xóa vĩnh viễn tài liệu.
- API chat một phản hồi, làm rõ qua mã, phạm vi chung hoặc theo khóa, lịch sử phiên hỏi đáp, mở tệp đã duyệt qua `/uploads/`, xác thực và kiểm tra quyền mỗi lần truy cập.
- Thống kê quản trị lưu trong PostgreSQL.
- Chạy local, sao lưu và phục hồi. Kiểm tra Docker nếu chọn bàn giao bằng container.

### Ngoài phạm vi

- Tự đăng ký, xóa tài khoản, khôi phục tài liệu đã xóa, câu hỏi gợi ý, tích hợp hệ thống quản lý sinh viên, lịch cá nhân, chat streaming, PDF scan và mở rộng backend đa worker.

## Kiến trúc và cách triển khai

Phát hành từng hợp đồng đủ dùng cho nhóm liên quan ngay khi đã duyệt, kèm fixture và tên tệp sở hữu. Giao worker dùng dữ liệu giả lập để viết và kiểm thử những phần có giao diện ổn định. Cột **Được bắt đầu khi** trong mỗi phase áp dụng cho code độc lập. Cột **Được ghép khi** yêu cầu đầu ra thật hoặc điều kiện kiểm tra đã ghi.

- Mỗi worker sửa phạm vi được giao trên một nhánh hoặc worktree riêng. Một người ghép chịu trách nhiệm cho điểm khởi động, đăng ký route, điều hướng frontend, tệp phụ thuộc, lệnh kiểm tra chung và thứ tự migration. Worker bàn giao đề xuất cho các tệp này.
- Nền tảng ghép trước, sau đó chuỗi tích hợp chính đi từ phiên và quyền → công bố tài liệu → truy xuất và kiểm chứng → API chat → nghiệm thu. Giao diện, fixture kiểm thử và bộ chấm đi song song theo hợp đồng.
- Duyệt qua checkpoint của `execute-plan` trước khi ghép thay đổi liên quan đến xác thực, quyền mở tệp, dữ liệu và migration. Các yêu cầu sửa API hoặc schema tuân theo quy tắc dự án.

## Thiết kế giao diện

Màn hình trong `design/` quyết định bố cục, thành phần, màu, kiểu chữ, biểu tượng và cách trình bày trạng thái. Dữ liệu, trường nhập và hành vi theo hợp đồng trong `contracts/` sau khi P0-E cập nhật theo bảng [quyết định thiết kế đã chốt](#quyết-định-thiết-kế-đã-chốt).

| Màn hình | Nhóm | Thành phần dùng |
| --- | --- | --- |
| `design/login.html` | P1-C.1, P1-C.2, P1-C.4 | Màn đăng nhập hai cột, cột giới thiệu và form đăng nhập. |
| `design/admin_management_user_set_role.html` | P1-C.3, P1-C.4 | Khung quản trị gồm thanh bên, thẻ người dùng và nút mở cổng hỏi đáp. Thẻ thống kê tài khoản, bảng tài khoản, modal sửa và modal xác nhận khóa. |
| `design/admin_management_modal_add_user.html` | P1-C.3 | Modal cấp tài khoản. |
| `design/admin_management_modal_set_role.html` | Không dùng | Modal phân quyền nhóm tài liệu theo vai trò. G6 chuyển quyền sang từng tài liệu nên bỏ màn này. |
| `design/admin_management_rag.html` | P2-G.1, P2-G.2, P2-G.3, P2-G.4 | Thẻ thống kê, bảng kho tài liệu, modal thêm, sửa, xóa và modal phạm vi AI Context. |
| `design/admin_management_modal_rag.html` | P2-G.2, P2-G.3 | Bản riêng của các modal thêm, sửa và xác nhận xóa tài liệu. |
| `design/client.html` | P3-H.1, P3-H.2, P3-H.3, P3-H.4, P1-C.4 | Thanh bên có danh sách phiên và ô tìm phiên, đầu trang hội thoại, bong bóng câu hỏi và câu trả lời, khối nguồn trích dẫn, ô nhập câu hỏi. |

### Quy ước áp dụng

- P1-C.4 cài Tailwind CSS theo G1 và chuyển cấu hình trong thẻ `tailwind-config` của tệp thiết kế thành khối `@theme` trong `frontend/src/app/app.css`. Cấu hình gồm nhóm màu `light-*`, `accent`, `success`, `warning`, bo góc và font. Các nhóm sau dùng lớp tiện ích Tailwind như trong thiết kế và bỏ thẻ `<script>` CDN.
- Tiêu đề dùng Gelasio, nội dung dùng Plus Jakarta Sans, mã và số liệu dùng Spline Sans Mono. Biểu tượng dùng Material Symbols Outlined với tên biểu tượng như trong thiết kế.
- Tên người, tên tệp, số liệu và câu hỏi trong thiết kế là dữ liệu minh họa. Giao diện hiển thị dữ liệu từ API hoặc fixture P0-C và P0-E.
- Role tài khoản hiển thị là Sinh viên (`student`), Giảng viên (`lecturer`) và Quản trị viên (`admin`). Ba lựa chọn quyền tài liệu trên thiết kế ánh xạ vào `access_role`. "Học sinh & Giáo viên" là `student` với nhãn "Sinh viên, Giảng viên và Quản trị viên". "Chỉ Giáo viên & Admin" là `lecturer` với nhãn "Giảng viên và Quản trị viên". "Chỉ Quản trị viên" là `admin`.
- Trạng thái, trường và thông báo mà tài liệu yêu cầu vẫn phải có khi thiết kế chưa vẽ. Dựng chúng bằng modal, thẻ, bảng và huy hiệu trạng thái của thiết kế. Phase 01–03 liệt kê phần chưa vẽ trong từng đầu việc.
- Khi bàn giao, worker mở tệp thiết kế và trang tương ứng trên `npm run dev` ở cùng độ rộng cửa sổ, rồi ghi ảnh chụp hoặc các sai khác còn lại.

### Quyết định thiết kế đã chốt

| Mã | Quyết định của người dùng | Cách triển khai | Nhóm |
| --- | --- | --- | --- |
| G1 | Cài dependency và dùng Tailwind. | Cài `tailwindcss@4.3.5` và `@tailwindcss/vite@4.3.5` vào devDependencies của `frontend/`. Thêm plugin `tailwindcss()` vào `frontend/vite.config.ts`, khai báo `@import "tailwindcss";` và `@theme` trong `app.css`. Nạp font và Material Symbols bằng thẻ `<link>` trong `frontend/index.html`. Kiểm tra bằng `npm ls tailwindcss` và `npm run build`. | P1-C.4 |
| G2 | Tên thương hiệu là "RAG". | Logo, tiêu đề trang và chân trang hiển thị "RAG". Bỏ tên trường, năm học và tên miền email của thiết kế. Placeholder email dùng `name@example.com`. | P1-C.4, P1-C, P2-G, P3-H |
| G3 | Đăng nhập bằng email vì Admin cấp tài khoản theo email. | Email thay `username` làm định danh duy nhất, lưu dạng chữ thường. `auth.login` nhận `email` và `password`. Bỏ ô "Duy trì đăng nhập trên thiết bị này", hạn phiên do backend đặt. | P0-E.1, P1-A, P1-B, P1-C.1 |
| G4 | Admin đặt mật khẩu tạm. Trường `is_change_pass` bằng `false` thì mọi lần đăng nhập đều bắt đổi mật khẩu cho đến khi đổi xong. | Tài khoản mới có `is_change_pass=false`. Đăng nhập trả `is_change_pass`. Khi giá trị là `false`, frontend chuyển thẳng sang màn đổi mật khẩu và backend chỉ nhận đổi mật khẩu và đăng xuất, các API khác trả `403` mã `password_change_required`. Đổi thành công đặt `true`. Admin đặt lại mật khẩu bằng một mật khẩu tạm mới, đặt lại `false` và thu hồi phiên. Nhập theo lô sinh mật khẩu tạm cho từng dòng và chỉ trả một lần. Bỏ luồng mã đặt lại. | P0-E.1, P1-A, P1-B, P1-C.2 |
| G5 | Khóa và mở khóa tài khoản. | Nút xóa trên thiết kế đổi thành khóa hoặc mở khóa qua `status` nhận `active` hoặc `locked`. Khóa thu hồi mọi phiên. Modal sửa gồm họ tên, role, khóa tuyển sinh và trạng thái. | P0-E.1, P1-A, P1-C.3 |
| G6 | Tài khoản là student, lecture hoặc admin. Mỗi tài liệu chỉ định role được dùng làm context. Lecture dùng context của student và lecture, student chỉ dùng context của student. | Giá trị role là `student`, `lecturer` và `admin`. Mỗi tài liệu có `access_role` là role thấp nhất được dùng tài liệu làm context và mở tệp, theo thứ bậc `student` < `lecturer` < `admin`. Admin dùng được mọi tài liệu. Bỏ `read_groups` khỏi tài khoản và tài liệu. Cột "Quyền tài liệu AI" trên bảng tài khoản hiển thị phạm vi suy ra từ role. | P0-E, P1-A, P2-D, P3-C |
| G7 | Thêm API và bảng DB lưu thống kê. | Bảng `admin_stats_daily` lưu bộ đếm theo ngày, gồm lượt hỏi, lượt nạp và lượt nạp lỗi. `GET /admin/stats` chỉ Admin gọi được, trả bộ đếm theo ngày cùng số tính trực tiếp từ bảng nguồn. Số trực tiếp gồm tài khoản theo trạng thái và role, tài liệu theo định dạng, số chunk, tỷ lệ tài liệu đã lập chỉ mục, số tài liệu và nhóm đang làm context. Hiển thị đủ thẻ thống kê của thiết kế. | P0-E.1, P1-D, P2-E.4, P3-G.5 |
| G8 | Chọn nhóm tài liệu được dùng làm context. Mỗi tài liệu chọn role. | Bảng `document_groups` có `context_enabled`, API `GET`, `POST`, `PATCH` và `DELETE /document-groups`. Nhóm còn tài liệu trả `409` khi xóa. Mỗi tài liệu thuộc một nhóm, có `access_role` và `context_enabled` theo ô "Cho phép AI sử dụng làm Context". Tài liệu làm context khi nhóm bật, tài liệu bật, role đủ và phiên bản còn hiệu lực. Modal "Phạm vi AI Context" bật hoặc tắt theo nhóm và có ô thêm nhóm. Bỏ phần chọn theo định dạng. | P0-E.2, P2-D, P2-G, P3-C |
| G9 | Giới hạn tải lên 30 MB. Tải lên không phải chờ. Worker xử lý tuần tự theo queue. | Frontend và backend chặn tệp trên 30 MB, backend trả `413`. Upload lưu tệp tạm, ghi tác vụ `queued` vào bảng tác vụ PostgreSQL và trả `202` ngay. Luồng nạp nền lấy tác vụ cũ nhất và xử lý từng tác vụ một qua `queued`, `processing`, `ready`, `failed`. Modal đóng sau khi gửi, bảng hiển thị trạng thái và vị trí trong hàng chờ qua `job_status`. | P0-E.2, P2-E, P2-G.2 |
| G10 | Xóa vĩnh viễn. | `DELETE /documents/{doc_id}` xóa tệp trong `uploads/`, mọi phiên bản, chunk và vector rồi dựng lại BM25. Tài liệu có tác vụ `queued` hoặc `processing` trả `409`. Ghi nhật ký quản trị. Bỏ API khôi phục. Trích dẫn cũ trong lịch sử phiên trỏ tới tài liệu đã xóa trả `404` khi mở. | P0-E.2, P2-D, P2-E, P2-F, P2-G.3 |
| G11 | Thêm API xem lịch sử phiên. Bỏ câu hỏi gợi ý. | Bảng `chat_sessions` và `chat_messages` lưu câu hỏi đã lọc PII, phản hồi cuối và trích dẫn theo tài khoản. `GET /chat/sessions?q=` liệt kê và tìm theo tên phiên, `GET /chat/sessions/{session_id}` trả tin nhắn. `POST /chat` nhận `session_id` tùy chọn và trả `session_id`. Tên phiên lấy từ câu hỏi đầu. Người dùng chỉ xem phiên của mình. Bỏ câu hỏi gợi ý và dòng "Nguồn AI" ở đầu hội thoại. | P0-E.3, P3-G.4, P3-H.4 |

## Tiến độ

- [ ] Kế hoạch được duyệt để triển khai.
- [ ] Các nhóm bàn giao và tích hợp theo điều kiện từng phase.
- [ ] Chạy kiểm tra cuối và ghi kết quả.

### Nhật ký Phase 00

- Nhánh `phase/00-foundation` lấy từ `origin/main` `1f5324b`. Bàn giao P0-A của worker-1 `23ca4e7`, P0-B của worker-2 `b36a396` và P0-C của worker-3 `93c04e9`. Điều phối viên review rồi cherry-pick lên nhánh phase, các sửa khi ghép nằm trong commit riêng.
- Môi trường thử ngày 2026-12-03 gồm macOS, Python 3.13.5, Node.js 26.5.0 và PostgreSQL 17.10 local với hai cơ sở dữ liệu `rag_chat_dev`, `rag_chat_test`.
- Lệnh khởi động backend chạy trong `backend/` gồm `python3.13 -m venv .venv`, `.venv/bin/pip install -r requirements-dev.txt`, `cp .env.example .env`, `.venv/bin/python -m app.core.migrate` và `.venv/bin/uvicorn app.main:app --workers 1`. Frontend chạy trong `frontend/` bằng `npm ci` và `npm run dev`. Chi tiết nằm ở mục Chạy nền local của README.
- Backend khởi động một worker với `.env` sao chép từ mẫu. `GET /health` trả 200 với `{"status":"ok","database":"ok"}`, CORS trả `Access-Control-Allow-Origin: http://localhost:5173` và route không tồn tại trả lỗi 404 theo phong bì chung. Migration chạy hai lần liên tiếp đều báo không có migration mới.
- `TEST_DATABASE_URL=postgresql://localhost:5432/rag_chat_test zsh scripts/verify.sh foundation` đạt 9 trên 9 bước, mã thoát 0. Kiểm tra 27 hợp đồng không lỗi, ruff và định dạng đạt, mypy đạt, pytest 26 test đạt khi có cơ sở dữ liệu, ESLint và typecheck đạt, Vitest 28 test đạt, Vite build đạt và `git diff --check` sạch.
- Fixture phát hành gồm 27 hợp đồng trong `contracts/`, tất cả ở version `0.1.0` và trạng thái `draft`. Danh mục và các điểm cần duyệt nằm trong `contracts/interfaces.md`. Hợp đồng chuyển sang `approved` sau khi người dùng duyệt từng điểm.
- Nhận bàn giao theo mã nhóm như sau. Worker trả mã nhóm, commit cục bộ, tệp đã sửa, lệnh kiểm tra và kết quả thực tế cùng phần cần người ghép xử lý. Điều phối viên review diff, cherry-pick phần đạt lên nhánh phase, sửa tích hợp trong commit riêng và chạy đích kiểm tra của phase trên chính nhánh đó.
- Ngày 2026-12-04 phase 00 mở lại với nhóm P0-E để cập nhật hợp đồng và tài liệu theo G1–G11. P0-A đến P0-D giữ kết quả đã ghép.
- 2026-12-07 16:52 +07 — Người dùng duyệt phân công và bắt đầu P0-E. Coordinator đã fast-forward tới `origin/main` tại `b0b5f28`. Orca đã nhận lệnh giao P0-E.1, P0-E.2 và P0-E.3 cho `phase-1-worker-1`, `phase-1-worker-2` và `phase-1-worker-3` tương ứng. Mỗi task bắt đầu bằng đồng bộ `origin/main` và xác nhận commit. Coordinator phụ trách P0-E.4.
- 2026-12-07 17:04 +07 — Ba worker đã bàn giao. Coordinator ghép fixture tài khoản, thống kê, tài liệu và hỏi đáp, đồng bộ tài liệu cùng test frontend. `TEST_DATABASE_URL=postgresql://localhost:5432/rag_chat_test zsh scripts/verify.sh foundation` đạt 9/9 bước với 32 fixture, 26 test backend và 28 test frontend. Bản tích hợp đang ở worktree coordinator để duyệt.
- 2026-12-07 17:08 +07 — Người dùng chốt P0-E.1 và cho phép triển khai Phase 01. Đã đánh dấu hợp đồng tài khoản, xác thực và `admin.stats` version `1.0.0` là `approved`. Phase 01 lấy số liệu 7 ngày theo ngày Việt Nam, gồm hôm nay. Các hợp đồng tài liệu và hỏi đáp vẫn ở trạng thái `draft`.

### Nhật ký Phase 01

- 2026-12-07 17:09 +07 — Coordinator xác nhận `origin/main` tại `b0b5f28`. Đã lưu ba bản bàn giao P0-E trên nhánh local `archive/p0-e-worker-1`, `archive/p0-e-worker-2` và `archive/p0-e-worker-3`. Orca đã nhận lệnh giao P1-A, P1-B/P1-D và P1-C cho ba worktree hiện có. Worker dùng hợp đồng đã duyệt từ worktree coordinator vì bản này chưa có trên `origin/main`. Phần backend cần dependency mới đang chờ duyệt riêng.
- 2026-12-07 17:31 +07 — Worker 2 bàn giao phần phiên, xác thực và thống kê. Coordinator đã ghép 33 tệp và chạy `verify.sh foundation` với PostgreSQL local, đạt 9/9 bước, 58 test backend và 28 test frontend. Test API xác thực dùng bộ băm và ký token giả. Tích hợp endpoint qua ứng dụng chính còn phụ thuộc repository tài khoản và các dependency backend chờ duyệt.
- 2026-12-07 18:40 +07 — Đã ghép migration, repository và router tài khoản của worker 1 cùng giao diện RAG của worker 3. Test frontend nạp fixture đã duyệt trực tiếp từ `contracts/`. Đích `auth` dùng bộ kiểm tra chung và đạt 9/9 bước với PostgreSQL local, gồm 130 test backend và 56 test frontend. Đã sửa hai test migration vốn giả định chỉ có migration 0001 để chạy được sau khi ghép 0002 và 0003. Tailwind và plugin Vite đều ở version 4.3.5. Router tài khoản, phiên và thống kê đang chờ ghép vào ứng dụng chính sau khi duyệt dependency. Kiểm tra trên trình duyệt với backend tích hợp cũng đang chờ bước này.
- 2026-12-18 — Đóng Phase 01 trên nhánh `phase/02-documents` (từ `origin/main` `81001b0`). Đã cài `bcrypt==5.1.0`, `PyJWT==2.15.1`, `python-multipart==0.0.36`, `chromadb==1.5.9`, `sentence-transformers==6.3.0`, `pypdf==7.4.1`, `python-docx==1.2.0`, `rank-bm25==0.2.2` và ghim vào `backend/requirements.txt`. `app/auth/crypto.py` có bcrypt và PyJWT (HS256, khóa `AUTH_JWT_SECRET`, để trống thì sinh khóa ngẫu nhiên mỗi lần chạy). Router tài khoản, xác thực và thống kê đã đăng ký qua `app/platform.py` vào `MODULES`. Test ghép thật nằm ở `tests/test_platform_wiring.py`. Backend 134 test đạt.

### Nhật ký Phase 02

- 2026-12-18 — Người dùng duyệt 4 điểm: hợp đồng `documents.*` và `document_groups.*` (đã chuyển `approved`, `check_contracts` đạt 32 hợp đồng), dependency mới, đóng Phase 01 và embedding giả lập cho test. Đã đăng ký đích `documents` trong `scripts/verify.sh`, chạy đạt 9/9 bước. Phân công: W1 = P2-A + P2-B + P2-C, W2 = P2-D + P2-E, W3 = P2-F + P2-G.
- 2026-12-18 — PR #5 đã merge vào `main` (`0646857`). Orca đã nhận lệnh giao ba worker mới từ `origin/main`: `phase-2-worker-1` (W1) nhận P2-A/B/C, `phase-2-worker-2` (W2) nhận P2-D/E, `phase-2-worker-3` (W3) nhận P2-F/G. Cả ba chạy qua Run `run_d7b69e2d283c`. Spec nằm ở thư mục tạm của phiên coordinator. Coordinator giữ phần ghép: `main.py`, `modules.py`, `platform.py`, thứ tự migration, `verify.sh`, `requirements.txt`. Chờ worker bàn giao.
- 2026-12-18 — W1, W2, W3 bàn giao `succeeded`. Coordinator ghép trên nhánh `phase/02-integration` (từ `origin/main`, merge `--no-ff` W1, W3, W2; push cùng ngày). Mã ghép: `app/documents/backends.py` (parser + chỉ mục thật, từ chối danh sách cá nhân bằng `looks_like_personal_list`), `catalog/file_lookup.py` (catalog cho `/uploads/`), `DOCUMENTS_MODULE` và `FILES_MODULE` vào `PLATFORM_MODULES`, `DocumentsPage` vào `App.tsx`. Luồng nạp phục hồi và dựng lại BM25 ở đầu luồng nền, nên ứng dụng vẫn khởi động khi chưa có PostgreSQL. Kết quả: ruff, `ruff format --check`, mypy sạch; pytest 248 đạt; `verify.sh documents` 9/9; `check_contracts` 32 hợp đồng. Quy tắc đọc `/uploads/` theo `files/service.can_read` (bản hết hạn, chưa hiệu lực, chưa duyệt đều `404` kể cả admin), không dùng `can_open_file` của W2. Mâu thuẫn: kế hoạch P2-F.3 ghi `404` khi thiếu phiên, hợp đồng ghi `401` (đã sửa kế hoạch); `contracts/chat/internal/chunk.json` đã được người dùng duyệt sang `approved` (2026-12-18); `contracts/documents/*` dẫn `DATABASE.md#4-công-bố-và-gỡ-phiên-bản` nhưng tiêu đề thật là "4. Vòng đời phiên bản". Chưa làm: so sánh giao diện với `design/`, embedding `BAAI/bge-m3` thật, build Docker, kiểm nghiệm thu thủ công (ngắt backend khi đang nạp).

### Nhật ký Phase 03

- 2026-12-19 — Người dùng duyệt đầu vào Phase 03 và yêu cầu tạo nhánh, viết spec. Quyết định: dependency mới được duyệt (chỉ cần ghim `httpx==0.29.0` vào `requirements.txt` làm client mô hình, chuyển từ `requirements-dev.txt`); dùng cách chia P3-A đến P3-H của thư mục kế hoạch này và đã đồng bộ `docs/PLAN.md`; nhánh `phase/03-chat` tạo từ `origin/main` (`1ecfa8d`); thời hạn lưu lịch sử phiên 90 ngày kể từ tin nhắn cuối; hạn câu chờ làm rõ, giới hạn tần suất, quota và JWT dùng mặc định cấu hình bằng biến môi trường.
- 2026-12-19 — Hợp đồng `chat.*` (10 tệp) được coi là đã duyệt theo yêu cầu "tạo nhánh và viết spec", chuyển `approved`. Ba tệp `chat.feedback`, `chat.internal.generator_draft`, `chat.internal.validator_result` nâng `0.1.0` lên `1.0.0`; `interfaces.md` đã đồng bộ. `check_contracts` đạt 32 hợp đồng. Thêm vào `Settings` và `.env.example`: `CHAT_DEADLINE_SECONDS=20`, `CHAT_RATE_LIMIT_PER_MINUTE=10`, `CHAT_DAILY_QUOTA=100`, `CHAT_HISTORY_RETENTION_DAYS=90`, `CLARIFICATION_TTL_MINUTES=30`, `RETRIEVAL_TAU1=0.5`, `VALIDATOR_TAU2=0.8`, `MODEL_REQUEST_TIMEOUT_SECONDS=15`, `MODEL_MAX_RETRIES=1`, ba biến `*_FALLBACK_MODEL`. Các giá trị này là mặc định do coordinator đề xuất, chưa phải ngưỡng nghiệm thu. Đăng ký đích `chat` trong `scripts/verify.sh`.
- 2026-12-19 — Phân công: W1 = P3-A + P3-B + P3-F, W2 = P3-C + P3-D + P3-E, W3 = P3-G, W4 = P3-H. Coordinator giữ phần ghép: `main.py`, `modules.py`, `platform.py`, thứ tự migration (chat bắt đầu từ `0007`), `verify.sh`, `requirements.txt`, `App.tsx`. Thứ tự ghép W1, W2, W3, W4. Kiểm thử dùng phản hồi mô hình giả lập vì endpoint thật chưa xác minh. Nghiệm thu trên endpoint thật và chính sách dữ liệu của endpoint còn chờ người dùng xác nhận.

- 2026-12-20 — Phase 03 ghép xong trên `phase/03-chat`, người dùng duyệt các điểm lệch nhỏ, chuyển sang commit và mở PR.

### Nhật ký Phase 04

- 2026-12-20 — PR #8 (Phase 03) đã merge vào `origin/main` (`863b0c5`). Người dùng chốt: dùng Ragas trong `evaluation/requirements.txt` riêng (không đụng `backend/requirements*.txt`); kiểm thử đầu cuối qua API (httpx + ASGI + PostgreSQL thật, mô hình và embedding giả), không dùng Playwright; corpus lấy từ `fixtures/documents/` rồi mở rộng bằng văn bản mẫu tự soạn, nhãn do worker soạn và người dùng rà lại; chưa có mô hình thật nên bộ đo chạy `--mock`. Phân công: W1 = P4-A, W2 = P4-B, W3 = P4-C, W4 = P4-D. Nhánh `phase/04-delivery` từ `origin/main` (`863b0c5`).
- 2026-12-20 — Ghép xong W1–W4 trên `phase/04-delivery`. Đã đăng ký đích `delivery` trong `scripts/verify.sh` (kiểm dữ liệu, test bộ đo, smoke `--mock`, e2e, test sao lưu, khoảng trắng), chạy đạt 6/6.
- 2026-12-24 — PR #9 đã squash-merge vào `origin/main` (`d5feac5`); nhánh `phase/04-real-acceptance`. Người dùng chốt chỉ hoàn tất phần cục bộ: không gọi mô hình hay judge thật, không dùng credential. Kiểm sẵn sàng: thiếu toàn bộ biến mô hình và judge, không có `backend/.env`, `bge-m3` và reranker chưa có cache; PostgreSQL test cô lập sẵn sàng; 3 checksum dữ liệu khớp. Sửa lỗi bộ đo làm chế độ thật không khởi động được (`auth_jwt_secret` sai kiểu), thêm ca hồi quy. Điền `docs-ops/HANDOVER.md`, ghi giới hạn `as_of_date` và nhãn thiếu nguồn, không sửa tập đóng băng. `verify.sh delivery` đạt 5/6 do một ca e2e chập chờn (`"145"` trùng `request_id`); chạy lại riêng `tests/e2e` đạt 39/39. P4-B.2, P4-B.3, P4-D.3 vẫn mở.
- 2026-12-24 — Bàn giao MVP để tự chạy thử, nhánh `phase/04-mvp-handoff` từ `origin/main` `f87126d` (PR #11 đã merge). Người dùng chốt: "chưa cần chạy thử hãy hoàn thành mvp là được rồi tôi sẽ chạy thử". Phạm vi chỉ tài liệu: README có đường chạy local và checklist tự thử, `docs-ops/HANDOVER.md` cập nhật trạng thái. MVP gồm các luồng đã có trên main: bootstrap quản trị viên, đổi mật khẩu, cấp tài khoản; nạp tài liệu có phân quyền; hỏi đáp có trích dẫn và mở nguồn theo quyền; lịch sử và feedback. Đường cài đặt chỉ rà tĩnh từ mã; không chạy ứng dụng, test, Docker hay mô hình; kiểm tĩnh duy nhất là `git diff --check`. P4-B.2, P4-B.3, P4-D.3 vẫn mở, không đánh dấu nghiệm thu đạt.

## Các phase

Số đầu việc chỉ đếm các ô kiểm có mã dạng `P2-B.1` trong mục **Đầu việc**. Các bước nghiệm thu và điều kiện ghép nằm ngoài số đếm.

| Phase | Nhóm | Đầu việc | Có thể làm song song |
| --- | ---: | ---: | --- |
| [00 · Nền mã và hợp đồng](phase-00-nen-ma-va-hop-dong.md) | 5 | 16 | Backend, frontend và hợp đồng bắt đầu riêng. P0-E cập nhật hợp đồng theo G1–G11 trong lúc P1-C.4, P2-A, P2-B, P2-C và P4-A chạy. |
| [01 · Tài khoản và phân quyền](phase-01-tai-khoan-va-phan-quyen.md) | 4 | 12 | Tài khoản, xác thực, thống kê và giao diện dùng chung hợp đồng. Giao diện bắt đầu bằng khung chung từ `design/` và phản hồi mẫu. |
| [02 · Nạp và quản trị tài liệu](phase-02-nap-va-quan-tri-tai-lieu.md) | 7 | 24 | Nguồn mẫu, parser, chỉ mục, vòng đời và nhóm tài liệu, hàng chờ nạp, phục vụ tệp và giao diện tách việc. Ghép luồng nạp sau các đầu ra cần thiết. |
| [03 · Hỏi đáp và kiểm chứng](phase-03-hoi-dap-va-kiem-chung.md) | 8 | 27 | Client mô hình, Planner, truy xuất, Generator, Validator, làm rõ, lịch sử phiên và giao diện có thể viết riêng theo fixture. |
| [04 · Nghiệm thu và bàn giao](phase-04-nghiem-thu-va-ban-giao.md) | 4 | 12 | Chuẩn bị bộ câu hỏi, bộ đo, kiểm thử đầu cuối và sao lưu theo nhóm tệp riêng. |
| **Tổng** | **28** | **91** | Một worker có thể nhận nhiều nhóm theo thứ tự phụ thuộc. |

## Thay đổi chính

- Backend theo nhóm trong `backend/app/`, migration trong `backend/migrations/`, kiểm thử trong `backend/tests/`.
- Frontend theo tính năng trong `frontend/src/`, giao diện dựng bằng Tailwind CSS theo `design/`. Fixture hợp đồng dùng chung trong `contracts/`, mô tả kế hoạch trong thư mục hiện tại.
- PostgreSQL lưu tài khoản và trạng thái phiên, nhóm tài liệu, phiên bản, hàng chờ tác vụ nạp, câu hỏi chờ làm rõ, lịch sử phiên hỏi đáp, phản hồi và thống kê theo ngày. ChromaDB có metadata `version_id`. Mỗi phase ghi rõ nhóm chịu trách nhiệm soạn migration và tệp cần ghép.

## Kiểm tra và nghiệm thu

`scripts/verify.sh` là đích tạo ở P0-D. Các lệnh `zsh scripts/verify.sh ...` trong plan là giao diện kiểm tra dự kiến sau khi mở nền mã. P0-D ánh xạ từng đích sang các lệnh lint, kiểm tra kiểu, test và build thực tế của stack đã duyệt. Mỗi phase đăng ký bộ kiểm tra của mình và trả mã lỗi khác 0 khi điều kiện kiểm tra thất bại.

- Chạy từng bộ kiểm tra theo phase, sau đó chạy `zsh scripts/verify.sh all` trên bản tích hợp. Ghi lệnh, kết quả, phạm vi fixture và môi trường đã dùng.
- Nghiệm thu thực tế có nạp tài liệu, đăng nhập theo role, đổi mật khẩu tạm, truy xuất theo khóa và role, hỏi bổ sung, xem lại phiên, mở nguồn đúng quyền, xóa tài liệu, khởi động lại và kiểm tra khôi phục từ bản sao lưu.
- Báo kết quả Ragas và các chỉ số độ bao phủ, từ chối nhầm, trích dẫn, độ trễ, lỗi và chi phí trên tập dữ liệu, cấu hình đã ghi nhận. [Tiêu chí nghiệm thu](../../REQUIREMENTS.md)

## Chạy lại và phục hồi

- Chạy các hộp kiểm thao tác ghi trên môi trường kiểm thử riêng. Dùng fixture có định danh ổn định. Tác vụ nạp phục hồi giữ `job_id`, tránh tạo trùng chunk và vector khi thử lại.
- Nếu tích hợp lỗi, giữ nhóm ở trạng thái đang làm và quay lại bản ghép đã kiểm tra. Đối với trạng thái kho và migration, ưu tiên thử sửa tiến và phục hồi từ snapshot kiểm thử theo tài liệu phase.

## Phụ thuộc

- Giữ stack hiện có trong tài liệu. Tailwind CSS là dependency mới duy nhất người dùng đã duyệt theo G1, P1-C.4 cài đúng version ghi ở bảng quyết định. Công nghệ mới khác nếu phát sinh tuân theo quy tắc đồng ý trước khi cài.
- Dữ liệu PTIT đã duyệt, quyền dùng endpoint mô hình và môi trường kiểm thử phụ thuộc cấu hình của nhóm.

## Rủi ro và cách xử lý

| Rủi ro | Cách xử lý |
| --- | --- |
| Worker ghi đè tệp chung | Một người ghép giữ quyền sửa tệp chung, nhận phần đăng ký route, migration và dependency từ từng nhóm. |
| Worker triển khai theo schema hoặc API khác nhau | Phát hành fixture cùng hợp đồng duyệt, kiểm tra fixture ở biên frontend và backend trước khi ghép. P1–P3 chỉ dùng hợp đồng P0-E đã duyệt. |
| Endpoint mô hình chưa khả dụng | Dùng dữ liệu giả lập để tiếp tục viết và kiểm thử. Ghi rõ phép thử thật còn thiếu trong nghiệm thu. |
| Chỉ mục và trạng thái tài liệu lệch khi lỗi giữa chừng | Tiêm lỗi trong kiểm thử nội bộ, phục hồi theo `job_id` và đối chiếu phiên bản đã công bố. |
| Xóa vĩnh viễn dừng giữa PostgreSQL, `uploads/` và ChromaDB | Xóa bản ghi trong một giao dịch PostgreSQL trước, sau đó dọn tệp và vector theo danh sách đã ghi. Dọn lại phần còn sót khi khởi động. Kiểm thử lỗi ở từng bước. |
| Nhầm quyền đọc tài liệu hoặc lộ bản nháp | Lọc theo role, nhóm bật, tài liệu bật và hiệu lực ở lớp tệp và trước khi trả lời, chỉ dùng đầu ra đã kiểm chứng. |
| Lịch sử phiên lưu thêm dữ liệu người dùng | Lọc PII trước khi lưu, chỉ chủ tài khoản đọc được phiên của mình. P0-E.4 chốt thời hạn lưu với người dùng. |

## Phát hiện khi triển khai

- P4-C F-1 (đã sửa): `docs/CHECK.md:224,232` yêu cầu hoàn quota khi trả 503/504. Code nay hoàn qua `refund_daily_quota` (`backend/app/chat/throttle.py`) gọi từ `ChatOrchestrator.handle`; `docs/WORKFLOW.md:15` đã ghi hoàn. Test e2e `test_quota_duoc_hoan_khi_tra_503` hết xfail.
- P4-C D-1 (đã sửa tài liệu): `docs/API.md` dòng `422` nay nói chỉ tệp rỗng trả `422`; tệp hỏng được nhận `202` rồi job `failed`.
- P4-C D-3 (đã sửa tài liệu): `docs/ARCHITECTURE.md` nay ghi tần suất theo phút ở bộ nhớ, quota ngày ở bảng `chat_daily_usage`.
- P4-B: backend lọc phiên bản tài liệu theo ngày hiện tại, bỏ qua `as_of_date` của mẫu. Các ca hỏi phiên bản cũ phụ thuộc ngày chạy.
- P4-B: import `app.chat.module` trực tiếp (không qua `app.main`) gây circular import. Bộ đo né bằng import trễ.
- P4-D: ChromaDB chạy nhúng trong backend nên "dừng ChromaDB" thành "dừng backend". Ứng dụng chưa có chế độ bảo trì.

## Nhật ký quyết định

- 2026-12-03 16:00:27 +07 — Tách phase nền mã và chốt hợp đồng ra riêng theo lựa chọn của người dùng.
- 2026-12-03 16:00:27 +07 — Đếm mỗi đầu việc có mã đúng một lần. Dùng bảng phụ thuộc thay cho dự báo thời gian.
- 2026-12-04 09:56:26 +07 — Nhận `design/` ở commit `f230013` làm mẫu giao diện. Thêm P1-C.4 cho khung giao diện chung. Thiết kế quyết định trình bày, hợp đồng quyết định dữ liệu và hành vi.
- 2026-12-04 10:55:36 +07 — Người dùng chốt G1–G11. Mở lại phase 00 với P0-E để cập nhật hợp đồng và tài liệu. Thêm P1-D thống kê, P2-D.4 và P2-G.4 cho nhóm tài liệu, P2-E.4 ghi chỉ số tài liệu, P3-G.4 lịch sử phiên, P3-G.5 ghi lượt hỏi và P3-H.4 danh sách phiên. Tổng tăng từ 79 lên 91 đầu việc.

## Kết quả và bàn giao

Điền sau triển khai, gồm kết quả kiểm tra, sai lệch đã được duyệt và phần cần theo dõi.

### Phase 03

- Kiểm tra: backend `ruff`, `mypy app`, `pytest tests` đạt (khoảng 500 test, gồm `tests/chat/test_integration.py` chạy chuỗi thật với mô hình và chỉ mục giả). Frontend `lint`, `typecheck`, `test` (101), `build` đạt. `scripts/verify.sh chat` đạt.
- Ghép: `app/chat/backends.py` nối Protocol của W3 với kiểu của W1 và W2. `app/chat/module.py` đăng ký module và dọn nền mỗi giờ. Retriever dùng chung chỉ mục với module tài liệu qua `app.state.document_indexer`.
- Sai lệch đã được người dùng duyệt (2026-12-20): `supplement` là chuỗi tự do. Feedback trả `404` cho cả không tồn tại lẫn của người khác. Rating không hữu ích là `not_helpful`. `[n]` trong câu trả lời được đánh số lại theo `citations`. `request_id` không có tiền tố `req_`.
- Hạn chế: giới hạn theo phút nằm trong bộ nhớ, chỉ đúng với một tiến trình. Cross-Encoder `BAAI/bge-reranker-v2-m3` nạp lười, chưa kiểm chứng tải được. `evaluate.py` mới chạy `--mock`. Chưa so sánh trực quan UI với `design/client.html`.
- Chờ người dùng: endpoint mô hình thật `http://monback-server:13765/v1` (xác thực, định danh mô hình, chính sách dữ liệu) và nghiệm thu giá trị mặc định (10 lượt/phút, 100 lượt/ngày, TTL làm rõ 30 phút, τ1=0.5, τ2=0.8, timeout 15s, deadline 20s).

### Phase 04

- Kiểm tra: `scripts/verify.sh delivery` đạt 6/6 (dữ liệu 42 dev + 92 test, 54 test bộ đo, smoke `--mock`, e2e 39 đạt, 19 test sao lưu/phục hồi). Sao lưu và phục hồi đã thử thật vào DB và thư mục mới (mô hình giả): offline 12 OK, online 8 OK, ca từ chối đúng.
- Sửa trong phase: F-1 (hoàn quota khi 503/504, sửa `backend/app/chat/`), D-1 và D-3 (sửa tài liệu).
- Bàn giao: `evaluation/` (dữ liệu, bộ đo `python -m evaluation.run`, README), `tests/e2e/` (kèm `FINDINGS.md`), `scripts/backup.sh`, `restore.sh`, `verify_restore.py`, `docs-ops/` (RUNBOOK, HANDOVER, RESTORE_REPORT).
- Chưa làm: P4-B.2, P4-B.3, P4-D.3. Chưa có số đo thật (Faithfulness, Answer Relevancy, Context Precision/Recall, p50/p95, chi phí) vì chưa có endpoint và khóa mô hình. Citation accuracy cần người rà `citation_review.csv`. P4-D.3 chờ số đo thật. Chưa thử Docker compose, `bge-m3` và Cross-Encoder thật.
- Chờ người dùng: endpoint, khóa, tên mô hình và đơn giá (`evaluation/pricing.json` đang 0); rà nhãn dev/test của W1; tên khóa đóng băng: đề xuất giữ cả `frozen` (tương thích) và `test_frozen`/`dev_frozen` (chuẩn, bộ đo ưu tiên); quyết định một hay nhiều tiến trình; dọn worktree `p3-w*` và `p4-w*`.

## Điểm cần chốt khi thực hiện

- P0-C ghi các chi tiết còn mở của schema, ví dụ payload và cách tích hợp đã duyệt. Chốt từng phần trước khi worker viết dựa trên phần đó.
- P0-E trình người dùng duyệt hợp đồng đổi theo G1–G11 ở version `1.0.0`, cùng thời hạn lưu lịch sử phiên. P1–P3 chỉ làm phần dùng hợp đồng sau khi hợp đồng đó được duyệt.
- P3-A xác nhận xác thực, định danh mô hình, định dạng endpoint và tuyến truyền được phép trước khi gửi dữ liệu thật.
- P4-A và P4-B chốt corpus, ngưỡng hoặc số lượt còn ở mức đề xuất và cấu hình nghiệm thu trước khi chạy bộ kiểm thử độc lập.
