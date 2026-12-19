"""Router HTTP của hỏi đáp (P3-G) theo contracts/chat.

Controller đọc request, kiểm hình dạng, gọi ChatOrchestrator và gắn request_id.
Tệp KHÔNG bật `from __future__ import annotations` vì dùng
`Annotated[..., Depends(...)]`, FastAPI cần phân giải chú thích ở runtime.
Người ghép gán `app.state.chat_service` (ChatOrchestrator) và include `router`.
"""

import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response

from app.auth.dependencies import require_active_principal
from app.auth.principal import AuthPrincipal
from app.auth.rate_limit import request_client_host
from app.chat.orchestrator import QUESTION_MAX, SUPPLEMENT_MAX, ChatOrchestrator, ChatTurn
from app.core.errors import ApiError

QUESTION_INVALID = "Câu hỏi trống hoặc vượt giới hạn độ dài."
SUPPLEMENT_INVALID = "Phần bổ sung trống hoặc vượt giới hạn độ dài."
SESSION_ID_INVALID = "session_id không hợp lệ."
FEEDBACK_INVALID = "rating không hợp lệ."
ID_MAX = 100

router = APIRouter(tags=["chat"])

PrincipalDep = Annotated[AuthPrincipal, Depends(require_active_principal)]


def _service(request: Request) -> ChatOrchestrator:
    service: ChatOrchestrator | None = getattr(request.app.state, "chat_service", None)
    if service is None:
        raise ApiError(503, "service_unavailable", "Dịch vụ hỏi đáp chưa được cấu hình.")
    return service


def _with_request_id(request: Request, body: dict[str, Any]) -> dict[str, Any]:
    return {**body, "request_id": getattr(request.state, "request_id", "")}


async def _json_object(request: Request, message: str) -> dict[str, Any]:
    try:
        raw = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ApiError(422, "invalid_input", message) from exc
    if not isinstance(raw, dict):
        raise ApiError(422, "invalid_input", message)
    return raw


def _text(value: object, *, limit: int, message: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise ApiError(422, "invalid_input", message)
    return value.strip()


def _optional_id(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value or len(value) > ID_MAX:
        raise ApiError(422, "invalid_input", SESSION_ID_INVALID)
    return value


def parse_turn(raw: dict[str, Any]) -> ChatTurn:
    """Nhận dạng post (question) hoặc continue (clarification_id, supplement)."""
    session_id = _optional_id(raw.get("session_id"))
    if "clarification_id" in raw:
        clarification_id = _text(
            raw.get("clarification_id"), limit=ID_MAX, message=SUPPLEMENT_INVALID
        )
        supplement = _text(raw.get("supplement"), limit=SUPPLEMENT_MAX, message=SUPPLEMENT_INVALID)
        return ChatTurn(
            clarification_id=clarification_id, supplement=supplement, session_id=session_id
        )
    question = _text(raw.get("question"), limit=QUESTION_MAX, message=QUESTION_INVALID)
    return ChatTurn(question=question, session_id=session_id)


@router.post("/chat")
async def post_chat(request: Request, principal: PrincipalDep) -> dict[str, Any]:
    service = _service(request)
    raw = await _json_object(request, QUESTION_INVALID)
    turn = parse_turn(raw)
    body = await service.handle(principal, turn, client_host=request_client_host(request))
    return _with_request_id(request, body)


@router.get("/chat/sessions")
async def list_chat_sessions(
    request: Request, principal: PrincipalDep, q: str | None = None
) -> dict[str, Any]:
    service = _service(request)
    body = await service.db.run(
        lambda connection: service.sessions.list_sessions(
            connection, user_id=principal.user_id, query=q
        )
    )
    return _with_request_id(request, body)


@router.get("/chat/sessions/{session_id}")
async def get_chat_session(
    session_id: str, request: Request, principal: PrincipalDep
) -> dict[str, Any]:
    service = _service(request)
    body = await service.db.run(
        lambda connection: service.sessions.get_session(
            connection, user_id=principal.user_id, role=principal.role, session_id=session_id
        )
    )
    return _with_request_id(request, body)


@router.put("/chat/answers/{answer_id}/feedback", status_code=204)
async def put_feedback(answer_id: str, request: Request, principal: PrincipalDep) -> Response:
    service = _service(request)
    raw = await _json_object(request, FEEDBACK_INVALID)
    rating = raw.get("rating")
    reason = raw.get("reason")
    if not isinstance(rating, str) or not (reason is None or isinstance(reason, str)):
        raise ApiError(422, "invalid_input", FEEDBACK_INVALID)
    await service.db.run(
        lambda connection: service.feedback.save(
            connection,
            user_id=principal.user_id,
            answer_id=answer_id,
            rating=rating,
            reason=reason,
        )
    )
    return Response(status_code=204)
