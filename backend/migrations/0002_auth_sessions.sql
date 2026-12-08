-- Phiên đăng nhập. Liên kết accounts.user_id (text) do P1-A sở hữu.
-- Chỉ lưu SHA-256 của token phiên dạng opaque, không lưu token thô hay giá
-- trị cookie uploads_session. JWT chứa session_id để tra phiên và thu hồi.

CREATE TABLE IF NOT EXISTS auth_sessions (
    session_id text PRIMARY KEY,
    user_id text NOT NULL REFERENCES accounts (user_id) ON UPDATE CASCADE ON DELETE CASCADE,
    token_hash text NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    user_agent text
);

CREATE INDEX IF NOT EXISTS auth_sessions_user_id_idx
    ON auth_sessions (user_id)
    WHERE revoked_at IS NULL;

CREATE INDEX IF NOT EXISTS auth_sessions_expires_at_idx
    ON auth_sessions (expires_at);
