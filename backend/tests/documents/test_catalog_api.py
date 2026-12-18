"""Nhóm, tài liệu, phiên bản, xóa (P2-D) qua API thật."""

from __future__ import annotations

from datetime import timedelta

from tests.documents.conftest import DocsApp
from tests.documents.helpers import TODAY, drain, make_group, upload


def test_group_crud_and_counts(docs_app: DocsApp) -> None:
    client, headers = docs_app.client, docs_app.headers
    group_id = make_group(docs_app, "Quy chế", context_enabled=True)
    dup = client.post("/document-groups", json={"name": "quy CHẾ"}, headers=headers)
    assert dup.status_code == 409 and dup.json()["code"] == "group_exists"
    blank = client.post("/document-groups", json={"name": "  "}, headers=headers)
    assert blank.status_code == 422

    assert upload(docs_app, group_id=group_id).status_code == 202
    drain(docs_app)
    listing = client.get("/document-groups", headers=headers).json()
    group = listing["items"][0]
    assert (group["document_count"], group["context_document_count"]) == (1, 1)

    client.patch(
        f"/document-groups/{group_id}",
        json={"name": "Quy chế", "context_enabled": False},
        headers=headers,
    )
    group = client.get("/document-groups", headers=headers).json()["items"][0]
    assert (group["document_count"], group["context_document_count"]) == (1, 0)

    not_empty = client.delete(f"/document-groups/{group_id}", headers=headers)
    assert not_empty.status_code == 409
    assert not_empty.json()["code"] == "group_not_empty"
    empty = make_group(docs_app, "Trống")
    assert client.delete(f"/document-groups/{empty}", headers=headers).status_code == 204
    missing = client.patch(
        "/document-groups/nope", json={"name": "x", "context_enabled": True}, headers=headers
    )
    assert missing.status_code == 404


def test_document_list_versions_and_patch(docs_app: DocsApp) -> None:
    client, headers = docs_app.client, docs_app.headers
    group_id = make_group(docs_app)
    upload(docs_app, group_id=group_id)
    drain(docs_app)
    upload(
        docs_app,
        group_id=group_id,
        version="v2",
        content=b"Noi dung moi.",
        effective_date=TODAY + timedelta(days=10),
    )
    drain(docs_app)

    docs = client.get("/documents", headers=headers).json()
    assert docs["total"] == 1
    item = docs["items"][0]
    assert item["current_version"]["version"] == "v1"  # v2 chưa đến hiệu lực
    assert item["current_version"]["retrievable"] is True
    assert item["current_version"]["file_url"].startswith("/uploads/")
    assert item["latest_job"]["status"] == "ready"

    versions = client.get("/documents/quy-che-dao-tao/versions", headers=headers).json()
    assert versions["total"] == 2
    assert {v["version"]: v["retrievable"] for v in versions["items"]} == {"v1": True, "v2": False}

    patched = client.patch(
        "/documents/quy-che-dao-tao",
        json={"group_id": group_id, "access_role": "lecturer", "context_enabled": False},
        headers=headers,
    )
    assert patched.status_code == 200 and patched.json()["access_role"] == "lecturer"
    bad = client.patch(
        "/documents/quy-che-dao-tao",
        json={"group_id": "nope", "access_role": "lecturer", "context_enabled": True},
        headers=headers,
    )
    assert bad.status_code == 422 and bad.json()["message"] == (
        "group_id hoặc access_role không hợp lệ."
    )
    assert client.get("/documents/none/versions", headers=headers).status_code == 404


def test_version_patch_conflict_and_expiry(docs_app: DocsApp) -> None:
    client, headers = docs_app.client, docs_app.headers
    group_id = make_group(docs_app)
    day1 = TODAY - timedelta(days=5)
    day2 = TODAY - timedelta(days=2)
    upload(docs_app, group_id=group_id, effective_date=day1)
    upload(docs_app, group_id=group_id, version="v2", content=b"Khac.", effective_date=day2)
    drain(docs_app)

    base = "/documents/quy-che-dao-tao/versions/v2"
    clash = client.patch(
        base,
        json={"title": "T", "cohorts": [], "effective_date": day1.isoformat()},
        headers=headers,
    )
    assert clash.status_code == 409 and clash.json()["code"] == "effective_date_conflict"
    bad_exp = client.patch(
        base,
        json={
            "title": "T",
            "cohorts": [],
            "effective_date": day2.isoformat(),
            "expires_on": day2.isoformat(),
        },
        headers=headers,
    )
    assert bad_exp.status_code == 422
    assert bad_exp.json()["message"] == "expires_on phải sau effective_date."
    scoped = client.patch(
        base,
        json={"title": "Mới", "cohorts": ["K2022"], "effective_date": day1.isoformat()},
        headers=headers,
    )
    assert scoped.status_code == 200 and scoped.json()["cohorts"] == ["K2022"]


def test_delete_document_cleans_up_and_blocks_when_busy(docs_app: DocsApp) -> None:
    client, headers = docs_app.client, docs_app.headers
    group_id = make_group(docs_app)
    upload(docs_app, group_id=group_id)
    busy = client.delete("/documents/quy-che-dao-tao", headers=headers)
    assert busy.status_code == 409 and busy.json()["code"] == "document_busy"

    drain(docs_app)
    with docs_app.connect() as conn:
        version_id, file_path = conn.execute(
            "SELECT version_id, file_path FROM document_versions"
        ).fetchone() or ("", "")
    assert docs_app.indexer.vectors[str(version_id)]
    assert (docs_app.settings_uploads / str(file_path)).is_file()

    assert client.delete("/documents/quy-che-dao-tao", headers=headers).status_code == 204
    assert client.delete("/documents/quy-che-dao-tao", headers=headers).status_code == 404
    assert str(version_id) not in docs_app.indexer.vectors
    assert not (docs_app.settings_uploads / str(file_path)).exists()
    with docs_app.connect() as conn:
        assert conn.execute("SELECT count(*) FROM document_chunks").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM document_cleanup").fetchone() == (0,)
