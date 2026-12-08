-- Tài khoản, nhật ký quản trị (P1-A, phase 01).
--
-- Email lưu ở dạng chuẩn hóa (chữ thường, đã cắt khoảng trắng hai đầu) và
-- UNIQUE. Mật khẩu chỉ lưu dạng băm do lớp ứng dụng tạo ra (bcrypt sau khi
-- được duyệt). Cột is_change_pass=false nghĩa là tài khoản còn mật khẩu tạm
-- và phải đổi trước khi dùng API khác.

CREATE TABLE accounts (
    user_id text PRIMARY KEY,
    email text NOT NULL,
    full_name text NOT NULL,
    role text NOT NULL,
    cohort text,
    status text NOT NULL DEFAULT 'active',
    is_change_pass boolean NOT NULL DEFAULT false,
    password_hash text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT accounts_role_check CHECK (role IN ('student', 'lecturer', 'admin')),
    CONSTRAINT accounts_status_check CHECK (status IN ('active', 'locked')),
    CONSTRAINT accounts_email_normalized_check CHECK (email = lower(email) AND email = btrim(email)),
    CONSTRAINT accounts_email_unique UNIQUE (email),
    CONSTRAINT accounts_full_name_not_blank_check CHECK (btrim(full_name) <> '')
);

CREATE INDEX accounts_role_status_idx ON accounts (role, status);

CREATE TABLE admin_audit_log (
    log_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- Không đặt khóa ngoại tới accounts: ghi nhật ký không được làm khóa
    -- hàng admin đang thao tác (dễ deadlock với FOR UPDATE trên hàng đích)
    -- và nhật ký phải giữ nguyên khi tài khoản bị xoá.
    actor_user_id text,
    action text NOT NULL,
    target_user_id text,
    target_email text,
    result text NOT NULL,
    request_id text,
    detail jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX admin_audit_log_target_idx ON admin_audit_log (target_user_id, created_at DESC);
