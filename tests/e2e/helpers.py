"""Dụng cụ dùng chung của bộ e2e P4-C.

Không import `tests.*` của backend: thư mục `tests/` ở gốc repo trùng tên gói đó và dễ gây
vòng phụ thuộc. Các đoạn nhỏ được chép lại, ghi rõ nguồn ở từng chỗ.
"""

from __future__ import annotations

import asyncio
import json
import re
import threading
from collections.abc import Callable, Mapping, Sequence
from contextlib import ExitStack
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

import psycopg
from app.accounts.bootstrap import create_first_admin
from app.core.config import Settings, load_settings
from app.documents.ingestion.worker import IngestionWorker
from app.indexing import Bm25Index, DenseIndex, HashingEmbedder
from app.main import create_app
from app.models import ChatMessage, ModelReply, ModelRole, ResponseFormat
from app.models.errors import ModelUnavailable
from app.retrieval import LexicalFakeReranker
from app.stats.vietnam_day import vietnam_today
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = REPO_ROOT / "fixtures" / "documents"
ADMIN_EMAIL = "quantri.e2e@example.com"
ADMIN_TEMP_PASSWORD = "MatKhauTam#01"
ADMIN_PASSWORD = "MatKhauMoi#02"
USER_TEMP_PASSWORD = "MatKhauTam#03"
USER_PASSWORD = "MatKhauMoi#04"
JWT_SECRET = "e" * 40


def with_search_path(database_url: str, schema: str) -> str:
    """Gắn search_path vào DSN (chép từ backend/tests/w2_db.py:with_search_path)."""
    separator = "&" if "?" in database_url else "?"
    return f"{database_url}{separator}options={quote(f'-csearch_path={schema}')}"


# ---- mô hình giả ------------------------------------------------------------


class FakeModels:
    """ModelClient giả theo vai trò, không gọi mạng.

    Mẫu theo `ScriptedModels` ở backend/tests/chat/test_integration.py. Generator chọn dòng
    chứa một trong `keywords` ở các đoạn nguồn và trích dẫn đúng số nguồn đó.
    `validator_error` giả lập Validator hỏng, `generator_delay` giả lập mô hình chậm.
    """

    def __init__(self) -> None:
        self.keywords: tuple[str, ...] = ()
        self.validator_error = False
        self.validator_score = 0.95
        self.generator_delay = 0.0
        self.calls: dict[str, int] = {"planner": 0, "generator": 0, "validator": 0}
        self.prompts: list[tuple[str, str]] = []
        self.sources_seen: list[str] = []
        self.draft_texts: list[str] = []
        self._lock = threading.Lock()

    @property
    def total_calls(self) -> int:
        return sum(self.calls.values())

    @property
    def prompt_text(self) -> str:
        return "\n".join(text for _, text in self.prompts)

    async def complete(
        self,
        role: ModelRole,
        messages: Sequence[ChatMessage],
        *,
        response_format: ResponseFormat | None = None,
        deadline: float | None = None,
        request_id: str | None = None,
    ) -> ModelReply:
        with self._lock:
            self.calls[role.value] += 1
            self.prompts.extend((role.value, message.content) for message in messages)
        if role is ModelRole.PLANNER:
            question = re.sub(r"\s+", " ", messages[-1].content)[:200]
            body: dict[str, Any] = {
                "queries": [{"text": question, "intent": "tong_hop", "cohort": None}]
            }
        elif role is ModelRole.GENERATOR:
            if self.generator_delay:
                await asyncio.sleep(self.generator_delay)
            body = self._draft(messages[-1].content)
        else:
            if self.validator_error:
                raise ModelUnavailable()
            claims = re.findall(r"claim_\d+", messages[-1].content)
            body = {
                "claims": [
                    {"claim_id": c, "supported": True, "issue": "none"}
                    for c in dict.fromkeys(claims)
                ],
                "score": self.validator_score,
            }
        return ModelReply(json.dumps(body, ensure_ascii=False), "fake", role)

    def _draft(self, prompt: str) -> dict[str, Any]:
        blocks = re.findall(r"<<<NGUỒN (\d+) \|.*?>>>\n(.*?)\n<<<HẾT NGUỒN", prompt, re.S)
        self.sources_seen = [text for _, text in blocks]
        picked: list[tuple[int, str]] = []
        for number, text in blocks:
            for line in text.splitlines():
                if any(word in line for word in self.keywords):
                    picked.append((int(number), line.strip()))
                    break
        if not picked:
            return {"answer": "Không có căn cứ.", "claims": []}
        picked = picked[:2]
        self.draft_texts = [line for _, line in picked]
        answer = " ".join(f"{line.rstrip('.')} [{number}]." for number, line in picked)
        claims = [{"text": line.rstrip("."), "sources": [number]} for number, line in picked]
        return {"answer": answer, "claims": claims}


# ---- tài liệu mẫu -----------------------------------------------------------


@dataclass(frozen=True)
class Sample:
    """Một tệp mẫu của fixtures/documents/catalog.json kèm khoảng hiệu lực tính theo hôm nay."""

    key: str
    path: Path
    doc_id: str
    version: str
    title: str
    issuer: str
    access_role: str
    cohorts: tuple[str, ...]
    effective_date: str
    expires_on: str | None
    mime: str


_MIME = {
    "txt": "text/plain",
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _relative_dates(key: str, today: date) -> tuple[str, str | None]:
    """Ngày hiệu lực dựng từ hôm nay để bộ test không hết hạn theo thời gian."""
    day = timedelta(days=1)
    table: dict[str, tuple[date, date | None]] = {
        "quy-che-dao-tao-mau-2025.1": (today - 400 * day, today - 31 * day),
        "quy-che-dao-tao-mau-2026.1": (today - 30 * day, None),
        "thong-bao-lich-chung-mau": (today - 60 * day, today - 30 * day),
    }
    effective, expires = table.get(key, (today - 30 * day, None))
    return effective.isoformat(), expires.isoformat() if expires else None


def load_samples() -> dict[str, Sample]:
    catalog = json.loads((FIXTURES / "catalog.json").read_text(encoding="utf-8"))
    today = vietnam_today()
    samples: dict[str, Sample] = {}
    for entry in catalog["documents"]:
        path = FIXTURES / entry["file"]
        effective, expires = _relative_dates(path.stem, today)
        samples[path.stem] = Sample(
            key=path.stem,
            path=path,
            doc_id=entry["doc_id"],
            version=entry["version"],
            title=entry["title"],
            issuer=entry["issuer"],
            access_role=entry["access_role"],
            cohorts=tuple(entry["cohorts"]),
            effective_date=effective,
            expires_on=expires,
            mime=_MIME[entry["format"]],
        )
    return samples


SAMPLES = load_samples()
QUY_CHE_2025 = SAMPLES["quy-che-dao-tao-mau-2025.1"]
QUY_CHE_2026 = SAMPLES["quy-che-dao-tao-mau-2026.1"]
HOC_PHI = SAMPLES["hoc-phi-mau-2026-2027"]
HOC_BONG = SAMPLES["quy-che-hoc-bong-mau"]
BANG_DIEM = SAMPLES["thu-tuc-cap-bang-diem-mau"]
LICH_DANG_KY = SAMPLES["thong-bao-lich-chung-mau"]
CHAM_DIEM = SAMPLES["quy-trinh-cham-diem-giang-vien-mau"]
PII_LIST = FIXTURES / "negative" / "danh-sach-ca-nhan-gia-lap.txt"

Q_GRADUATE = "Điều kiện tốt nghiệp cần bao nhiêu tín chỉ?"
Q_TUITION = "Học phí mỗi tín chỉ ngành Công nghệ thông tin là bao nhiêu?"
Q_GRADING = "Thời hạn chấm bài thi là bao nhiêu ngày làm việc?"


# ---- tài khoản --------------------------------------------------------------


@dataclass
class Actor:
    """Một tài khoản đã đăng nhập (mật khẩu đã đổi)."""

    email: str
    password: str
    user_id: str
    role: str
    token: str = ""

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}


@dataclass
class E2EApp:
    """Ứng dụng FastAPI thật đang chạy trong TestClient."""

    client: TestClient
    env: Env
    settings: Settings
    worker: IngestionWorker
    admin: Actor = field(default_factory=lambda: Actor("", "", "", "admin"))

    # --- HTTP tiện dụng ---

    @property
    def anon(self) -> TestClient:
        """Client không có cookie (TestClient chính giữ cookie uploads_session sau đăng nhập)."""
        return TestClient(self.client.app)

    def login(self, email: str, password: str) -> Any:
        return self.client.post("/auth/login", json={"email": email, "password": password})

    def sign_in(self, actor: Actor) -> Actor:
        response = self.login(actor.email, actor.password)
        assert response.status_code == 200, response.text
        actor.token = response.json()["access_token"]
        return actor

    def provision(self, email: str, role: str, cohort: str | None = None) -> Actor:
        """Admin cấp tài khoản, người dùng đổi mật khẩu tạm rồi đăng nhập lại."""
        body = {
            "email": email,
            "full_name": f"Người dùng {role}",
            "role": role,
            "cohort": cohort,
            "temporary_password": USER_TEMP_PASSWORD,
        }
        created = self.client.post("/users", json=body, headers=self.admin.headers)
        assert created.status_code == 201, created.text
        user_id = created.json()["user"]["user_id"]
        first = self.login(email, USER_TEMP_PASSWORD)
        assert first.status_code == 200, first.text
        assert first.json()["is_change_pass"] is False
        changed = self.client.post(
            "/auth/password/change",
            json={"current_password": USER_TEMP_PASSWORD, "new_password": USER_PASSWORD},
            headers={"Authorization": f"Bearer {first.json()['access_token']}"},
        )
        assert changed.status_code == 204, changed.text
        return self.sign_in(Actor(email, USER_PASSWORD, user_id, role))

    # --- tài liệu ---

    def make_group(self, name: str = "Nhóm e2e", *, context_enabled: bool = True) -> str:
        response = self.client.post(
            "/document-groups",
            json={"name": name, "context_enabled": context_enabled},
            headers=self.admin.headers,
        )
        assert response.status_code == 201, response.text
        return str(response.json()["group_id"])

    def upload_raw(
        self,
        *,
        content: bytes,
        filename: str,
        mime: str,
        group_id: str,
        doc_id: str = "doc_e2e",
        version: str = "1.0",
        title: str = "Tài liệu e2e",
        access_role: str = "student",
        cohorts: Sequence[str] = (),
        effective_date: str | None = None,
        expires_on: str | None = None,
        context_enabled: bool = True,
        headers: Mapping[str, str] | None = None,
    ) -> Any:
        fields = {
            "doc_id": doc_id,
            "version": version,
            "title": title,
            "issuer": "Học viện mẫu",
            "group_id": group_id,
            "access_role": access_role,
            "context_enabled": "true" if context_enabled else "false",
            "cohorts": json.dumps(list(cohorts)),
            "effective_date": effective_date or (vietnam_today() - timedelta(days=30)).isoformat(),
        }
        if expires_on:
            fields["expires_on"] = expires_on
        return self.client.post(
            "/documents",
            data=fields,
            files={"file": (filename, content, mime)},
            headers=self.admin.headers if headers is None else dict(headers),
        )

    def upload(self, sample: Sample, group_id: str, **overrides: Any) -> Any:
        params: dict[str, Any] = {
            "content": sample.path.read_bytes(),
            "filename": sample.path.name,
            "mime": sample.mime,
            "group_id": group_id,
            "doc_id": sample.doc_id,
            "version": sample.version,
            "title": sample.title,
            "access_role": sample.access_role,
            "cohorts": sample.cohorts,
            "effective_date": sample.effective_date,
            "expires_on": sample.expires_on,
        }
        params.update(overrides)
        return self.upload_raw(**params)

    def drain(self) -> int:
        """Chạy luồng nạp đến khi hết việc (luồng nền đã dừng để thứ tự xác định)."""
        done = 0
        while self.worker.run_once():
            done += 1
        return done

    def job(self, job_id: str) -> dict[str, Any]:
        response = self.client.get(f"/documents/jobs/{job_id}", headers=self.admin.headers)
        assert response.status_code == 200, response.text
        return dict(response.json())

    def versions(self, doc_id: str) -> list[dict[str, Any]]:
        response = self.client.get(f"/documents/{doc_id}/versions", headers=self.admin.headers)
        assert response.status_code == 200, response.text
        return list(response.json()["items"])

    def file_url_of(self, doc_id: str, version: str) -> str:
        """file_url của một phiên bản đã công bố (job_status không trả file_url)."""
        for item in self.versions(doc_id):
            if item["version"] == version:
                assert item["file_url"], item
                return str(item["file_url"])
        raise AssertionError(f"không có phiên bản {doc_id}@{version}")

    def ingest(self, sample: Sample, group_id: str, **overrides: Any) -> dict[str, Any]:
        """Tải lên, chạy luồng nạp, trả mô tả job `ready`."""
        response = self.upload(sample, group_id, **overrides)
        assert response.status_code in (200, 202), response.text
        self.drain()
        job = self.job(response.json()["job_id"])
        assert job["status"] == "ready", job
        return job

    # --- hỏi đáp ---

    def ask(
        self,
        actor: Actor,
        question: str,
        *,
        session_id: str | None = None,
        expect: int = 200,
    ) -> Any:
        response = self.client.post(
            "/chat",
            json={"question": question, "session_id": session_id},
            headers=actor.headers,
        )
        assert response.status_code == expect, response.text
        return response

    # --- cơ sở dữ liệu ---

    def sql(self, query: str, params: Sequence[Any] = ()) -> list[tuple[Any, ...]]:
        return self.env.sql(query, params)

    def stats(self) -> dict[str, Any]:
        response = self.client.get("/admin/stats", headers=self.admin.headers)
        assert response.status_code == 200, response.text
        return dict(response.json())

    def today_stats(self) -> dict[str, int]:
        items = self.stats()["daily"]["items"]
        return {k: int(v) for k, v in items[-1].items() if k != "stat_date"}

    def uploads_files(self) -> list[str]:
        directory = self.settings.uploads_dir
        return sorted(p.name for p in directory.iterdir()) if directory.exists() else []


# ---- môi trường -------------------------------------------------------------


class Env:
    """Schema PostgreSQL riêng, thư mục runtime và chỉ mục dùng chung của một test.

    `start()` dựng một ứng dụng; gọi lần hai (sau `app.close()`) mô phỏng khởi động lại trên
    cùng dữ liệu.
    """

    def __init__(self, dsn: str, root: Path, stack: ExitStack) -> None:
        self.dsn = dsn
        self.root = root
        self._stack = stack
        self.models = FakeModels()
        self.indexer = self.new_indexer()
        self.apps: list[tuple[E2EApp, ExitStack]] = []

    def new_indexer(self) -> Any:
        from app.documents.backends import IndexingAdapter

        return IndexingAdapter(DenseIndex(self.root / "chroma", HashingEmbedder()), Bm25Index())

    def settings(self, **overrides: Any) -> Settings:
        values: dict[str, Any] = {
            "database_url": self.dsn,
            "chroma_path": self.root / "chroma",
            "temp_dir": self.root / "tmp",
            "uploads_dir": self.root / "uploads",
            "auth_jwt_secret": JWT_SECRET,
            "retrieval_tau1": 0.0,
            "chat_rate_limit_per_minute": 100,
            "chat_daily_quota": 100,
            "_env_file": None,
        }
        values.update(overrides)
        return load_settings(**values)

    def sql(self, query: str, params: Sequence[Any] = ()) -> list[tuple[Any, ...]]:
        with psycopg.connect(self.dsn, autocommit=True) as connection:
            cursor = connection.execute(query, params)  # type: ignore[arg-type]
            return cursor.fetchall() if cursor.description else []

    def start(self, *, bootstrap: bool = True, **overrides: Any) -> E2EApp:
        from app.chat.module import configure_chat
        from app.documents.backends import ParsingAdapter
        from app.documents.module import configure_documents

        configure_documents(parser=ParsingAdapter(), indexer=self.indexer)
        configure_chat(model=self.models, reranker=LexicalFakeReranker())
        settings = self.settings(**overrides)
        scope = ExitStack()
        client = scope.enter_context(TestClient(create_app(settings)))
        worker: IngestionWorker = client.app.state.ingestion_worker  # type: ignore[attr-defined]
        worker.stop()  # test tự gọi run_once để thứ tự xác định
        app = E2EApp(client=client, env=self, settings=settings, worker=worker)
        if bootstrap:
            app.admin = self.bootstrap_admin(app)
        self.apps.append((app, scope))
        return app

    def bootstrap_admin(self, app: E2EApp) -> Actor:
        """Cấp admin đầu tiên qua lệnh CLI, đổi mật khẩu tạm rồi đăng nhập."""
        exists = self.sql("SELECT user_id FROM accounts WHERE email = %s", (ADMIN_EMAIL,))
        if exists:
            return app.sign_in(Actor(ADMIN_EMAIL, ADMIN_PASSWORD, str(exists[0][0]), "admin"))
        user_id = create_first_admin(
            self.dsn,
            email=ADMIN_EMAIL,
            full_name="Quản trị e2e",
            temporary_password=ADMIN_TEMP_PASSWORD,
        )
        first = app.login(ADMIN_EMAIL, ADMIN_TEMP_PASSWORD)
        assert first.status_code == 200, first.text
        changed = app.client.post(
            "/auth/password/change",
            json={"current_password": ADMIN_TEMP_PASSWORD, "new_password": ADMIN_PASSWORD},
            headers={"Authorization": f"Bearer {first.json()['access_token']}"},
        )
        assert changed.status_code == 204, changed.text
        return app.sign_in(Actor(ADMIN_EMAIL, ADMIN_PASSWORD, user_id, "admin"))

    def close_app(self, app: E2EApp) -> None:
        for index, (candidate, scope) in enumerate(self.apps):
            if candidate is app:
                scope.close()
                del self.apps[index]
                return

    def close(self) -> None:
        from app.chat.module import configure_chat
        from app.documents.module import configure_documents

        for _, scope in reversed(self.apps):
            scope.close()
        self.apps.clear()
        configure_documents(parser=None, indexer=None)
        configure_chat(model=None, reranker=None)
        self._stack.close()


def citations_of(body: Mapping[str, Any]) -> list[dict[str, Any]]:
    return list(body.get("citations", []))


Predicate = Callable[[Any], bool]
