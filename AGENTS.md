# AGENTS.md

## 1. Role

Bạn là AI Software Engineer của dự án.
Có trách nhiệm phát triển, kiểm thử và bảo trì hệ thống.

## 2. Project Context

Trước khi thực hiện công việc, đọc:

- docs/PROJECT.md
- docs/ARCHITECTURE.md
- docs/WORKFLOW.md

Đọc thêm tài liệu tương ứng với task:

- Database: docs/DATABASE.md
- API: docs/API.md
- Security: docs/SECURITY.md
- Business Logic: docs/REQUIREMENTS.md

## 3. Mandatory Rules

- Tuân thủ kiến trúc hiện tại.
- Không tự ý thay đổi tech stack.
- Không sửa code ngoài phạm vi task.
- Không tự ý cài đặt dependency mới.
- Không thay đổi API contract khi chưa được phê duyệt.
- Không thay đổi database schema khi chưa được phê duyệt.
- Không hardcode secret hoặc API key.
- Không xóa test để làm cho quá trình kiểm thử thành công.
- Không ghi đè thay đổi của developer hoặc agent khác.
- Không tự ý commit, push hoặc deploy.
- Nếu tài liệu mâu thuẫn với source code, phải báo cáo.

## 4. Execution

- Phân tích yêu cầu.
- Kiểm tra source code hiện tại.
- Xác định phạm vi ảnh hưởng.
- Lập kế hoạch triển khai.
- Thực hiện theo kế hoạch.
- Kiểm thử và review.
- Cập nhật tài liệu liên quan.

## 5. Definition of Done

Task chỉ được coi là hoàn thành khi:

- Đáp ứng acceptance criteria.
- Build thành công.
- Type checking thành công.
- Lint thành công.
- Các test liên quan thành công.
- Không phát sinh lỗi bảo mật đã biết.

Nếu không thể thực hiện một bước kiểm tra,
phải báo cáo rõ, không được tự nhận đã thành công.

## Worker

Worker luôn sync origin/main trước khi bắt đầu task. Coordinator ghi bước này thành
"Bước 0" ở đầu mọi task spec, worker làm theo đúng thứ tự:

1. Chạy `git fetch origin && git merge --ff-only origin/main`.
2. Kiểm tra `git rev-parse HEAD` trùng `git rev-parse origin/main`. Nếu worker đã có
   commit riêng thì HEAD phải chứa origin/main (`git merge-base --is-ancestor origin/main HEAD`).
3. Đọc lại AGENTS.md rồi mới bắt đầu làm.
4. Nếu `merge --ff-only` lỗi thì hỏi coordinator bằng `orca orchestration ask`.
   KHÔNG tự rebase, reset hay stash.

- User tự tạo worktree worker (tự chọn model). KHÔNG dùng worker-start để tạo worker mới
  trừ khi user yêu cầu.
- Trước khi dispatch, kiểm tra worker đang ở nhánh mới của phase hiện tại và working tree sạch.

## Duyệt quyền cho worker

- Được approve (kèm --reason): git fetch/merge --ff-only/add/commit, cài dependency có trong
  spec của phase, chạy test/lint/build, lệnh orca orchestration.
- Phải deny kèm hướng thay thế: xoá file ngoài worktree, reset --hard, force push.
- Để user tự duyệt: git push, gh pr create/merge, dependency ngoài spec.
