"""Truy vấn PostgreSQL của danh mục tài liệu (nhóm, tài liệu, phiên bản, chunk).

Repository chỉ nhận kết nối và không tự quản lý giao dịch; service mở
giao dịch quanh các lời gọi. Mọi tham số truyền qua placeholder.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Any
from uuid import uuid4

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.core.db import DbConnection
from app.documents.catalog.models import (
    ChunkRecord,
    DocumentRecord,
    GroupRecord,
    VersionRecord,
)

# Vị trí hàng chờ: processing luôn là 1; queued là số tác vụ chưa xong có
# requested_at nhỏ hơn cộng 1 (hòa thì theo job_id); ready/failed là NULL.
QUEUE_POSITION_SQL = """
    CASE j.status
        WHEN 'processing' THEN 1
        WHEN 'queued' THEN 1 + (
            SELECT count(*) FROM ingestion_jobs o
            WHERE o.status IN ('queued', 'processing')
              AND (o.requested_at, o.job_id) < (j.requested_at, j.job_id)
        )
        ELSE NULL
    END
"""

_GROUP_SELECT = """
    SELECT g.group_id, g.name, g.context_enabled, g.created_at, g.updated_at,
           count(d.doc_id) AS document_count,
           count(d.doc_id) FILTER (
               WHERE d.context_enabled AND g.context_enabled
           ) AS context_document_count
    FROM document_groups g
    LEFT JOIN documents d ON d.group_id = g.group_id
"""

_VERSION_SELECT = """
    SELECT v.version_id, v.doc_id, v.version, v.title, v.issuer, v.cohorts,
           v.effective_date, v.expires_on, v.publish_status, v.file_hash,
           v.file_path, v.source_note, v.created_at, v.updated_at,
           j.job_id, d.access_role, d.context_enabled,
           g.context_enabled AS group_context_enabled, d.group_id
    FROM document_versions v
    JOIN documents d ON d.doc_id = v.doc_id
    JOIN document_groups g ON g.group_id = d.group_id
    LEFT JOIN ingestion_jobs j ON j.version_id = v.version_id
"""


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


def _group(row: dict[str, Any]) -> GroupRecord:
    return GroupRecord(
        group_id=row["group_id"],
        name=row["name"],
        context_enabled=row["context_enabled"],
        document_count=row["document_count"],
        context_document_count=row["context_document_count"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _version(row: dict[str, Any]) -> VersionRecord:
    return VersionRecord(
        version_id=row["version_id"],
        doc_id=row["doc_id"],
        version=row["version"],
        title=row["title"],
        issuer=row["issuer"],
        cohorts=tuple(row["cohorts"]),
        effective_date=row["effective_date"],
        expires_on=row["expires_on"],
        publish_status=row["publish_status"],
        file_hash=row["file_hash"],
        file_path=row["file_path"],
        source_note=row["source_note"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        job_id=row["job_id"],
        access_role=row["access_role"],
        context_enabled=row["context_enabled"],
        group_context_enabled=row["group_context_enabled"],
        group_id=row["group_id"],
    )


class GroupRepository:
    def __init__(self, connection: DbConnection) -> None:
        self._connection = connection

    def list_groups(self) -> list[GroupRecord]:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(_GROUP_SELECT + " GROUP BY g.group_id ORDER BY g.created_at, g.group_id")
            return [_group(row) for row in cursor.fetchall()]

    def find(self, group_id: str, *, lock: bool = False) -> GroupRecord | None:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            if lock:
                cursor.execute(
                    "SELECT group_id FROM document_groups WHERE group_id = %s FOR UPDATE",
                    (group_id,),
                )
                if cursor.fetchone() is None:
                    return None
            cursor.execute(
                _GROUP_SELECT + " WHERE g.group_id = %s GROUP BY g.group_id", (group_id,)
            )
            row = cursor.fetchone()
        return None if row is None else _group(row)

    def name_taken(self, name: str, *, exclude_group_id: str | None = None) -> bool:
        row = self._connection.execute(
            "SELECT 1 FROM document_groups WHERE lower(name) = lower(%s)"
            " AND (%s::text IS NULL OR group_id <> %s)",
            (name, exclude_group_id, exclude_group_id),
        ).fetchone()
        return row is not None

    def insert(self, name: str, context_enabled: bool) -> str:
        group_id = new_id("grp")
        self._connection.execute(
            "INSERT INTO document_groups (group_id, name, context_enabled) VALUES (%s, %s, %s)",
            (group_id, name, context_enabled),
        )
        return group_id

    def update(self, group_id: str, name: str, context_enabled: bool) -> None:
        self._connection.execute(
            "UPDATE document_groups SET name = %s, context_enabled = %s, updated_at = now()"
            " WHERE group_id = %s",
            (name, context_enabled, group_id),
        )

    def count_documents(self, group_id: str) -> int:
        row = self._connection.execute(
            "SELECT count(*) FROM documents WHERE group_id = %s", (group_id,)
        ).fetchone()
        return int(row[0]) if row else 0

    def delete(self, group_id: str) -> None:
        self._connection.execute("DELETE FROM document_groups WHERE group_id = %s", (group_id,))


class CatalogRepository:
    """Tài liệu, phiên bản, chunk, nhật ký quản trị và danh sách dọn dở."""

    def __init__(self, connection: DbConnection) -> None:
        self._connection = connection

    # ---- khóa -------------------------------------------------------------

    def lock_document(self, doc_id: str) -> None:
        """Khóa advisory theo doc_id đến hết giao dịch, tuần tự hóa nạp, sửa và xóa."""
        self._connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (doc_id,))

    # ---- tài liệu ---------------------------------------------------------

    def find_document(self, doc_id: str) -> DocumentRecord | None:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(_DOCUMENT_SELECT + " WHERE d.doc_id = %s", (doc_id,))
            row = cursor.fetchone()
        return None if row is None else _document(row)

    def list_documents(self) -> list[DocumentRecord]:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(_DOCUMENT_SELECT + " ORDER BY d.created_at DESC, d.doc_id")
            return [_document(row) for row in cursor.fetchall()]

    def insert_document(
        self,
        *,
        doc_id: str,
        group_id: str,
        access_role: str,
        context_enabled: bool,
        doc_format: str,
        created_by: str | None,
    ) -> None:
        self._connection.execute(
            """
            INSERT INTO documents
                (doc_id, group_id, access_role, context_enabled, format, created_by)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (doc_id, group_id, access_role, context_enabled, doc_format, created_by),
        )

    def set_document_format(self, doc_id: str, doc_format: str) -> None:
        self._connection.execute(
            "UPDATE documents SET format = %s WHERE doc_id = %s", (doc_format, doc_id)
        )

    def update_document(
        self, doc_id: str, *, group_id: str, access_role: str, context_enabled: bool
    ) -> None:
        self._connection.execute(
            """
            UPDATE documents
            SET group_id = %s, access_role = %s, context_enabled = %s, updated_at = now()
            WHERE doc_id = %s
            """,
            (group_id, access_role, context_enabled, doc_id),
        )

    def has_active_job(self, doc_id: str) -> bool:
        row = self._connection.execute(
            """
            SELECT 1 FROM ingestion_jobs j
            JOIN document_versions v ON v.version_id = j.version_id
            WHERE v.doc_id = %s AND j.status IN ('queued', 'processing')
            LIMIT 1
            """,
            (doc_id,),
        ).fetchone()
        return row is not None

    def delete_document(self, doc_id: str) -> tuple[list[str], list[str]]:
        """Xóa tài liệu và ghi danh sách dọn. Trả (version_ids, file_paths)."""
        with self._connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT v.version_id, v.file_path, j.temp_path
                FROM document_versions v
                LEFT JOIN ingestion_jobs j ON j.version_id = v.version_id
                WHERE v.doc_id = %s
                ORDER BY v.version_id
                """,
                (doc_id,),
            )
            rows = cursor.fetchall()
            version_ids = [str(row[0]) for row in rows]
            files = sorted({str(row[1]) for row in rows if row[1]})
            # Tệp tạm còn lại của tác vụ lỗi, tên tương đối trong temp_dir, gắn tiền tố tmp:.
            temps = sorted({f"tmp:{row[2]}" for row in rows if row[2]})
            cursor.execute(
                "INSERT INTO document_cleanup (doc_id, version_ids, file_paths)"
                " VALUES (%s, %s, %s)",
                (doc_id, version_ids, files + temps),
            )
            cursor.execute("DELETE FROM documents WHERE doc_id = %s", (doc_id,))
        return version_ids, files

    def latest_jobs(self) -> dict[str, dict[str, object]]:
        """Tác vụ mới nhất của mỗi tài liệu kèm queue_position."""
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                f"""
                SELECT DISTINCT ON (v.doc_id)
                    v.doc_id, j.job_id, j.status, {QUEUE_POSITION_SQL} AS queue_position
                FROM ingestion_jobs j
                JOIN document_versions v ON v.version_id = j.version_id
                ORDER BY v.doc_id, j.requested_at DESC, j.job_id DESC
                """
            )
            return {
                row["doc_id"]: {
                    "job_id": row["job_id"],
                    "status": row["status"],
                    "queue_position": row["queue_position"],
                }
                for row in cursor.fetchall()
            }

    # ---- phiên bản --------------------------------------------------------

    def find_version(self, doc_id: str, version: str) -> VersionRecord | None:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                _VERSION_SELECT + " WHERE v.doc_id = %s AND v.version = %s", (doc_id, version)
            )
            row = cursor.fetchone()
        return None if row is None else _version(row)

    def find_version_by_id(self, version_id: str) -> VersionRecord | None:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(_VERSION_SELECT + " WHERE v.version_id = %s", (version_id,))
            row = cursor.fetchone()
        return None if row is None else _version(row)

    def find_version_by_file_path(self, file_path: str) -> VersionRecord | None:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(_VERSION_SELECT + " WHERE v.file_path = %s", (file_path,))
            row = cursor.fetchone()
        return None if row is None else _version(row)

    def list_versions(self, doc_id: str | None = None) -> list[VersionRecord]:
        sql = _VERSION_SELECT
        params: tuple[object, ...] = ()
        if doc_id is not None:
            sql += " WHERE v.doc_id = %s"
            params = (doc_id,)
        sql += " ORDER BY v.doc_id, v.effective_date DESC, v.created_at DESC, v.version_id"
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(sql, params)
            return [_version(row) for row in cursor.fetchall()]

    def list_published_versions(self) -> list[VersionRecord]:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                _VERSION_SELECT + " WHERE v.publish_status = 'published'"
                " ORDER BY v.doc_id, v.effective_date, v.version_id"
            )
            return [_version(row) for row in cursor.fetchall()]

    def date_conflict(
        self,
        doc_id: str,
        effective_date: date,
        cohorts: Sequence[str],
        *,
        exclude_version_id: str | None = None,
    ) -> bool:
        """Có bản khác cùng ngày bắt đầu và khóa giao nhau (hoặc cùng là chung) không."""
        row = self._connection.execute(
            """
            SELECT 1 FROM document_versions
            WHERE doc_id = %s AND effective_date = %s
              AND (%s::text IS NULL OR version_id <> %s)
              AND (cohorts && %s::text[]
                   OR (cardinality(%s::text[]) = 0 AND cardinality(cohorts) = 0))
            LIMIT 1
            """,
            (
                doc_id,
                effective_date,
                exclude_version_id,
                exclude_version_id,
                list(cohorts),
                list(cohorts),
            ),
        ).fetchone()
        return row is not None

    def insert_version(
        self,
        *,
        version_id: str,
        doc_id: str,
        version: str,
        title: str,
        issuer: str,
        source_note: str | None,
        cohorts: Sequence[str],
        effective_date: date,
        expires_on: date | None,
        file_hash: str,
    ) -> None:
        self._connection.execute(
            """
            INSERT INTO document_versions
                (version_id, doc_id, version, title, issuer, source_note, cohorts,
                 effective_date, expires_on, file_hash)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                version_id,
                doc_id,
                version,
                title,
                issuer,
                source_note,
                list(cohorts),
                effective_date,
                expires_on,
                file_hash,
            ),
        )

    def replace_unpublished_version(
        self,
        version_id: str,
        *,
        title: str,
        issuer: str,
        source_note: str | None,
        cohorts: Sequence[str],
        effective_date: date,
        expires_on: date | None,
        file_hash: str,
    ) -> None:
        """Ghi lại metadata và hash của bản chưa công bố (nạp lại sau khi lỗi)."""
        self._connection.execute(
            """
            UPDATE document_versions
            SET title = %s, issuer = %s, source_note = %s, cohorts = %s,
                effective_date = %s, expires_on = %s, file_hash = %s, updated_at = now()
            WHERE version_id = %s AND publish_status = 'pending'
            """,
            (
                title,
                issuer,
                source_note,
                list(cohorts),
                effective_date,
                expires_on,
                file_hash,
                version_id,
            ),
        )

    def update_version(
        self,
        version_id: str,
        *,
        title: str,
        cohorts: Sequence[str],
        effective_date: date,
        expires_on: date | None,
    ) -> None:
        self._connection.execute(
            """
            UPDATE document_versions
            SET title = %s, cohorts = %s, effective_date = %s, expires_on = %s,
                updated_at = now()
            WHERE version_id = %s
            """,
            (title, list(cohorts), effective_date, expires_on, version_id),
        )

    # ---- chunk ------------------------------------------------------------

    def replace_chunks(self, version_id: str, chunks: Sequence[dict[str, Any]]) -> None:
        """Ghi lại toàn bộ chunk của một phiên bản theo chunk_id ổn định."""
        with self._connection.cursor() as cursor:
            cursor.execute("DELETE FROM document_chunks WHERE version_id = %s", (version_id,))
            for chunk in chunks:
                cursor.execute(
                    """
                    INSERT INTO document_chunks
                        (chunk_id, version_id, chunk_index, text, page, section,
                         paragraph, token_count, "table")
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        chunk["chunk_id"],
                        version_id,
                        chunk["chunk_index"],
                        chunk["text"],
                        chunk.get("page"),
                        chunk.get("section"),
                        chunk.get("paragraph"),
                        chunk.get("token_count", 0),
                        None if chunk.get("table") is None else Jsonb(chunk["table"]),
                    ),
                )

    def delete_chunks(self, version_id: str) -> None:
        self._connection.execute("DELETE FROM document_chunks WHERE version_id = %s", (version_id,))

    def count_chunks(self, version_id: str) -> int:
        row = self._connection.execute(
            "SELECT count(*) FROM document_chunks WHERE version_id = %s", (version_id,)
        ).fetchone()
        return int(row[0]) if row else 0

    def read_chunks(self, version_ids: Sequence[str]) -> list[ChunkRecord]:
        """Đọc chunk của các phiên bản, kèm cờ quyền và hiệu lực của hợp đồng chunk."""
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT c.chunk_id, c.version_id, v.doc_id, v.version, c.chunk_index, c.text,
                       c.page, c.section, c.paragraph, c.token_count, c."table",
                       d.group_id, g.context_enabled AS group_context_enabled,
                       d.context_enabled AS doc_context_enabled, d.access_role,
                       v.cohorts, v.effective_date, v.expires_on
                FROM document_chunks c
                JOIN document_versions v ON v.version_id = c.version_id
                JOIN documents d ON d.doc_id = v.doc_id
                JOIN document_groups g ON g.group_id = d.group_id
                WHERE c.version_id = ANY(%s::text[])
                ORDER BY c.version_id, c.chunk_index
                """,
                (list(version_ids),),
            )
            return [
                ChunkRecord(
                    chunk_id=row["chunk_id"],
                    version_id=row["version_id"],
                    doc_id=row["doc_id"],
                    version=row["version"],
                    chunk_index=row["chunk_index"],
                    text=row["text"],
                    page=row["page"],
                    section=row["section"],
                    paragraph=row["paragraph"],
                    token_count=row["token_count"],
                    table=row["table"],
                    group_id=row["group_id"],
                    group_context_enabled=row["group_context_enabled"],
                    doc_context_enabled=row["doc_context_enabled"],
                    access_role=row["access_role"],
                    cohorts=tuple(row["cohorts"]),
                    effective_date=row["effective_date"],
                    expires_on=row["expires_on"],
                )
                for row in cursor.fetchall()
            ]

    # ---- nhật ký quản trị -------------------------------------------------

    def write_audit(
        self,
        *,
        actor_user_id: str | None,
        action: str,
        request_id: str | None,
        detail: dict[str, object],
    ) -> None:
        self._connection.execute(
            """
            INSERT INTO admin_audit_log (actor_user_id, action, result, request_id, detail)
            VALUES (%s, %s, 'success', %s, %s)
            """,
            (actor_user_id, action, request_id, Jsonb(detail)),
        )

    # ---- dọn dở -----------------------------------------------------------

    def pending_cleanup(self) -> list[tuple[int, list[str], list[str]]]:
        rows = self._connection.execute(
            "SELECT cleanup_id, version_ids, file_paths FROM document_cleanup ORDER BY cleanup_id"
        ).fetchall()
        return [(int(row[0]), list(row[1]), list(row[2])) for row in rows]

    def finish_cleanup(self, cleanup_id: int) -> None:
        self._connection.execute(
            "DELETE FROM document_cleanup WHERE cleanup_id = %s", (cleanup_id,)
        )


_DOCUMENT_SELECT = """
    SELECT d.doc_id, d.group_id, g.name AS group_name,
           g.context_enabled AS group_context_enabled, d.access_role,
           d.context_enabled, d.format, d.updated_at,
           rep.title, rep.issuer
    FROM documents d
    JOIN document_groups g ON g.group_id = d.group_id
    LEFT JOIN LATERAL (
        SELECT v.title, v.issuer FROM document_versions v
        WHERE v.doc_id = d.doc_id
        ORDER BY (v.publish_status = 'published') DESC,
                 v.effective_date DESC, v.created_at DESC
        LIMIT 1
    ) rep ON true
"""


def _document(row: dict[str, Any]) -> DocumentRecord:
    return DocumentRecord(
        doc_id=row["doc_id"],
        title=row["title"] or "",
        issuer=row["issuer"] or "",
        group_id=row["group_id"],
        group_name=row["group_name"],
        group_context_enabled=row["group_context_enabled"],
        access_role=row["access_role"],
        context_enabled=row["context_enabled"],
        format=row["format"],
        updated_at=row["updated_at"],
    )
