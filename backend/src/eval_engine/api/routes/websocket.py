import json
import asyncio
import logging
import struct
import time
from uuid import uuid4

import cv2
import numpy as np
from ...config import settings
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from .auth import check_session_access
from ...core.auth.security import consume_ws_ticket
from ...core.speech.speech_engine import SpeechEngine
from ...core.nlp.semantic_analyzer import SemanticAnalyzer
from ...database.connection import get_database
from ...events.event_bus import EventBus
from ...repositories.session_repo import session_repo
from ...repositories.evidence_repo import evidence_repo
from ...repositories.user_repo import user_repo

logger = logging.getLogger(__name__)
router = APIRouter()


class StreamSession:
    def __init__(self, session_id, websocket, event_bus=None, user_info=None):
        self.session_id = session_id
        self.websocket = websocket
        self.user_info = user_info or {}
        self.key = uuid4().hex
        self.started = time.time()
        self.counts = dict(frames=0, no_face=0, multiple=0, samples=0, voiced=0)
        self.run = 0
        self.previous = None
        self.saved = 0
        self.segments = []
        self.ready = False
        self.finished = False
        self.lock = asyncio.Lock()

    def load(self):
        self.detector = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        self.speech = (SpeechEngine(model_size="tiny") if getattr(self, "speech_language", None) in ("hi", "te")
                       else SpeechEngine())
        self.semantic = SemanticAnalyzer() if self.config.reference_answer else None

    async def start(self):
        record = await session_repo.get_session(self.session_id)
        self.config = record.config
        self.origin = record.started_at or self.started
        await asyncio.to_thread(self.load)
        current = await session_repo.get_session(self.session_id)
        if self.finished or not current or current.status.value != 'active':
            raise RuntimeError('Session closed during startup')
        self.ready = True
        await self.save()

    async def save(self):
        doc = dict(session_id=self.session_id, started=self.started, updated=time.time(),
                   closed=self.finished, counts=self.counts.copy(), segments=list(self.segments),
                   asr=self.speech.transcriber.model is not None)
        await get_database().capture_runs.replace_one({'_id': self.key}, doc, upsert=True)
        self.saved = time.monotonic()

    async def emit(self, kind, payload, **extra):
        await self.websocket.send_json(dict(type=kind, payload=payload, **extra))

    def detect(self, data):
        frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)
        if frame is None or self.detector.empty():
            raise ValueError('Video unavailable')
        return len(self.detector.detectMultiScale(frame, 1.15, 5, minSize=(40, 40)))

    async def video(self, data, stamp):
        n = await asyncio.to_thread(self.detect, data)
        self.counts['frames'] += 1
        self.counts['no_face'] += int(n == 0)
        self.counts['multiple'] += int(n > 1)
        condition = 'No face detected' if n == 0 else 'Multiple faces detected' if n > 1 else None
        self.run = self.run + 1 if condition == self.previous else 1
        self.previous = condition
        if self.run == 1:
            self.first = max(0, time.time() - self.origin)
        if condition and self.run == 10 and self.config.mode.value == 'proctoring':
            item = await evidence_repo.log_evidence(self.session_id, dict(
                id=uuid4().hex, modality='VISION', indicator=condition, severity='informational',
                timestamp_start=self.first, timestamp_end=max(self.first, time.time()-self.origin),
                supporting_signals=['10 consecutive processed frames', 'Review lighting and framing']))
            await self.emit('evidence_created', item)
        await self.emit('telemetry_update', {'face_count': n}, modality='vision', timestamp=stamp)

    async def speech_result(self, samples, active, notify=True):
        result = await asyncio.to_thread(self.speech.process, samples, active)
        text = result.get('text', '').strip()
        if not text:
            return
        segment = dict(seconds=round(self.counts["samples"] / 16000, 2), text=text)
        if self.semantic and self.semantic.model is not None:
            similarity = await asyncio.to_thread(self.semantic.compute_similarity, text, self.config.reference_answer)
            if np.isfinite(similarity):
                segment['similarity'] = round(similarity, 4)
        self.segments.append(segment)
        await self.save()
        if notify:
            await self.emit('transcription', segment)

    async def route_packet(self, data):
        if len(data) < 14:
            return
        kind, stamp, length = struct.unpack('>BQI', data[:13])
        if length != len(data)-13:
            return
        async with self.lock:
            if self.finished:
                return
            if kind == 1 and length <= 1000000 and self.config.enable_video:
                await self.video(data[13:], stamp)
            elif kind == 2 and length <= 32000 and length % 2 == 0 and self.config.enable_audio:
                pcm = np.frombuffer(data[13:], '<i2').astype(np.float32)/32768
                rms = float(np.std(pcm))
                active = rms >= 0.008
                self.counts['samples'] += len(pcm)
                if active:
                    self.counts['voiced'] += len(pcm)
                await self.speech_result(pcm, active)
                await self.emit('telemetry_update', dict(rms_energy=round(rms, 5), is_speech=active),
                                modality='audio_speech', timestamp=stamp)
            if time.monotonic() - self.saved >= 1:
                await self.save()

    async def stop(self):
        async with self.lock:
            if self.finished or not self.ready:
                self.finished = True
                return
            try:
                if self.speech.audio_buffer:
                    for _ in range(4):
                        await self.speech_result(np.empty(0, np.float32), False, False)
            finally:
                self.speech.shutdown()
                self.finished = True
                try:
                    await self.save()
                except Exception:
                    self.finished = False
                    raise


class ConnectionManager:
    """Manages all active WebSocket connections and sessions."""
    def __init__(self):
        self.active_connections: dict[str, StreamSession] = {}

    async def connect(
        self,
        session_id: str,
        websocket: WebSocket,
        event_bus: EventBus | None = None,
        user_info: dict | None = None
    ) -> StreamSession:
        await websocket.accept()
        if session_id in self.active_connections:
            await websocket.close(code=1008)
            raise WebSocketDisconnect(code=1008)
        session = StreamSession(session_id, websocket, event_bus=event_bus, user_info=user_info)
        self.active_connections[session_id] = session
        try:
            await session.start()

            # Send initial authentication handshake confirmation
            auth_payload = {
                "type": "auth_verified",
                "session_id": session_id,
                "user": session.user_info,
                "status": "authenticated", "transcription": session.speech.transcriber.model is not None
            }
            await websocket.send_text(json.dumps(auth_payload))
        except BaseException:
            await self.disconnect(session_id)
            raise
        return session

    async def disconnect(self, session_id: str):
        session = self.active_connections.get(session_id)
        if session:
            try:
                await session.stop()
            finally:
                if self.active_connections.get(session_id) is session:
                    del self.active_connections[session_id]

    def get_session(self, session_id: str) -> StreamSession | None:
        return self.active_connections.get(session_id)

manager = ConnectionManager()

@router.websocket("/ws/{session_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    session_id: str,
    ticket: str | None = None,
    token: str | None = None
):
    headers = getattr(websocket, 'headers', None)
    from collections.abc import Mapping
    if isinstance(headers, Mapping) and headers.get('origin') not in (None, *settings.cors_origins):
        await websocket.close(code=1008)
        return
    data = consume_ws_ticket(ticket, session_id) if ticket else None
    if not data or not data.get("auth_session"):
        await websocket.close(code=1008)
        return
    user_id = data["user_id"]
    user = None
    if user_id:
        try:
            user = await user_repo.get_by_id(user_id)
        except Exception:
            logger.warning("Stream account lookup unavailable")
    if not user or not user.is_active or user.auth_session != data["auth_session"] or user.role.value not in ("admin", "evaluator"):
        await websocket.close(code=1008)
        return
    user_info = {"id": user.id, "email": user.email,
                 "name": user.full_name, "role": user.role.value}

    # A second connection must not replace a running stream.
    if session_id in manager.active_connections:
        await websocket.close(code=1008)
        return
    try:
        await check_session_access(session_id, user, active_only=True)
    except HTTPException as exc:
        await websocket.close(code=1011 if exc.status_code == 503 else 1008)
        return

    event_bus = getattr(websocket.app.state, "event_bus", None)
    try:
        session = await manager.connect(session_id, websocket, event_bus=event_bus, user_info=user_info)
    except WebSocketDisconnect:
        return
    except Exception:
        logger.exception("Capture initialization failed")
        await websocket.close(code=1011, reason="Capture initialization failed")
        return
    try:
        checked = time.monotonic()
        while True:
            packet = await websocket.receive_bytes()
            if time.monotonic() - checked >= 2:
                current = await user_repo.get_by_id(user.id)
                if not current or not current.is_active or current.auth_session != user.auth_session or current.role != user.role:
                    await websocket.close(code=1008)
                    break
                checked = time.monotonic()
            await session.route_packet(packet)
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("Capture processing failed")
        try:
            await websocket.close(code=1011, reason="Capture failed. Check storage and models.")
        except RuntimeError:
            pass
    finally:
        await manager.disconnect(session_id)

