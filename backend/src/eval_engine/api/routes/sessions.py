from ...database.collections import get_sessions_collection
from uuid import uuid4
from typing import Literal
from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException, Depends, Request
import time
import logging
from ...models.session import Session, SessionConfig, SessionStatus
from ...repositories.session_repo import session_repo
from ...repositories.evidence_repo import evidence_repo
from ...repositories.telemetry_repo import telemetry_repo

logger = logging.getLogger(__name__)

from .auth import require_roles, authorize_session_request, get_current_user
from ...models.user import UserRole

router = APIRouter(dependencies=[Depends(require_roles([UserRole.EVALUATOR])), Depends(authorize_session_request)], prefix="/api/sessions", tags=["sessions"])

# In-memory storage fallback if MongoDB is not reachable
_sessions_mem_fallback: dict[str, Session] = {}

async def get_session_or_404(session_id: str) -> Session:
    try:
        session = await session_repo.get_session(session_id)
    except Exception as exc:
        if session_id in _sessions_mem_fallback:
            return _sessions_mem_fallback[session_id]
        raise HTTPException(503, "Session storage unavailable") from exc
    session = session or _sessions_mem_fallback.get(session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    return session

@router.post("", response_model=Session)
async def create_session(config: SessionConfig, current_user=Depends(get_current_user)):
    try:
        return await session_repo.create_session(config=config, owner_id=current_user.id)
    except Exception as exc:
        raise HTTPException(503, "Session could not be saved") from exc

@router.get("", response_model=list[Session])
async def list_sessions(current_user=Depends(get_current_user)):
    try:
        owner = None if current_user.role == UserRole.ADMIN else current_user.id
        return await session_repo.list_sessions(limit=50, owner_id=owner)
    except Exception as exc:
        raise HTTPException(503, "Session list unavailable") from exc

@router.get("/{session_id}", response_model=Session)
async def get_session(session_id: str):
    return await get_session_or_404(session_id)

async def _transition(session_id: str, status: SessionStatus):
    try:
        saved = await session_repo.update_status(session_id, status)
    except Exception as exc:
        if session_id not in _sessions_mem_fallback:
            raise HTTPException(503, "Session storage unavailable") from exc
        saved = None
    if saved is None:
        session = _sessions_mem_fallback.get(session_id)
        if not session:
            raise HTTPException(404, "Session not found")
        session.status = status
        if status == SessionStatus.ACTIVE:
            session.started_at = time.time()
        else:
            session.ended_at = time.time()

@router.post("/{session_id}/start")
async def start_session(session_id: str):
    await _transition(session_id, SessionStatus.ACTIVE)
    return {"status": "started", "session_id": session_id}

@router.post("/{session_id}/stop")
async def stop_session(session_id: str, request: Request):
    manager = getattr(request.app.state, "connection_manager", None)
    stream = manager.get_session(session_id) if manager else None
    if stream:
        try:
            await stream.stop()
        except Exception as exc:
            raise HTTPException(503, "Final capture could not be saved") from exc
        try:
            await stream.websocket.close(code=1008)
        except (RuntimeError, OSError):
            logger.info("Session stream already closed")
    await _transition(session_id, SessionStatus.COMPLETED)
    return {"status": "stopped", "session_id": session_id}

@router.get("/{session_id}/events")
async def get_events(session_id: str):
    evidence = await get_evidence(session_id)
    return {"events": evidence["evidence"]}

@router.get("/{session_id}/evidence")
async def get_evidence(session_id: str):
    try:
        items = await evidence_repo.get_by_session(session_id)
        return {"evidence": items}
    except Exception as exc:
        logger.warning("Evidence retrieval failed")
        raise HTTPException(status_code=503, detail="Evidence storage unavailable") from exc


@router.get("/{session_id}/telemetry")
async def get_telemetry(session_id: str, limit: int = 500):
    try:
        items = await telemetry_repo.get_session_telemetry(session_id, limit=limit)
        return {"telemetry": items}
    except Exception as e:
        raise HTTPException(503, "Telemetry unavailable") from e



class NoteInput(BaseModel):
    timestamp: float = Field(default=0, ge=0, allow_inf_nan=False)
    text: str = Field(min_length=1, max_length=10000)
    tags: list[str] = Field(default_factory=list, max_length=32)


class RubricInput(BaseModel):
    integrity: float = Field(ge=0, le=100)
    technical: float = Field(ge=0, le=100)
    communication: float = Field(ge=0, le=100)
    versatility: float = Field(ge=0, le=100)
    recommendation: Literal["Strong Hire", "Hire", "Neutral", "Decline"]
    feedback: str = Field(default="", max_length=10000)


async def _update_review(session_id: str, update: dict):
    try:
        result = await get_sessions_collection().update_one({"id": session_id}, update)
    except Exception as exc:
        raise HTTPException(503, "Review could not be saved") from exc
    if not result.matched_count:
        raise HTTPException(404, "Session not found")


async def _read_review(session_id: str, field: str, default):
    try:
        doc = await get_sessions_collection().find_one({"id": session_id}, {field: 1})
    except Exception as exc:
        raise HTTPException(503, "Review storage unavailable") from exc
    if doc is None:
        raise HTTPException(404, "Session not found")
    return doc.get(field, default)


@router.post("/{session_id}/notes")
async def add_session_note(session_id: str, payload: NoteInput):
    text = payload.text.strip()
    if not text:
        raise HTTPException(422, "Note cannot be blank")
    note = {**payload.model_dump(), "id": f"note_{uuid4().hex}",
            "text": text, "created_at": time.time()}
    await _update_review(session_id, {"$push": {"evaluator_notes": note}})
    return {"status": "success", "note": note}


@router.get("/{session_id}/notes")
async def get_session_notes(session_id: str):
    return {"notes": await _read_review(session_id, "evaluator_notes", [])}


@router.post("/{session_id}/rubric")
async def save_session_rubric(session_id: str, payload: RubricInput):
    rubric = {"human_scores": payload.model_dump(), "ai_ensemble_scores": {},
              "delta": {}, "submitted_at": time.time()}
    await _update_review(session_id, {"$set": {"rubric": rubric}})
    return {"status": "success", "rubric": rubric}


@router.get("/{session_id}/rubric")
async def get_session_rubric(session_id: str):
    rubric = await _read_review(session_id, "rubric", {})
    if rubric:
        # Legacy comparison scores came from constants rather than observations.
        return {**rubric, "ai_ensemble_scores": {}, "delta": {}}
    return {}
