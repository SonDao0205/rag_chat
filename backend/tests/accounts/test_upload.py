"""Test bộ đọc CSV: thẳng text/csv, multipart và các mã lỗi."""

from __future__ import annotations

import asyncio

import pytest
from starlette.requests import Request

from app.accounts.upload import MAX_UPLOAD_BYTES, UploadError, read_csv_upload

CSV = b"email,full_name,role\nsv@example.com,Mau,student\n"


def make_request(body: bytes, content_type: str) -> Request:
    async def receive() -> dict[str, object]:
        return {"type": "http.request", "body": body, "more_body": False}

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/users/import",
        "headers": [(b"content-type", content_type.encode("latin-1"))],
    }
    return Request(scope, receive)


def multipart_body(content: bytes, boundary: str = "BOUNDARY") -> bytes:
    return (
        (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="file"; filename="tai-khoan.csv"\r\n'
            "Content-Type: text/csv\r\n\r\n"
        ).encode()
        + content
        + f"\r\n--{boundary}--\r\n".encode()
    )


def read(body: bytes, content_type: str) -> bytes:
    return asyncio.run(read_csv_upload(make_request(body, content_type)))


def test_reads_plain_csv() -> None:
    assert read(CSV, "text/csv; charset=utf-8") == CSV


def test_reads_multipart_file_part() -> None:
    body = multipart_body(CSV)
    assert read(body, "multipart/form-data; boundary=BOUNDARY") == CSV


def test_multipart_keeps_trailing_dash() -> None:
    content = b"email,full_name,role,cohort\nsv@example.com,Mau,student,--\n"
    assert read(multipart_body(content), "multipart/form-data; boundary=BOUNDARY") == content


def test_quoted_boundary_accepted() -> None:
    body = multipart_body(CSV, boundary="abc-123")
    assert read(body, 'multipart/form-data; boundary="abc-123"') == CSV


def test_rejects_wrong_media_type() -> None:
    with pytest.raises(UploadError) as caught:
        read(b"{}", "application/json")
    assert caught.value.status_code == 415
    assert caught.value.code == "unsupported_media_type"


def test_rejects_missing_file_part() -> None:
    body = b'--BOUNDARY\r\nContent-Disposition: form-data; name="khac"\r\n\r\nx\r\n--BOUNDARY--\r\n'
    with pytest.raises(UploadError) as caught:
        read(body, "multipart/form-data; boundary=BOUNDARY")
    assert caught.value.status_code == 422
    assert caught.value.code == "invalid_input"


def test_rejects_too_large_body() -> None:
    with pytest.raises(UploadError) as caught:
        read(b"x" * (MAX_UPLOAD_BYTES + 1), "text/csv")
    assert caught.value.status_code == 413
    assert caught.value.code == "file_too_large"
