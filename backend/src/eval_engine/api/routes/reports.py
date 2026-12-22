"""Reports contain only saved observations and reviewer input."""
import asyncio, math, logging, threading
from functools import lru_cache
from fastapi import APIRouter, Depends, HTTPException
from ...database.connection import get_database
from .sessions import get_session_or_404, get_session_notes, get_session_rubric, get_evidence
from .auth import require_roles, authorize_session_request
from ...models.user import UserRole

router = APIRouter(dependencies=[Depends(require_roles([UserRole.EVALUATOR])), Depends(authorize_session_request)], prefix="/api/sessions", tags=["reports"])

@lru_cache(maxsize=1)
def report_model():
    from ...core.nlp.semantic_analyzer import SemanticAnalyzer
    return SemanticAnalyzer()

_model_lock = threading.Lock()

def whole_answer(observations, reference):
    text = " ".join(part["text"].strip() for part in observations["transcript"]).strip()
    if observations["capture_pending"] or not text or not (reference or "").strip():
        return None
    try:
        with _model_lock:
            analyzer = report_model()
            model = analyzer.model
            if model is None:
                return None
            for value in (text, reference):
                if len(model.tokenizer(value, truncation=False)["input_ids"]) > model.max_seq_length:
                    return None
            score = analyzer.compute_similarity(text, reference)
            return round(max(-1.0, min(1.0, score)), 4) if math.isfinite(score) else None
    except Exception:
        logging.getLogger(__name__).warning("Whole-answer comparison unavailable")
        return None

@router.get("/{session_id}/report")
async def generate_session_report(session_id: str):
    session = await get_session_or_404(session_id)
    notes = (await get_session_notes(session_id))["notes"]
    rubric = await get_session_rubric(session_id)
    evidence = (await get_evidence(session_id))["evidence"]
    try:
        runs = [r async for r in get_database().capture_runs.find({"session_id": session_id}).sort("started", 1)]
    except Exception as exc:
        raise HTTPException(503, "Observation storage unavailable") from exc
    duration = None
    if session.started_at is not None and session.ended_at is not None:
        duration = max(0, session.ended_at - session.started_at)
    observations = summarize(runs, session.config.mode.value)
    if session.config.mode.value == "interview":
        observations["whole_answer_similarity"] = await asyncio.to_thread(
            whole_answer, observations, session.config.reference_answer
        )
    return {
        "session_id": session_id, "mode": session.config.mode, "status": session.status,
        "observations": observations,
        "prompt": session.config.prompt, "reference_answer": session.config.reference_answer,
        "duration_seconds": duration, "notes": notes, "rubric": rubric,
        "evidence": evidence, "overall_score": None,
        "assessment_status": "human_review" if rubric else "awaiting_review",
    }
def summarize(runs, mode):
    frames = sum(r["counts"]["frames"] for r in runs)
    samples = sum(r["counts"]["samples"] for r in runs)
    segments = []
    offset = 0
    for run in runs:
        for segment in run["segments"]:
            segments.append({**segment, "seconds": round(offset/16000 + segment["seconds"], 2)})
        offset += run["counts"]["samples"]
    words = sum(len(s["text"].split()) for s in segments)
    summary = {
        "audio_seconds": round(samples / 16000, 2),
        "frames": frames,
        "transcript": segments,
        "word_count": words,
        "transcription_unavailable": any(not r["asr"] for r in runs),
        "capture_pending": any(not r["closed"] for r in runs),
    }
    if mode == "communication":
        summary["words_per_minute"] = round(words * 960000 / samples, 1) if samples and words else None
    if mode == "interview":
        scores = [s["similarity"] for s in segments if "similarity" in s]
        summary["mean_segment_similarity"] = round(sum(scores)/len(scores), 4) if scores else None
    if mode == "proctoring":
        for key in ("no_face", "multiple"):
            summary[key] = sum(r["counts"][key] for r in runs) if frames else None
    return summary
