"""Hàm dùng chung cho test tài liệu."""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any

from tests.documents.conftest import DocsApp

TODAY = date.today()


def make_group(app: DocsApp, name: str = "Quy chế", *, context_enabled: bool = True) -> str:
    response = app.client.post(
        "/document-groups",
        json={"name": name, "context_enabled": context_enabled},
        headers=app.headers,
    )
    assert response.status_code == 201, response.text
    return str(response.json()["group_id"])


def upload(
    app: DocsApp,
    *,
    group_id: str,
    doc_id: str = "quy-che-dao-tao",
    version: str = "v1",
    content: bytes = b"Doan mot.\n\nDoan hai.",
    filename: str = "quy-che.txt",
    access_role: str = "student",
    cohorts: list[str] | None = None,
    effective_date: date | None = None,
    expires_on: date | None = None,
    **extra: str,
) -> Any:
    data: dict[str, Any] = {
        "doc_id": doc_id,
        "version": version,
        "title": "Quy chế đào tạo",
        "issuer": "Phòng Đào tạo",
        "group_id": group_id,
        "access_role": access_role,
        "context_enabled": "true",
        "cohorts": json.dumps(cohorts or []),
        "effective_date": (effective_date or TODAY - timedelta(days=1)).isoformat(),
    }
    if expires_on is not None:
        data["expires_on"] = expires_on.isoformat()
    data.update(extra)
    return app.client.post(
        "/documents",
        data=data,
        files={"file": (filename, content, "text/plain")},
        headers=app.headers,
    )


def drain(app: DocsApp) -> int:
    done = 0
    while app.worker.run_once():
        done += 1
    return done
