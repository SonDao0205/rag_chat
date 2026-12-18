-- Tài liệu, phiên bản và chunk (P2-D.1). Phụ thuộc 0004_document_groups.
--
-- documents giữ nhóm, quyền (access_role là role thấp nhất được dùng tài liệu)
-- và cờ context. document_versions giữ metadata hiển thị, khóa áp dụng
-- (cohorts rỗng nghĩa là áp dụng chung), ngày hiệu lực và hash tệp.
-- publish_status: pending (chưa nạp xong hoặc lỗi) hoặc published.
-- file_path là đường dẫn tương đối trong uploads/, do backend tự tạo.

CREATE TABLE documents (
    doc_id text PRIMARY KEY,
    group_id text NOT NULL REFERENCES document_groups (group_id) ON DELETE RESTRICT,
    access_role text NOT NULL,
    context_enabled boolean NOT NULL DEFAULT true,
    format text NOT NULL,
    created_by text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT documents_access_role_check CHECK (access_role IN ('student', 'lecturer', 'admin')),
    CONSTRAINT documents_format_check CHECK (format IN ('pdf', 'docx', 'txt'))
);

CREATE INDEX documents_group_idx ON documents (group_id);

CREATE TABLE document_versions (
    version_id text PRIMARY KEY,
    doc_id text NOT NULL REFERENCES documents (doc_id) ON DELETE CASCADE,
    version text NOT NULL,
    title text NOT NULL,
    issuer text NOT NULL DEFAULT '',
    source_note text,
    cohorts text[] NOT NULL DEFAULT '{}',
    effective_date date NOT NULL,
    expires_on date,
    publish_status text NOT NULL DEFAULT 'pending',
    file_hash text NOT NULL,
    file_path text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT document_versions_doc_version_key UNIQUE (doc_id, version),
    CONSTRAINT document_versions_status_check CHECK (publish_status IN ('pending', 'published')),
    CONSTRAINT document_versions_expiry_check
        CHECK (expires_on IS NULL OR expires_on > effective_date),
    CONSTRAINT document_versions_hash_check CHECK (file_hash LIKE 'sha256:%')
);

-- Hai bản chung của cùng tài liệu không được bắt đầu cùng ngày. Giao nhau theo
-- khóa cụ thể được kiểm bằng service dưới khóa advisory theo doc_id.
CREATE UNIQUE INDEX document_versions_general_date_key
    ON document_versions (doc_id, effective_date) WHERE cardinality(cohorts) = 0;
CREATE INDEX document_versions_status_idx ON document_versions (publish_status);

CREATE TABLE document_chunks (
    chunk_id text PRIMARY KEY,
    version_id text NOT NULL REFERENCES document_versions (version_id) ON DELETE CASCADE,
    chunk_index integer NOT NULL,
    text text NOT NULL,
    page integer,
    section text,
    paragraph integer,
    token_count integer NOT NULL DEFAULT 0,
    "table" jsonb,
    CONSTRAINT document_chunks_version_index_key UNIQUE (version_id, chunk_index)
);
