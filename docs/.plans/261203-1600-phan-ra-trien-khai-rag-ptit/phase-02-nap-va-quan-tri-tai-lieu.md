# Phase 02 · Nạp và quản trị tài liệu

## Mục tiêu

Admin nạp tài liệu vào hàng chờ mà không phải chờ, theo dõi tiến trình, sửa metadata, gán nhóm và role, bật hoặc tắt context theo nhóm và từng tài liệu, và xóa vĩnh viễn tài liệu. Hai chỉ mục và API mở tệp phục vụ đúng phiên bản, hiệu lực, role và cờ context.

## Phạm vi

- P2-A sở hữu `fixtures/documents/` và danh mục nguồn. P2-B sở hữu `backend/app/documents/parsing/`.
- P2-C sở hữu `backend/app/indexing/` và interface đọc chỉ mục cho P3-C. P2-D sở hữu `backend/app/documents/catalog/` và đề xuất migration nhóm tài liệu, tài liệu, phiên bản, chunk.
- P2-E sở hữu `backend/app/documents/ingestion/`, `backend/app/documents/routes.py` và đề xuất migration bảng tác vụ dùng làm hàng chờ. P2-F sở hữu `backend/app/documents/files/`. Người ghép đăng ký router, mount và migration.
- P2-G sở hữu `frontend/src/admin/documents/`. Mỗi nhóm thêm kiểm thử cùng module dưới `backend/tests/` hoặc `frontend/tests/`.
- P2-G làm theo `design/admin_management_rag.html` và `design/admin_management_modal_rag.html` trong khung AdminLayout của P1-C.4, áp dụng quy ước và quyết định G6–G10 trong [Thiết kế giao diện](SUMMARY.md#thiết-kế-giao-diện).

## Điều kiện bắt đầu và ghép

| Nhóm | Được bắt đầu khi | Được ghép khi | Song song |
| --- | --- | --- | --- |
| P2-A Nguồn mẫu | Kế hoạch được duyệt | Danh mục và fixture đã duyệt sử dụng | P0, P1, P2-B, P4-A |
| P2-B Parser và chunk | P0-A và interface chunk P0-C | P2-A để đối chiếu mẫu nguồn | P2-A, P2-C, P2-D |
| P2-C Hai chỉ mục | P0-A và fixture chunk P0-C | P2-B xác nhận metadata và tokenizer trên chunk thật; ghép công bố cùng P2-E | P2-B, P2-D |
| P2-D Vòng đời, nhóm và quyền nguồn | P0-A và hợp đồng tài liệu P0-E.2 đã duyệt | P1-A bàn giao thứ bậc role; migration qua kiểm tra | P2-B, P2-C, P2-E, P2-F |
| P2-E Hàng chờ nạp và API quản trị | P0-A và hợp đồng tác vụ P0-E.2 đã duyệt | P1-B, P1-D, P2-B, P2-C và P2-D | Viết điều phối bằng fixture khi các nhóm còn đang làm |
| P2-F Mở tệp có quyền | P0-A và ví dụ cookie/tệp P0-C | P1-B, P2-D và ít nhất một tệp nạp thật từ P2-E | Có thể kiểm thử mount riêng bằng fixture |
| P2-G UI kho tài liệu | P0-B, fixture tài liệu P0-E.2 đã duyệt và khung chung P1-C.4 | P1-C, P2-E, P2-F để nghiệm thu trình duyệt | P2-B đến P2-F |

## Đầu việc

### P2-A · Nguồn và dữ liệu mẫu

- [x] **P2-A.1** Lập danh mục nguồn PTIT theo quy chế, học phí, học bổng, thủ tục và thông báo chung. Ghi nguồn, quyền sử dụng, phạm vi khóa và role dự kiến của từng tài liệu.
- [x] **P2-A.2** Chuẩn bị mẫu cho nhiều phiên bản, mốc hết hiệu lực, số hiệu văn bản và bảng học phí. Chuẩn bị ca âm tính bằng dữ liệu giả lập cho tài liệu có PII, tệp lỗi và tệp vượt 30 MB.
- [x] **P2-A.3** Bàn giao danh mục, tệp đã duyệt và vị trí nguồn đối chiếu cho P2-B và P4-A. Ghi tài liệu dự kiến thu thập còn thiếu.

### P2-B · Trích xuất, kiểm tra và chia đoạn

- [x] **P2-B.1** Kiểm tra giới hạn 30 MB, định dạng thực và nội dung PDF có lớp văn bản, DOCX, TXT. Tách tệp lỗi trước lập chỉ mục.
- [x] **P2-B.2** Chuẩn hóa văn bản, giữ vị trí trích dẫn. Chia bảng học phí theo dòng, lặp tiêu đề, đơn vị tiền và chú thích trong từng chunk.
- [x] **P2-B.3** Trả chunk với định danh ổn định, văn bản, vị trí và `version_id`. Kiểm tra số liệu và nội dung trích xuất với bộ mẫu P2-A.

### P2-C · ChromaDB và BM25

- [x] **P2-C.1** Tạo embedding và ghi vector theo định danh chunk ổn định, kèm metadata `version_id`. Cung cấp interface tìm kiếm Dense theo tập phiên bản và xóa vector theo tập phiên bản.
- [x] **P2-C.2** Tạo chỉ mục BM25 trong bộ nhớ từ chunk PostgreSQL. Dùng cùng tokenizer ở nạp và tìm, giữ trọn số hiệu như `123/QĐ-HV`.
- [x] **P2-C.3** Dựng BM25 khi khởi động và chuẩn bị snapshot mới trước khi công bố hoặc sau khi xóa tài liệu. Bàn giao cơ chế đọc nhất quán và thao tác hoán đổi chỉ mục cho P2-E.

### P2-D · Vòng đời, nhóm và quyền nguồn

- [x] **P2-D.1** Lưu tài liệu, nhóm, `access_role`, `context_enabled`, phiên bản, hash, đường dẫn, khóa áp dụng, ngày hiệu lực và ngày hết hạn. Ràng buộc định danh phiên bản và xung đột ngày theo phạm vi.
- [x] **P2-D.2** Xác định `version_id` đủ điều kiện theo ngày Việt Nam, role người hỏi so với `access_role`, nhóm bật, tài liệu bật, trạng thái công bố và khóa. Kiểm tra bản tương lai, bản cũ nạp muộn, hết hạn, phạm vi chung, giảng viên đọc tài liệu `student` và sinh viên bị chặn với tài liệu `lecturer`.
- [x] **P2-D.3** Sửa metadata, nhóm, `access_role` và `context_enabled`. Xóa vĩnh viễn tài liệu theo G10 bằng cách xóa bản ghi trong một giao dịch rồi trả danh sách tệp và `version_id` cần dọn. Ghi sự kiện quản trị.
- [x] **P2-D.4** Tạo bảng và repository `document_groups` với tên duy nhất và `context_enabled`. Liệt kê kèm số tài liệu, tạo, đổi tên, bật hoặc tắt context và xóa nhóm rỗng. Nhóm còn tài liệu trả `409 group_not_empty`.

### P2-E · Hàng chờ nạp và API quản trị

- [x] **P2-E.1** Nhận multipart, chặn tệp trên 30 MB bằng `413`, lưu tệp vào vùng tạm, ghi tác vụ `queued` và trả `202` ngay cùng `job_id` và `queue_position`. Xử lý bản trùng và xung đột theo hợp đồng.
- [x] **P2-E.2** Chạy một luồng nạp nền lấy tác vụ `queued` cũ nhất và xử lý tuần tự từng tác vụ qua `processing` tới `ready` hoặc `failed`. Mỗi tác vụ kiểm tra việc duyệt nguồn, xử lý parser và hai chỉ mục, rồi công bố nhất quán với PostgreSQL. Trả trạng thái, vị trí trong hàng chờ và mã lỗi qua endpoint theo dõi.
- [x] **P2-E.3** Phục hồi tác vụ dở với cùng `job_id` khi khởi động lại. Ghép danh sách, lịch sử, sửa, xóa vĩnh viễn và API nhóm tài liệu của P2-D vào API quản trị. Xóa tài liệu có tác vụ `queued` hoặc `processing` trả `409 document_busy`. Sau khi xóa bản ghi, dọn tệp `uploads/`, vector và dựng lại BM25, phần dọn còn sót chạy lại khi khởi động. Kiểm tra công bố lỗi giữ bản đang phục vụ.
- [x] **P2-E.4** Đăng ký với P1-D số liệu tài liệu theo định dạng, số chunk, tỷ lệ tài liệu đã lập chỉ mục, số tài liệu và nhóm đang làm context. Tăng bộ đếm lượt nạp và lượt nạp lỗi theo ngày.

### P2-F · Xem tệp có quyền

- [x] **P2-F.1** Nối cookie phiên với kiểm tra role so với `access_role`, đường dẫn chuẩn hóa và phiên bản đã duyệt trước mount `/uploads/`.
- [x] **P2-F.2** Phục vụ PDF hoặc TXT để mở trực tiếp. Kiểm tra `GET`, `HEAD` và request theo khoảng byte đi qua cùng điều kiện quyền.
- [x] **P2-F.3** Kiểm thử sinh viên mở tài liệu `lecturer` hoặc `admin`, tài liệu hết hiệu lực, tệp chưa duyệt và tài liệu đã xóa vĩnh viễn trả `404`; thiếu phiên hoặc phiên bị thu hồi trả `401` theo hợp đồng `auth.uploads_get`.

### P2-G · Giao diện quản trị tài liệu

- [x] **P2-G.1** Làm thẻ thống kê từ `GET /admin/stats`, danh sách tài liệu và lịch sử phiên bản, thể hiện nhóm, role, AI Context, phạm vi khóa và hiệu lực. Thẻ thống kê và bảng kho tài liệu theo `design/admin_management_rag.html`, áp dụng G6 đến G8. Lịch sử phiên bản chưa có trong thiết kế, dựng bằng bảng hoặc modal cùng kiểu.
- [x] **P2-G.2** Làm form nạp gồm tệp, nhóm, role, AI Context và metadata hợp đồng, chặn tệp trên 30 MB trước khi gửi. Modal đóng ngay sau khi nhận `202`. Bảng hiển thị trạng thái và vị trí trong hàng chờ, cập nhật theo `job_id` tới khi sẵn sàng hoặc lỗi. Hiển thị kết quả nạp trùng và xung đột. Modal thêm tài liệu theo `design/admin_management_modal_rag.html`, áp dụng G9. Trạng thái hàng chờ, lý do lỗi, nạp trùng và xung đột chưa có trong thiết kế, dựng bằng huy hiệu trạng thái và modal cùng kiểu.
- [x] **P2-G.3** Làm sửa metadata, nhóm, role và AI Context, xóa vĩnh viễn kèm xác nhận "không thể hoàn tác". Hiển thị lỗi `document_busy`. Kiểm tra cách trình duyệt mở tệp được cấp quyền qua liên kết do API trả. Modal sửa và xác nhận theo `design/admin_management_modal_rag.html`, áp dụng G8 và G10.
- [x] **P2-G.4** Làm modal "Phạm vi AI Context" bật hoặc tắt từng nhóm, thêm nhóm, đổi tên và xóa nhóm rỗng theo `design/admin_management_rag.html`, áp dụng G8. Hiển thị lỗi `group_not_empty`. Đổi tên và xóa nhóm chưa có trong thiết kế, dựng bằng nút biểu tượng cùng kiểu.

## Tiêu chí nghiệm thu

Admin nạp tài liệu thật hoặc tệp thử đã duyệt và tiếp tục thao tác khi tác vụ còn trong hàng chờ. Tác vụ chạy tuần tự theo thứ tự gửi. Tác vụ lỗi hay gián đoạn chưa thể công bố bản mới. Bản đang phục vụ còn dùng được, chỉ mục không tạo trùng và quyền mở tệp nhất quán với truy xuất theo role, nhóm và cờ context. Tài liệu xóa vĩnh viễn biến mất khỏi PostgreSQL, `uploads/`, ChromaDB và BM25.

## Kiểm tra

- `zsh scripts/verify.sh documents`
- `git diff --check`
- Trên kho kiểm thử, gửi liên tiếp nhiều tệp và kiểm tra thứ tự xử lý cùng `queue_position`. Ngắt backend trong lúc nạp, kiểm tra cùng `job_id`, số chunk và vector sau phục hồi và phiên bản xuất hiện khi đổi ngày hiệu lực. Xóa một tài liệu rồi đối chiếu tệp, chunk, vector và kết quả BM25. Ghi mẫu bảng biểu, trạng thái và ca quyền tệp vào [nhật ký kế hoạch](SUMMARY.md#tiến-độ).
- Mở tệp thiết kế và trang kho tài liệu trên `npm run dev` ở cùng độ rộng cửa sổ. Ghi ảnh chụp hoặc sai khác còn lại vào nhật ký kế hoạch.

## Chạy lại và phục hồi

Dùng định danh ổn định cho từng phiên bản và chunk. Khi một bước ghi thất bại, giữ bản chưa công bố và thử lại trên cùng tác vụ. Khi xóa dừng giữa chừng, chạy lại phần dọn tệp và vector theo danh sách đã ghi. Dùng snapshot hoặc kho kiểm thử riêng khi kiểm tra lỗi lưu trữ và migration.

## Điều kiện hoàn tất

API và giao diện nạp, nhóm tài liệu và xóa đã ghép, kiểm thử phân quyền file, hàng chờ và khởi động lại đã đạt. P3 nhận được interface lấy phiên bản đủ quyền theo role và cờ context, tìm Dense, BM25 và đọc nguồn từ PostgreSQL.
