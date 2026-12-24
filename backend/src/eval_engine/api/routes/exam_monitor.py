"""Consent-based exam observations. No raw media persistence or automatic sanctions."""
import asyncio
import logging
import math
import time
from uuid import uuid4

import cv2
import numpy as np
from ...config import settings
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from ...core.auth.security import create_ws_ticket, consume_ws_ticket
from ...core.vision.live import CameraReview
from .assignments import candidate, collection
from .interviews import authorized, eligible

router = APIRouter()
active = set()


class Permission(BaseModel):
    consent: bool


def scope(uid, user):
    return {"id": uid, "candidate_id": user.id, "mode": "exam", "status": "started",
            "due": {"$gt": time.time()}}


@router.post("/api/assignments/{uid}/monitor")
async def ticket(uid: str, body: Permission, user=candidate):
    eligible(user)
    if not body.consent:
        raise HTTPException(422, "Permission required.")
    if not await collection().find_one(scope(uid, user), {"id": 1}):
        raise HTTPException(404, "No active exam.")
    return {"ticket": create_ws_ticket(user.id, "exam:"+uid, "candidate", user.auth_session)}


class Observations:
    def __init__(self):
        self.pending = {}
        self.frames = self.samples = 0
        self.buffer = bytearray()
        self.level = None
        self.camera = None

    def observe(self, channel, label, now, signals):
        prior = self.pending.get(channel)
        if not label:
            self.pending.pop(channel, None)
            return None
        if not prior or prior["kind"] != label or now-prior["end"] > 2:
            self.pending[channel] = dict(id=str(uuid4()), kind=label, source=channel,
                                         at=now, end=now, observations=1, signals=signals)
            return None
        prior.update(end=now, observations=prior["observations"]+1, signals=signals)
        elapsed = now-prior["at"]
        if elapsed < 1.5:
            return None
        first = "duration" not in prior
        if not first and elapsed-prior["duration"] < 2:
            return None
        prior["duration"] = round(elapsed, 2)
        return first, prior.copy()

    def audio(self, data, now):
        self.samples += len(data)//2
        self.buffer.extend(data)
        if len(self.buffer) < 16000:
            return None
        x = np.frombuffer(bytes(self.buffer), dtype="<i2").astype(float)/32768
        self.buffer.clear()
        self.level = round(20*math.log10(max(1e-6, float(np.sqrt(np.mean(x*x))))), 1)
        clipped = round(float(np.mean(np.abs(x) > .99)), 4)
        label = "Microphone clipping" if clipped >= .02 else "Elevated audio level" if self.level > -18 else None
        return self.observe("microphone", label, now, {"dbfs": self.level, "clipped": clipped})


def camera():
    detector = cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml")
    return CameraReview(detector, False)


async def record(uid, user, result):
    first, event = result
    query = scope(uid, user)
    if first:
        query["events.199"] = {"$exists": False}
        update = {"$push": {"events": event}}
    else:
        query["events.id"] = event["id"]
        update = {"$set": {"events.$": event}}
    saved = await collection().update_one(query, update)
    if not saved.matched_count:
        await collection().update_one(scope(uid, user), {"$set": {"monitor_limited": True}})


@router.websocket("/ws/exam/{uid}")
async def monitor(socket: WebSocket, uid: str, ticket: str):
    data = consume_ws_ticket(ticket, "exam:"+uid)
    user = await authorized(data) if data else None
    if not user or uid in active or socket.headers.get("origin") not in (
            None, "http://localhost:5173", "http://127.0.0.1:5173"):
        await socket.close(1008)
        return
    active.add(uid)
    detector = None
    state = Observations()
    try:
        row = await collection().find_one(scope(uid, user), {"due": 1})
        if not row:
            await socket.close(1008)
            return
        await socket.accept()
        detector = await asyncio.to_thread(camera)
        start = time.time()
        if not (await collection().update_one(scope(uid, user), {
                "$set": {"monitor_consent": start}, "$inc": {"monitor_sessions": 1}})).matched_count:
            await socket.close(1008)
            return
        await socket.send_json(dict(type="auth_verified", session_id=uid, until=row["due"]))
        last_check = last_frame = total_samples = 0
        while time.time() < row["due"]:
            try:
                packet = await asyncio.wait_for(socket.receive_bytes(), 1)
            except asyncio.TimeoutError:
                packet = None
            now = time.time()
            if now >= row["due"] or packet == b"":
                break
            if now-last_check >= 1:
                if not await authorized(data):
                    break
                status = await collection().update_one(scope(uid, user), {
                    "$set": {"monitor_last": now}, "$inc": {"monitor_frames": state.frames,
                                                            "monitor_samples": state.samples}})
                if not status.matched_count:
                    break
                state.frames = state.samples = 0
                last_check = now
                await socket.send_json(dict(type="signal", camera=state.camera, level=state.level))
            if packet is None:
                continue
            if len(packet)<14 or len(packet)-13 != int.from_bytes(packet[9:13],"big"):
                break
            if packet[0]==1 and len(packet)<=300013:
                if now-last_frame < .35:
                    continue
                last_frame = now
                signals = await asyncio.to_thread(detector.observe, packet[13:], now-start)
                state.frames += 1
                state.camera = signals.pop("state")
                result = state.observe("camera", None if state.camera=="Clear" else state.camera, now, signals)
            elif packet[0]==2 and len(packet)<=32013 and len(packet)%2:
                total_samples += (len(packet)-13)//2
                if total_samples > (now-start+2)*16000:
                    break
                result = state.audio(packet[13:], now)
            else:
                break
            if result:
                await record(uid, user, result)
        await socket.close(1008)
    except WebSocketDisconnect:
        pass
    except Exception:
        logging.exception("Exam monitoring interrupted")
        try:
            await socket.close(1011)
        except RuntimeError:
            pass
    finally:
        active.discard(uid)
        if detector:
            detector.close()
