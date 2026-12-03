# Phase 02 · Nạp và quản trị tài liệu

## Mục tiêu

Admin nạp, theo dõi, gỡ và khôi phục tài liệu. Hai chỉ mục và API mở tệp phục vụ đúng phiên bản, hiệu lực và nhóm đọc.

## Phạm vi

- P2-A sở hữu `fixtures/documents/` và danh mục nguồn. P2-B sở hữu `backend/app/documents/parsing/`.
- P2-C sở hữu `backend/app/indexing/` và interface đọc chỉ mục cho P3-C. P2-D sở hữu `backend/app/documents/catalog/` và đề xuất migration tài liệu, phiên bản, chunk.
- P2-E sở hữu `backend/app/documents/ingestion/`, `backend/app/documents/routes.py` và đề xuất migration tác vụ. P2-F sở hữu `backend/app/documents/files/`. Người ghép đăng ký router, mount và migration.
- P2-G sở hữu `frontend/src/admin/documents/`. Mỗi nhóm thêm kiểm thử cùng module dưới `backend/tests/` hoặc `frontend/tests/`.

## Điều kiện bắt đầu và ghép

| Nhóm | Được bắt đầu khi | Được ghép khi | Song song |
| --- | --- | --- | --- |
| P2-A Nguồn mẫu | Kế hoạch được duyệt | Danh mục và fixture đã duyệt sử dụng | P0, P1, P2-B, P4-A |
| P2-B Parser và chunk | P0-A và interface chunk P0-C | P2-A để đối chiếu mẫu nguồn | P2-A, P2-C, P2-D |
| P2-C Hai chỉ mục | P0-A và fixture chunk P0-C | P2-B xác nhận metadata và tokenizer trên chunk thật; ghép công bố cùng P2-E | P2-B, P2-D |
| P2-D Vòng đời và quyền nguồn | P0-A và fixture metadata P0-C | P1-A xác nhận nhóm đọc; migration qua kiểm tra | P2-B, P2-C, P2-E, P2-F |
| P2-E Tác vụ và API quản trị | P0-A, hợp đồng tác vụ và fixture các biên P0-C | P1-B, P2-B, P2-C và P2-D | Viết điều phối bằng fixture khi các nhóm còn đang làm |
| P2-F Mở tệp có quyền | P0-A và ví dụ cookie/tệp P0-C | P1-B, P2-D và ít nhất một tệp nạp thật từ P2-E | Có thể kiểm thử mount riêng bằng fixture |
| P2-G UI kho tài liệu | P0-B và fixture tài liệu P0-C | P1-C, P2-E, P2-F để nghiệm thu trình duyệt | P2-B đến P2-F |

## Đầu việc

### P2-A · Nguồn và dữ liệu mẫu

- [ ] **P2-A.1** Lập danh mục nguồn PTIT theo quy chế, học phí, học bổng, thủ tục và thông báo chung. Ghi nguồn, quyền sử dụng và phạm vi khóa.
- [ ] **P2-A.2** Chuẩn bị mẫu cho nhiều phiên bản, mốc hết hiệu lực, số hiệu văn bản và bảng học phí. Chuẩn bị ca âm tính bằng dữ liệu giả lập cho tài liệu có PII và tệp lỗi.
- [ ] **P2-A.3** Bàn giao danh mục, tệp đã duyệt và vị trí nguồn đối chiếu cho P2-B và P4-A. Ghi tài liệu dự kiến thu thập còn thiếu.

### P2-B · Trích xuất, kiểm tra và chia đoạn

- [ ] **P2-B.1** Kiểm tra giới hạn, định dạng thực và nội dung PDF có lớp văn bản, DOCX, TXT. Tách tệp lỗi trước lập chỉ mục.
- [ ] **P2-B.2** Chuẩn hóa văn bản, giữ vị trí trích dẫn. Chia bảng học phí theo dòng, lặp tiêu đề, đơn vị tiền và chú thích trong từng chunk.
- [ ] **P2-B.3** Trả chunk với định danh ổn định, văn bản, vị trí và `version_id`. Kiểm tra số liệu và nội dung trích xuất với bộ mẫu P2-A.

### P2-C · ChromaDB và BM25

- [ ] **P2-C.1** Tạo embedding và ghi vector theo định danh chunk ổn định, kèm metadata `version_id`. Cung cấp interface tìm kiếm Dense theo tập phiên bản.
- [ ] **P2-C.2** Tạo chỉ mục BM25 trong bộ nhớ từ chunk PostgreSQL. Dùng cùng tokenizer ở nạp và tìm, giữ trọn số hiệu như `123/QĐ-HV`.
- [ ] **P2-C.3** Dựng BM25 khi khởi động và chuẩn bị snapshot mới trước khi công bố. Bàn giao cơ chế đọc nhất quán và thao tác hoán đổi chỉ mục cho P2-E.

### P2-D · Vòng đời và quyền nguồn

- [ ] **P2-D.1** Lưu tài liệu, phiên bản, hash, đường dẫn, khóa áp dụng, ngày hiệu lực, ngày hết hạn và quyền nhóm. Ràng buộc định danh phiên bản và xung đột ngày theo phạm vi.
- [ ] **P2-D.2** Xác định `version_id` đủ điều kiện theo ngày Việt Nam, quyền, trạng thái công bố và khóa. Kiểm tra bản tương lai, bản cũ nạp muộn, hết hạn và phạm vi chung.
- [ ] **P2-D.3** Sửa metadata và nhóm đọc, gỡ và khôi phục bằng trạng thái. Kiểm tra dữ liệu khi khôi phục và ghi sự kiện quản trị.

### P2-E · Tác vụ nạp và API quản trị

- [ ] **P2-E.1** Nhận multipart, lưu tệp vào vùng tạm, ghi tác vụ bền vững và trả `202` cùng `job_id`. Xử lý bản trùng và xung đột theo hợp đồng.
- [ ] **P2-E.2** Chạy một luồng nạp kiểm tra việc duyệt nguồn, xử lý parser và hai chỉ mục, rồi công bố nhất quán với PostgreSQL. Trả trạng thái và mã lỗi qua endpoint theo dõi.
- [ ] **P2-E.3** Phục hồi tác vụ dở với cùng `job_id` khi khởi động lại. Ghép danh sách, lịch sử, sửa, gỡ và khôi phục của P2-D vào API quản trị. Kiểm tra công bố lỗi giữ bản đang phục vụ.

### P2-F · Xem tệp có quyền

- [ ] **P2-F.1** Nối cookie phiên với kiểm tra quyền, đường dẫn chuẩn hóa và phiên bản đã duyệt trước mount `/uploads/`.
- [ ] **P2-F.2** Phục vụ PDF hoặc TXT để mở trực tiếp. Kiểm tra `GET`, `HEAD` và request theo khoảng byte đi qua cùng điều kiện quyền.
- [ ] **P2-F.3** Kiểm thử tài khoản khác nhóm, thiếu phiên, phiên bị thu hồi, tài liệu hết hiệu lực hoặc đã gỡ và truy cập tệp chưa duyệt. Xác nhận tài liệu khôi phục dùng lại đường dẫn đã có.

### P2-G · Giao diện quản trị tài liệu

- [ ] **P2-G.1** Làm danh sách tài liệu và lịch sử phiên bản, thể hiện phạm vi khóa và hiệu lực.
- [ ] **P2-G.2** Làm form nạp và theo dõi `job_id` tới khi sẵn sàng hoặc lỗi. Hiển thị kết quả nạp trùng và xung đột.
- [ ] **P2-G.3** Làm sửa metadata, đổi nhóm đọc, gỡ và khôi phục. Kiểm tra cách trình duyệt mở tệp được cấp quyền qua liên kết do API trả.

## Tiêu chí nghiệm thu

Admin nạp và theo dõi tài liệu thật hoặc tệp thử đã duyệt. Tác vụ lỗi hay gián đoạn chưa thể công bố bản mới. Bản đang phục vụ còn dùng được, chỉ mục không tạo trùng và quyền mở tệp nhất quán với truy xuất. Gỡ và khôi phục không yêu cầu nạp lại.

## Kiểm tra

- `zsh scripts/verify.sh documents`
- `git diff --check`
- Trên kho kiểm thử, ngắt backend trong lúc nạp, kiểm tra cùng `job_id`, số chunk và vector sau phục hồi và phiên bản xuất hiện khi đổi ngày hiệu lực. Ghi mẫu bảng biểu, trạng thái và ca quyền tệp vào [nhật ký kế hoạch](SUMMARY.md#tiến-độ).

## Chạy lại và phục hồi

Dùng định danh ổn định cho từng phiên bản và chunk. Khi một bước ghi thất bại, giữ bản chưa công bố và thử lại trên cùng tác vụ. Dùng snapshot hoặc kho kiểm thử riêng khi kiểm tra lỗi lưu trữ và migration.

## Điều kiện hoàn tất

API và giao diện nạp đã ghép, kiểm thử phân quyền file và khởi động lại đã đạt. P3 nhận được interface lấy phiên bản đủ quyền, tìm Dense, BM25 và đọc nguồn từ PostgreSQL.
