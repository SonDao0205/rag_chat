# Phát hiện từ kiểm thử đầu cuối (P4-C)

Chạy: `TEST_DATABASE_URL=postgresql://localhost:5432/rag_chat_test backend/.venv/bin/pytest tests/e2e -q -rs -rx`
Kết quả lần chạy cuối: 39 pass (F-1 đã sửa, hết xfail), 0 skip, 0 fail, hai lần liên tiếp, không còn schema `p4w3_*`.
Các mục F-1, D-1, D-3 đã được coordinator xử lý sau đợt chạy đầu (xem từng mục); các mục còn lại chỉ báo cáo.

## 1. Lỗi và sai lệch, nhóm theo mã chủ

### P1-x (tài khoản, xác thực)

Không phát hiện lỗi. Các ca khóa tài khoản, đặt lại mật khẩu, đổi vai trò, đăng xuất, giới hạn đăng nhập,
phân quyền 401/403 đều đúng tài liệu (xem bảng 2).

### P2-x (tài liệu)

Không có lỗi hành vi. Hai sai lệch tài liệu so với code:

**D-1 (ĐÃ SỬA TÀI LIỆU). `docs/API.md:67` nói tệp hỏng trả `422`; thực tế trả `202` rồi job `failed`.**
- Tái hiện: `POST /documents` với `hong.docx` nội dung `PK\x03\x04hong` (hoặc PDF hỏng, PDF không có lớp chữ), MIME đúng.
- Mong đợi theo bảng lỗi: HTTP 422.
- Thực tế: HTTP 202; sau khi worker chạy, `GET /documents/jobs/{id}` trả `status=failed`,
  `error={code:"invalid_input", message:"Tệp DOCX hỏng hoặc không đúng cấu trúc."}`. Chỉ tệp rỗng mới trả 422 đồng bộ.
- Dòng cuối API.md (“Lỗi tệp phát hiện sau khi nhận tác vụ có cấu trúc lỗi trong kết quả của tác vụ”) khớp code,
  nên hai câu trong cùng tài liệu mâu thuẫn nhau. Test ghim hành vi của code:
  `test_tep_hong_hoac_khong_trich_duoc_van_ban_bi_loai_va_khong_truy_xuat`. Đề nghị chủ P2 làm rõ API.md.

**D-2. Quan sát (không phải lỗi): tải lên thất bại vẫn tạo hàng `documents`.**
- Tái hiện: tải `PII_LIST` (job `failed: personal_data_detected`) rồi `GET /documents`.
- Thực tế: tài liệu xuất hiện với `current_version: null`, `latest_job.status=failed`; không có chunk, vector, tệp.
  Admin có thể dọn bằng `DELETE`. Ghi nhận để chủ P2 và frontend biết.

### P3-x (hỏi đáp)

**F-1 (ĐÃ SỬA). Quota ngày không được hoàn khi trả 503/504.** Nay `ChatOrchestrator.handle` hoàn qua `refund_daily_quota`; `test_quota_duoc_hoan_khi_tra_503` pass, test ghim hành vi cũ đã đổi thành `test_quota_van_bi_tru_khi_cau_hoi_duoc_tra_loi`. Mô tả lỗi ban đầu:
- Tái hiện: bật `validator_error` (hoặc deadline 0.5 s cùng Generator chậm), `POST /chat` hợp lệ → 503/504,
  rồi đọc `chat_daily_usage.request_count`.
- Mong đợi (`docs/CHECK.md:224,232`): hoàn quota khi trả 503 hoặc 504 → 0.
- Thực tế: 1. `backend/app/chat/throttle.py:56-57` ghi rõ “mỗi lượt được nhận tính một đơn vị, kể cả khi sau đó
  gặp lỗi dịch vụ”; `docs/WORKFLOW.md:15` trừ quota trước khi chạy pipeline và không nói hoàn.
  Hệ quả: sinh viên mất lượt khi dịch vụ mô hình lỗi. Đây là mâu thuẫn tài liệu với tài liệu và với code,
  cần chủ P3 và BA chốt. Test `test_quota_van_bi_tru_khi_503_theo_workflow_md` ghim hành vi hiện tại; khi chốt hoàn quota
  thì gỡ test đó và gỡ xfail của F-1.

**D-3 (ĐÃ SỬA). `docs/ARCHITECTURE.md:20` nói bộ đếm tần suất và quota nằm trong bộ nhớ;** `docs/DATABASE.md:34` và code dùng bảng
`chat_daily_usage` cho quota ngày (chỉ giới hạn theo phút nằm trong bộ nhớ). Test quota đọc trực tiếp bảng này.

### Quan sát khác

- `/uploads/{path}` trả 404 cho cả admin khi bản chưa hiệu lực hoặc đã hết hạn (khớp `SECURITY.md` §2, nhưng admin không
  mở lại được tệp của bản đã hết hạn qua đường này). Test ghim hành vi hiện tại.
- Lọc PII: email, CCCD, mã sinh viên, số điện thoại bị che trước khi vào prompt, lịch sử, tiêu đề phiên, nhật ký,
  `chat_feedback.reason`. Không phát hiện rò rỉ.

## 2. Trạng thái từng ca và ánh xạ yêu cầu

REQ = `docs/REQUIREMENTS.md`, SEC = `docs/SECURITY.md`.

| Ca (tệp::test) | Trạng thái | Yêu cầu |
| --- | --- | --- |
| main::admin_phai_doi_mat_khau_tam | pass | SEC §1; REQ §7 |
| main::luong_chinh_nap_hoi_dap_thong_ke | pass | REQ §1, §2, §3, §7; SEC §2 |
| accounts::chua_doi_mat_khau_tam_thi_chat_bi_chan | pass | SEC §1, §5; REQ §7 |
| accounts::khoa_tai_khoan_thu_hoi_token_va_chan_dang_nhap | pass | SEC §1, §5; REQ §7 |
| accounts::dang_xuat_thu_hoi_token_va_cookie_tep | pass | SEC §1 |
| accounts::dat_lai_mat_khau_thu_hoi_phien_va_buoc_doi_lai | pass | SEC §1, §5; REQ §7 |
| accounts::doi_vai_tro_thu_hoi_phien | pass | SEC §1; REQ §7 |
| accounts::vai_tro_khong_du_quyen_quan_tri | pass | SEC §1 (401 và 403) |
| accounts::dang_nhap_sai_bi_gioi_han_tan_suat | pass | SEC §1, §5; REQ §7 (429) |
| accounts::email_trung_va_mat_khau_yeu_bi_tu_choi | pass | SEC §1; REQ §7 |
| documents::nap_bi_ngat_giua_chung_khoi_dong_lai | pass | REQ §1, §6 |
| documents::nap_nhieu_tep_chay_tuan_tu | pass | REQ §1 |
| documents::nap_lai_cung_phien_ban_khong_tao_ban_trung | pass | REQ §1 |
| documents::xoa_vinh_vien_don_het_tep_chunk_vector | pass | REQ §1, §6, §7 (nhật ký xóa) |
| documents::khong_xoa_duoc_tai_lieu_dang_cho_nap | pass | REQ §1 (`document_busy`) |
| documents::het_han_sua_ngay_het_han | pass | REQ §1, §3; SEC §2 |
| documents::ban_chua_hieu_luc_va_ban_da_het_han | pass | REQ §1, §3; SEC §2 |
| documents::tat_context_thi_khong_truy_xuat | pass | REQ §1, §2 |
| documents::tep_vuot_30mb_413 | pass | SEC §2; REQ §7 |
| documents::sai_loai_hoac_mime_415 (5 ca) | pass | SEC §2 |
| documents::tep_hong_hoac_khong_trich_duoc_van_ban (3 ca) | pass (ghim D-1) | SEC §2; REQ §1 |
| documents::danh_sach_du_lieu_ca_nhan_bi_loai | pass | SEC §3; REQ §1 |
| documents::chi_admin_duoc_nap_va_xoa | pass | SEC §1, §2; REQ §7 |
| documents::mat_tep_nguon_khi_khoi_dong_lai | pass | REQ §6 |
| documents::ban_het_han_va_khoa_khac_khong_lot | pass | REQ §1, §2, §3 |
| chat::khong_doc_duoc_phien_hoac_phan_hoi_cua_nguoi_khac | pass | SEC §1, §5; REQ §7 |
| chat::du_lieu_ca_nhan_khong_toi_mo_hinh_lich_su_nhat_ky | pass | SEC §3, §4; REQ §2 |
| chat::vuot_gioi_han_tan_suat_chat_429 | pass | REQ §7; SEC §1 |
| chat::vuot_quota_ngay_429 | pass | REQ §7; SEC §1, §5 |
| chat::loi_validator_503 | pass | REQ §3 |
| chat::qua_han_20_giay_504 | pass | REQ §2 |
| chat::quota_duoc_hoan_khi_tra_503 | pass (F-1 đã sửa) | CHECK.md:224,232 |
| chat::quota_van_bi_tru_khi_cau_hoi_duoc_tra_loi | pass | WORKFLOW.md:15 |
