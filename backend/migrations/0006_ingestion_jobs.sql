-- Hàng chờ nạp và danh sách dọn dở (P2-E). Phụ thuộc 0005_documents.
--
-- Mỗi phiên bản có đúng một tác vụ (job_id giữ nguyên khi thử lại hay phục
-- hồi). Luồng nạp lấy tác vụ queued cũ nhất theo requested_at.
-- document_cleanup lưu tệp và version_id cần dọn sau khi xóa tài liệu, ghi
-- cùng giao dịch với việc xóa bản ghi để dọn tiếp được sau khi khởi động lại.

CREATE TABLE ingestion_jobs (
    job_id text PRIMARY KEY,
    version_id text NOT NULL UNIQUE REFERENCES document_versions (version_id) ON DELETE CASCADE,
    requested_by text,
    requested_at timestamptz NOT NULL DEFAULT now(),
    started_at timestamptz,
    finished_at timestamptz,
    status text NOT NULL DEFAULT 'queued',
    error_code text,
    error_message text,
    temp_path text,
    CONSTRAINT ingestion_jobs_status_check
        CHECK (status IN ('queued', 'processing', 'ready', 'failed'))
);

CREATE INDEX ingestion_jobs_queue_idx ON ingestion_jobs (status, requested_at, job_id);

CREATE TABLE document_cleanup (
    cleanup_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    doc_id text NOT NULL,
    version_ids text[] NOT NULL DEFAULT '{}',
    file_paths text[] NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL DEFAULT now()
);
