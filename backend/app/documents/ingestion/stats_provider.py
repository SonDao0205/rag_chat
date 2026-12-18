"""Bộ đọc số liệu tài liệu cho GET /admin/stats (P2-E.4)."""

from __future__ import annotations

from app.core.db import DbConnection
from app.stats.documents import DocumentCounts


class SqlDocumentStatsProvider:
    """Đếm trực tiếp từ PostgreSQL, thỏa DocumentStatsProvider.

    total: tài liệu; indexed: tài liệu có ít nhất một bản đã công bố;
    chunks: chunk của các bản đã công bố; context_documents: tài liệu bật
    context trong nhóm bật; context_groups: nhóm bật context.
    """

    def read_counts(self, connection: DbConnection) -> DocumentCounts:
        row = connection.execute(
            """
            SELECT
                (SELECT count(*) FROM documents),
                (SELECT count(DISTINCT v.doc_id) FROM document_versions v
                 WHERE v.publish_status = 'published'),
                (SELECT count(*) FROM document_chunks c
                 JOIN document_versions v ON v.version_id = c.version_id
                 WHERE v.publish_status = 'published'),
                (SELECT count(*) FROM documents d
                 JOIN document_groups g ON g.group_id = d.group_id
                 WHERE d.context_enabled AND g.context_enabled),
                (SELECT count(*) FROM document_groups WHERE context_enabled)
            """
        ).fetchone()
        formats = connection.execute(
            "SELECT format, count(*) FROM documents GROUP BY format"
        ).fetchall()
        connection.commit()
        assert row is not None
        total, indexed, chunks, context_documents, context_groups = (int(v) for v in row)
        by_format = {"pdf": 0, "docx": 0, "txt": 0}
        for name, count in formats:
            by_format[str(name)] = int(count)
        ratio = round(indexed / total, 4) if total else 0.0
        return DocumentCounts(
            total=total,
            by_format=by_format,
            chunks=chunks,
            indexed=indexed,
            indexed_ratio=ratio,
            context_documents=context_documents,
            context_groups=context_groups,
        )
