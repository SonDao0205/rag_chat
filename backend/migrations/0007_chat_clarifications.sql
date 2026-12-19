-- Mã làm rõ của hỏi đáp (P3-F). Chỉ phụ thuộc 0001_accounts.
--
-- Câu hỏi mơ hồ (thiếu khóa) được lưu cùng clarification_id để lượt sau gửi bổ sung.
-- question đã lọc thông tin cá nhân trước khi ghi. Mã dùng một lần: claim đặt
-- locked_at/locked_by một cách nguyên tử, complete đặt consumed_at, release nhả khóa
-- khi lượt bổ sung lỗi để gửi lại. Mã hết hạn sau clarification_ttl_minutes; hạn thật
-- do repository truyền vào expires_at, giá trị mặc định chỉ là chốt an toàn.

CREATE TABLE chat_clarifications (
    clarification_id text PRIMARY KEY,
    user_id text NOT NULL REFERENCES accounts (user_id) ON DELETE CASCADE,
    session_id text,
    question text NOT NULL,
    field text NOT NULL,
    expires_at timestamptz NOT NULL DEFAULT (now() + interval '30 minutes'),
    locked_at timestamptz,
    locked_by text,
    created_at timestamptz NOT NULL DEFAULT now(),
    consumed_at timestamptz,
    CONSTRAINT chat_clarifications_lock_check
        CHECK ((locked_at IS NULL) = (locked_by IS NULL))
);

CREATE INDEX chat_clarifications_user_idx ON chat_clarifications (user_id);
CREATE INDEX chat_clarifications_expires_idx ON chat_clarifications (expires_at);
