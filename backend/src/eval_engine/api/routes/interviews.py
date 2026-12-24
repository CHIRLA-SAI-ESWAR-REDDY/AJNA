"""One timed answer at a time, using the local single-worker capture service."""
import asyncio
import io
import logging
import time
import wave
from types import SimpleNamespace
from typing import Literal

from ...config import settings
from fastapi import APIRouter, HTTPException, Response, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from pymongo import ReturnDocument

from ...core.auth.security import create_ws_ticket, consume_ws_ticket
from ...core.fusion.timeline import align, camera_sample
from ...core.vision.live import CameraReview
from ...database import get_database
from ...models.user import User, UserRole
from ...repositories.user_repo import user_repo
from .assignments import Revision, candidate, collection, lookup, staff, view
from .websocket import StreamSession

router = APIRouter()
active = set()
live_expressions = {}


@router.get("/api/assignments/{uid}/live-expression")
async def live_expression(uid: str, user=staff):
    row = await collection().find_one({"id": uid, "owner_id": user.id, "mode": "live"},
                                      {"status": 1, "position": 1})
    if not row:
        raise HTTPException(404, "Assignment not found.")
    latest = live_expressions.get(uid)
    if (row["status"] != "started" or not latest or latest[1] != row["position"]
            or time.monotonic() - latest[0] > 3):
        return {"sample": None}
    return {"sample": latest[2], "question": latest[1] + 1}

log = logging.getLogger(__name__)


class Consent(Revision):
    consent: bool
    expressions: bool = False
    continuity: bool = False
    language: Literal["auto","en","te","hi"] = "auto"
    position: int = Field(ge=0, le=19)


def eligible(user):
    if user.role != UserRole.CANDIDATE:
        raise HTTPException(403, "Candidate login required.")


def match(uid, user, pos):
    return dict(id=uid, candidate_id=user.id, mode="live", status="started", position=pos)


@router.post("/api/assignments/{uid}/ticket")
async def ticket(uid: str, body: Consent, user: User = candidate):
    eligible(user)
    if not body.consent:
        raise HTTPException(422, "Confirm recording consent first.")
    now = time.time()
    query = match(uid, user, body.position)
    query.update(revision=body.revision, due={"$gt": now},
                 **{"$or": [{"until": None}, {"until": {"$gt": now}}]})
    row = await collection().find_one_and_update(query, {"$set": {"consented": now, "speech_language":body.language}})
    if not row:
        raise HTTPException(409, "Question closed or unavailable.")
    key = f"live:{uid}:{body.position}:{int(body.continuity)}"
    if body.expressions:
        key += ":expressions"
    return {"ticket": create_ws_ticket(user.id, key, "candidate", user.auth_session)}


class AnswerStream(StreamSession):
    def __init__(self, uid, socket, query, row):
        super().__init__(uid, socket)
        self.query = query
        self.origin = self.started
        self.config = SimpleNamespace(enable_audio=True, enable_video=True, reference_answer=None,
                                      mode=SimpleNamespace(value="interview"))
        self.audio = bytearray()
        self.bins = {}
        self.seq = 0
        self.consented = row["consented"]

    def load(self):
        super().load()
        self.camera = CameraReview(self.detector, self.continuity)
        if getattr(self, "expressions", False):
            from ...core.vision.expression import ExpressionReview
            self.camera.expression = ExpressionReview()

    async def video(self, data, stamp):
        signals = await asyncio.to_thread(self.camera.observe, data, time.time()-self.started)
        if getattr(self, "expressions", False):
            live_expressions[self.query["id"]] = (time.monotonic(), self.query["position"], signals.get("expression"))
        camera_sample(self.bins,self.counts["samples"],signals["state"])
        self.counts["frames"] += 1
        self.counts["no_face"] += int(signals["face_count"] == 0)
        self.counts["multiple"] += int(signals["face_count"] > 1)
        await self.emit("telemetry_update", signals, modality="vision", timestamp=stamp)

    async def save(self):
        if self.audio:
            await get_database().interview_audio.replace_one(
                {"run": self.key, "seq": self.seq},
                {"run": self.key, "seq": self.seq, "pcm": bytes(self.audio)}, upsert=True)
            self.seq += 1
            self.audio.clear()
        record = dict(camera_bins=self.bins, vision=self.camera.summary(), question=self.query["position"], started=self.started, consented=self.consented,
                      closed=self.finished, counts=self.counts.copy(), segments=self.segments,
                      asr=self.speech.transcriber.model is not None, chunks=self.seq)
        result = await collection().update_one(self.query, {"$set": {"runs."+self.key: record}})
        if not result.matched_count:
            raise RuntimeError("Question changed during capture")
        self.saved = time.monotonic()

    async def route_packet(self, packet):
        if len(packet) < 14 or int.from_bytes(packet[9:13], "big") != len(packet)-13:
            return
        if packet[0] == 2 and len(packet) <= 32013 and (len(packet)-13)%2 == 0:
            if self.counts["samples"] + (len(packet)-13)//2 > (time.time()-self.started+2)*16000:
                raise ValueError("Audio exceeds real-time rate")
            self.audio.extend(packet[13:])
        await super().route_packet(packet)


async def authorized(data):
    user = await user_repo.get_by_id(data["user_id"])
    return user if (user and user.is_active and user.role == UserRole.CANDIDATE
                    and user.auth_session and user.auth_session == data["auth_session"]) else None


@router.websocket("/ws/interview/{uid}/{pos}")
async def capture(socket: WebSocket, uid: str, pos: int, ticket: str, continuity: bool = False,
                  expressions: bool = False):
    key = f"live:{uid}:{pos}:{int(continuity)}" + (":expressions" if expressions else "")
    data = consume_ws_ticket(ticket, key)
    user = await authorized(data) if data else None
    if (not user or uid in active or socket.headers.get("origin") not in
            (None, *settings.cors_origins)):
        await socket.close(1008)
        return
    active.add(uid)
    stream = None
    try:
        query = match(uid, user, pos)
        row = await collection().find_one(query)
        if not row or not row.get("consented") or time.time() >= (row.get("until") or row["due"]):
            await socket.close(1008)
            return
        await socket.accept()
        stream = AnswerStream(uid, socket, query, row)
        stream.continuity = continuity
        stream.expressions = expressions
        language = row.get("speech_language", "auto")
        stream.speech_language = language
        await asyncio.to_thread(stream.load)
        stream.speech.transcriber.language_hint = None if language=="auto" else language
        now = time.time()
        until = row.get("until") or min(row["due"], now+row["seconds"])
        if now >= until or not await authorized(data):
            await socket.close(1008)
            return
        await collection().update_one(query, {"$set": {"until": until}})
        stream.started = time.time()
        stream.ready = True
        await stream.save()
        await socket.send_json(dict(type="auth_verified", session_id=uid, until=until, question=row["questions"][pos],
                                    transcription=stream.speech.transcriber.model is not None))
        checked = time.monotonic()
        while time.time() < until:
            try:
                packet = await asyncio.wait_for(socket.receive_bytes(), min(2, max(.01, until-time.time())))
            except asyncio.TimeoutError:
                packet = None
            if time.monotonic()-checked >= 2:
                if not await authorized(data):
                    await socket.close(1008)
                    return
                checked = time.monotonic()
            if time.time() >= until or packet == b"":
                break
            if packet:
                await stream.route_packet(packet)
        await stream.stop()
        await socket.send_json({"type": "saved"})
        await socket.close()
    except WebSocketDisconnect:
        pass
    except Exception:
        log.exception("Interview capture failed")
        try:
            await socket.close(1011)
        except RuntimeError:
            pass
    finally:
        try:
            if stream:
                await stream.stop()

        finally:
            live_expressions.pop(uid, None)
            active.discard(uid)
            if stream and hasattr(stream, "camera"):
                stream.camera.close()


@router.post("/api/assignments/{uid}/advance")
async def advance(uid: str, body: Revision, user: User = candidate):
    eligible(user)
    row = await lookup(uid, user)
    if row.get("mode") != "live" or row["status"] != "started":
        raise HTTPException(409, "No active interview.")
    pos = row["position"]
    runs = [r for r in row.get("runs", {}).values() if r["question"] == pos]
    if uid in active:
        raise HTTPException(409, "Capture is still saving. Try again shortly.")
    expired = time.time() >= (row.get("until") or row["due"])
    if not expired and not any(r["closed"] and r["counts"]["voiced"] and r["counts"]["frames"] for r in runs):
        raise HTTPException(409, "Check camera and microphone, then record a spoken answer.")
    if not runs and not row.get("runs"):
        raise HTTPException(409, "No capture saved. Contact your evaluator if the deadline passed.")
    final = pos+1 == row["total"] or time.time() >= row["due"]
    captured = any(r["closed"] and r["counts"]["voiced"] and r["counts"]["frames"] and r["chunks"] for r in runs)
    changes = {"position": pos+1, f"outcomes.{pos}":{"state":"recorded" if captured else "timed out",
                                                 "finished":time.time()}}
    if final:
        for remaining in range(pos+1,row["total"]):
            changes[f"outcomes.{remaining}"] = {"state":"not reached","finished":time.time()}
        changes.update(status="submitted", submitted=time.time())
    result = await collection().find_one_and_update(
        {**match(uid, user, pos), "revision": body.revision},
        {"$inc": {"revision": 1}, "$set": changes, "$unset": {"until": "", "consented": ""}},
        return_document=ReturnDocument.AFTER)
    if not result:
        raise HTTPException(409, "Reopen the interview to see its current question.")
    return view(result, user)


async def submitted_run(uid, key, user):
    row = await lookup(uid, user)
    run = row.get("runs", {}).get(key)
    if row["status"] not in ("submitted", "published") or not run or not run["chunks"]:
        raise HTTPException(404, "No submitted audio.")
    return run


async def read_pcm(key, run):
    data = bytearray()
    count = 0
    async for chunk in get_database().interview_audio.find({"run": key}).sort("seq", 1):
        if chunk["seq"] != count:
            raise HTTPException(409, "Incomplete recording.")
        data.extend(chunk["pcm"])
        count += 1
    if count != run["chunks"] or len(data) != run["counts"]["samples"]*2 or not data:
        raise HTTPException(409, "Incomplete recording.")
    return data


@router.get("/api/assignments/{uid}/audio/{key}")
async def playback(uid: str, key: str, user: User = staff):
    run = await submitted_run(uid, key, user)
    pcm = await read_pcm(key, run)
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        wav.writeframes(pcm)
    return Response(output.getvalue(), media_type="audio/wav", headers={"Cache-Control":"no-store"})


analysis_lock = asyncio.Lock()


@router.post("/api/assignments/{uid}/audio/{key}/analysis")
async def audio_analysis(uid: str, key: str, response: Response, refresh: bool = False, user: User = staff):
    from ...core.audio.recording import analyze

    response.headers["Cache-Control"] = "no-store"
    run = await submitted_run(uid, key, user)
    cache = get_database().audio_reviews
    async with analysis_lock:
        query = {"_id": key, "assignment": uid, "version": 2}
        saved = await cache.find_one(query)
        if saved and not refresh and "pitch_track" in saved["metrics"]:
            return saved["metrics"]
        pcm = await read_pcm(key, run)
        try:
            metrics = await asyncio.to_thread(analyze, pcm, run["segments"])
        except Exception as exc:
            log.exception("Audio review failed")
            raise HTTPException(503, "Analysis failed. Audio playback remains available.") from exc
        await cache.replace_one({"_id":key}, {**query, "metrics":metrics}, upsert=True)
        return metrics


class TranscriptRequest(BaseModel):
    language: Literal["auto","en","te","hi","mixed"] = "auto"
    refresh: bool = False
    reference: str | None = Field(default=None,max_length=20000)


@router.post("/api/assignments/{uid}/audio/{key}/transcript")
async def transcript_review(uid: str, key: str, body: TranscriptRequest,
                            response: Response, user: User = staff):
    from ...core.speech.review import compare, transcribe

    response.headers["Cache-Control"] = "no-store"
    run = await submitted_run(uid,key,user)
    cache = get_database().transcript_reviews
    query = {"_id":f"{key}:{body.language}", "assignment":uid, "version":1}
    async with analysis_lock:
        saved = await cache.find_one(query)
        if saved and not body.refresh:
            result = saved["transcript"]
        else:
            pcm = await read_pcm(key,run)
            try:
                result = await asyncio.to_thread(transcribe,pcm,body.language)
            except Exception as exc:
                log.warning("Offline transcript failed (%s)",type(exc).__name__)
                raise HTTPException(503,"Multilingual Whisper unavailable. Check the local tiny model.") from exc
            try:
                aligned = await asyncio.to_thread(align, pcm, run.get("camera_bins"), result)
                result["transitions"] = aligned["transitions"][:50]
            except Exception:
                log.warning("Temporal analysis unavailable for transcript")
            await cache.replace_one({"_id":query["_id"]},{**query,"transcript":result},upsert=True)
    if body.reference is not None:
        try:
            scores = await asyncio.to_thread(compare,body.reference,result["text"])
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
        return {**result,"errors":scores}
    return result


@router.get("/api/assignments/{uid}/audio/{key}/timeline")
async def timeline(uid: str, key: str, response: Response,
                   language: Literal["auto","en","te","hi","mixed"]="auto", user: User = staff):
    response.headers["Cache-Control"] = "no-store"
    run = await submitted_run(uid,key,user)
    saved = await get_database().transcript_reviews.find_one(
        {"_id":f"{key}:{language}","assignment":uid,"version":1})
    async with analysis_lock:
        pcm = await read_pcm(key,run)
        result = await asyncio.to_thread(align,pcm,run.get("camera_bins"),
                                         saved["transcript"] if saved else None)
    return result
