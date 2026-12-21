"""Tài khoản, phiên và phân quyền qua API thật (SECURITY §1, REQUIREMENTS §7)."""

from __future__ import annotations

import pytest
from helpers import USER_PASSWORD, USER_TEMP_PASSWORD, E2EApp, Env

pytestmark = pytest.mark.e2e


def test_chua_doi_mat_khau_tam_thi_chat_bi_chan(app: E2EApp) -> None:
    created = app.client.post(
        "/users",
        json={
            "email": "moi@example.com",
            "full_name": "Sinh viên mới",
            "role": "student",
            "cohort": "K2022",
            "temporary_password": USER_TEMP_PASSWORD,
        },
        headers=app.admin.headers,
    )
    assert created.status_code == 201
    login = app.login("moi@example.com", USER_TEMP_PASSWORD).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    for _ in range(2):  # chặn lặp lại, không "mở khóa" sau lần đầu
        blocked = app.client.post("/chat", json={"question": "Học phí?"}, headers=headers)
        assert blocked.status_code == 403
        assert blocked.json()["code"] == "password_change_required"
    assert app.client.get("/chat/sessions", headers=headers).status_code == 403
    assert app.client.get("/uploads/ver_x.txt", headers=headers).status_code == 403
    assert app.client.post("/auth/logout", headers=headers).status_code in (200, 204)


def test_khoa_tai_khoan_thu_hoi_token_va_chan_dang_nhap(app: E2EApp) -> None:
    student = app.provision("khoa@example.com", "student", "K2022")
    assert app.client.get("/chat/sessions", headers=student.headers).status_code == 200
    locked = app.client.patch(
        f"/users/{student.user_id}", json={"status": "locked"}, headers=app.admin.headers
    )
    assert locked.status_code == 200, locked.text
    old = app.client.get("/chat/sessions", headers=student.headers)
    assert old.status_code == 401
    assert old.json()["code"] == "unauthenticated"
    relogin = app.login(student.email, student.password)
    assert relogin.status_code == 401
    assert relogin.json()["code"] == "invalid_credentials"
    unlocked = app.client.patch(
        f"/users/{student.user_id}", json={"status": "active"}, headers=app.admin.headers
    )
    assert unlocked.status_code == 200
    assert app.login(student.email, student.password).status_code == 200
    assert app.client.get("/chat/sessions", headers=student.headers).status_code == 401


def test_dang_xuat_thu_hoi_token_va_cookie_tep(app: E2EApp, env: Env) -> None:
    group = app.make_group()
    from helpers import QUY_CHE_2026

    app.ingest(QUY_CHE_2026, group)
    student = app.provision("dangxuat@example.com", "student", "K2022")
    url = app.file_url_of(QUY_CHE_2026.doc_id, QUY_CHE_2026.version)
    assert app.client.get(url, headers=student.headers).status_code == 200
    assert app.client.post("/auth/logout", headers=student.headers).status_code in (200, 204)
    assert app.client.get("/chat/sessions", headers=student.headers).status_code == 401
    assert app.client.get(url, headers=student.headers).status_code == 401
    # cookie phiên cũ (TestClient giữ cookie của lần đăng nhập gần nhất) cũng không dùng lại được
    assert app.client.get(url).status_code == 401
    assert app.anon.get(url).status_code == 401


def test_dat_lai_mat_khau_thu_hoi_phien_va_buoc_doi_lai(app: E2EApp) -> None:
    student = app.provision("datlai@example.com", "student", "K2022")
    reset = app.client.post(
        f"/users/{student.user_id}/password-reset",
        json={"temporary_password": "MatKhauTam#99"},
        headers=app.admin.headers,
    )
    assert reset.status_code in (200, 204), reset.text
    assert app.client.get("/chat/sessions", headers=student.headers).status_code == 401
    assert app.login(student.email, USER_PASSWORD).status_code == 401
    relogin = app.login(student.email, "MatKhauTam#99")
    assert relogin.status_code == 200
    headers = {"Authorization": f"Bearer {relogin.json()['access_token']}"}
    blocked = app.client.get("/chat/sessions", headers=headers)
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "password_change_required"


def test_doi_vai_tro_thu_hoi_phien(app: E2EApp) -> None:
    student = app.provision("doivaitro@example.com", "student", "K2022")
    changed = app.client.patch(
        f"/users/{student.user_id}", json={"role": "lecturer"}, headers=app.admin.headers
    )
    assert changed.status_code == 200, changed.text
    assert app.client.get("/chat/sessions", headers=student.headers).status_code == 401


def test_vai_tro_khong_du_quyen_quan_tri(app: E2EApp) -> None:
    student = app.provision("sv@example.com", "student", "K2022")
    lecturer = app.provision("gv@example.com", "lecturer")
    for actor in (student, lecturer):
        for method, path in (
            ("get", "/users"),
            ("get", "/admin/stats"),
            ("get", "/documents"),
            ("get", "/document-groups"),
        ):
            response = getattr(app.client, method)(path, headers=actor.headers)
            assert response.status_code == 403, (actor.role, path, response.text)
            assert response.json()["code"] == "forbidden"
    assert app.anon.get("/users").status_code == 401
    garbage = app.client.get("/users", headers={"Authorization": "Bearer khong.hop.le"})
    assert garbage.status_code == 401


def test_dang_nhap_sai_bi_gioi_han_tan_suat(app: E2EApp) -> None:
    student = app.provision("brute@example.com", "student", "K2022")
    codes = [app.login(student.email, "SaiMatKhau#123").status_code for _ in range(5)]
    assert codes == [401] * 5
    limited = app.login(student.email, "SaiMatKhau#123")
    assert limited.status_code == 429
    assert limited.json()["code"] == "rate_limited"
    assert int(limited.headers["retry-after"]) >= 1
    # đúng mật khẩu vẫn bị chặn trong cửa sổ, không lộ tài khoản tồn tại hay không
    assert app.login(student.email, student.password).status_code == 429


def test_email_trung_va_mat_khau_yeu_bi_tu_choi(app: E2EApp) -> None:
    app.provision("trung@example.com", "student", "K2022")
    body = {
        "email": "TRUNG@example.com",
        "full_name": "Trùng",
        "role": "student",
        "cohort": "K2022",
        "temporary_password": USER_TEMP_PASSWORD,
    }
    duplicate = app.client.post("/users", json=body, headers=app.admin.headers)
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "email_exists"
    weak = app.client.post(
        "/users",
        json={**body, "email": "yeu@example.com", "temporary_password": "ngan"},
        headers=app.admin.headers,
    )
    assert weak.status_code == 422
    assert weak.json()["code"] == "invalid_input"
    # lỗi xác thực không làm lộ mật khẩu trong phản hồi
    assert "ngan" not in weak.text.replace("ngắn", "")
