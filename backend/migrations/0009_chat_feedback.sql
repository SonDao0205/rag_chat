-- Đánh giá câu trả lời (P3-G.3). Phụ thuộc 0001_accounts.
--
-- Mỗi answer_id có tối đa một đánh giá của chủ tài khoản, ghi lại là cập nhật.
-- Không khóa ngoại tới chat_messages để đánh giá còn sau khi lịch sử phiên bị dọn.
-- reason đã lọc dữ liệu cá nhân. sources chỉ chứa định danh nguồn
-- (chunk_id, doc_id, version), không chứa nội dung câu hỏi, prompt hay khóa API.

CREATE TABLE chat_feedback (
    answer_id text PRIMARY KEY,
    user_id text NOT NULL REFERENCES accounts (user_id) ON UPDATE CASCADE ON DELETE CASCADE,
    rating text NOT NULL,
    reason text,
    sources jsonb NOT NULL DEFAULT '[]'::jsonb,
    model text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT chat_feedback_rating_check CHECK (rating IN ('helpful', 'not_helpful'))
);

CREATE INDEX chat_feedback_user_idx ON chat_feedback (user_id);
