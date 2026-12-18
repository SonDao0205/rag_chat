-- Nhóm tài liệu (P2-D.4). context_enabled là công tắc chung của nhóm: tài
-- liệu chỉ làm context khi nhóm bật, tài liệu bật, role đủ và bản còn hiệu lực.
-- Tên nhóm duy nhất không phân biệt hoa thường.

CREATE TABLE document_groups (
    group_id text PRIMARY KEY,
    name text NOT NULL,
    context_enabled boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT document_groups_name_check CHECK (btrim(name) <> '' AND char_length(name) <= 100)
);

CREATE UNIQUE INDEX document_groups_name_key ON document_groups (lower(name));
