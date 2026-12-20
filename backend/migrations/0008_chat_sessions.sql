-- Lịch sử hỏi đáp theo tài khoản và bộ đếm quota ngày (P3-G). Phụ thuộc
-- 0001_accounts, khóa ngoại chỉ trỏ tới accounts.
--
-- chat_messages.seq giữ thứ tự chèn ổn định khi hai tin nhắn cùng created_at.
-- Câu hỏi trong content đã lọc dữ liệu cá nhân trước khi ghi. Phiên bị dọn khi
-- tin nhắn cuối quá hạn lưu (updated_at), tin nhắn đi theo bằng ON DELETE CASCADE.
-- chat_daily_usage đếm lượt hỏi theo tài khoản và ngày Việt Nam để áp quota;
-- admin_stats_daily là bộ đếm toàn cục nên không dùng được cho việc này.

CREATE TABLE chat_sessions (
    session_id text PRIMARY KEY,
    user_id text NOT NULL REFERENCES accounts (user_id) ON UPDATE CASCADE ON DELETE CASCADE,
    title text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX chat_sessions_user_updated_idx ON chat_sessions (user_id, updated_at DESC);
CREATE INDEX chat_sessions_updated_idx ON chat_sessions (updated_at);

CREATE TABLE chat_messages (
    message_id text PRIMARY KEY,
    session_id text NOT NULL REFERENCES chat_sessions (session_id) ON DELETE CASCADE,
    seq bigint GENERATED ALWAYS AS IDENTITY,
    role text NOT NULL,
    status text,
    content text NOT NULL,
    answer_id text UNIQUE,
    citations jsonb,
    model text,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT chat_messages_role_check CHECK (role IN ('user', 'assistant')),
    CONSTRAINT chat_messages_status_check
        CHECK (status IS NULL OR status IN ('answered', 'refused', 'clarification_required')),
    CONSTRAINT chat_messages_shape_check CHECK (
        (role = 'user' AND status IS NULL AND answer_id IS NULL AND citations IS NULL)
        OR (role = 'assistant' AND status IS NOT NULL
            AND ((status = 'answered') = (answer_id IS NOT NULL)))
    )
);

CREATE INDEX chat_messages_session_idx ON chat_messages (session_id, seq);

CREATE TABLE chat_daily_usage (
    user_id text NOT NULL REFERENCES accounts (user_id) ON UPDATE CASCADE ON DELETE CASCADE,
    usage_date date NOT NULL,
    request_count integer NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, usage_date)
);
