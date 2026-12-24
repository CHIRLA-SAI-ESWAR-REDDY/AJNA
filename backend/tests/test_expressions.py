import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import cv2
import numpy as np
import pytest
from fastapi import HTTPException

from eval_engine.core.vision import expression as fer
from eval_engine.core.vision.live import CameraReview
from eval_engine.api.routes import interviews as routes


def test_real_weights_and_sampling(monkeypatch):
    monkeypatch.setenv("AJNA_EXPRESSION_HZ", "2")
    review = fer.ExpressionReview()
    assert review.net is not None
    pixels = np.random.default_rng(12).integers(0, 255, (130, 130, 3), dtype=np.uint8)
    eyes = [[40, 50], [80, 52]]
    sample = review.observe(pixels, eyes, 0)
    assert len(sample["probabilities"]) == 7
    assert sum(sample["probabilities"]) == pytest.approx(1, abs=.0001)
    assert review.observe(pixels, eyes, .1) == sample
    assert len(review.samples) == 1
    assert "label" not in review.observe(pixels, None, .2)
    assert review.previous is None
    assert review.observe(pixels, eyes, .3) is None
    monkeypatch.setattr(fer, "LIMIT", 1)
    review.observe(pixels, eyes, 1)
    assert review.truncated and len(review.samples) == 1 and sum(review.counts.values()) == 2


def test_no_face_no_prediction():
    camera = CameraReview(cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml"))
    frame = cv2.imencode(".jpg", np.zeros((180,240,3), np.uint8))[1].tobytes()
    assert "expression" not in camera.observe(frame, 0)
    camera.expression = fer.ExpressionReview()
    assert "label" not in camera.observe(frame, 1)["expression"]
    assert camera.summary()["expressions"]["samples"] == []
    camera.close()


def test_missing_or_corrupt_model(monkeypatch):
    monkeypatch.setattr(fer, "DIGEST", "invalid")
    review = fer.ExpressionReview()
    assert not review.summary()["available"]
    assert review.observe(None, None, 0) == {"status":"Unavailable"}


def test_owner_only_and_expiry(monkeypatch):
    database = AsyncMock()
    monkeypatch.setattr(routes, "collection", lambda: database)
    user = SimpleNamespace(id="reviewer")
    database.find_one.return_value = None
    with pytest.raises(HTTPException) as err:
        asyncio.run(routes.live_expression("test", user))
    assert err.value.status_code == 404
    assert database.find_one.call_args.args[0]["owner_id"] == user.id
    database.find_one.return_value = {"status":"started", "position":0}
    now = routes.time.monotonic()
    for when, pos, visible in [(now,0,True),(now-5,0,False),(now,1,False)]:
        monkeypatch.setitem(routes.live_expressions, "test", (when,pos,{"label":"Uncertain"}))
        response = asyncio.run(routes.live_expression("test", user))
        assert bool(response["sample"]) == visible


def test_consent_bound_to_ticket(monkeypatch):
    database = AsyncMock()
    monkeypatch.setattr(routes, "collection", lambda: database)
    monkeypatch.setattr(routes, "create_ws_ticket", lambda uid,key,*args:key)
    user = SimpleNamespace(id="student",role=routes.UserRole.CANDIDATE,auth_session="test")
    consent = routes.Consent(position=0, revision=1, consent=True)
    assert consent.expressions is False
    assert asyncio.run(routes.ticket("test", consent, user))["ticket"] == "live:test:0:0"
    consent.expressions = True
    assert asyncio.run(routes.ticket("test", consent, user))["ticket"] == "live:test:0:0:expressions"


def test_portrait_stream_and_saved_evidence(monkeypatch):
    from pathlib import Path
    import struct
    import time
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from eval_engine.api.routes import websocket

    frame = (Path(pytest.importorskip("matplotlib").get_data_path())/"sample_data/grace_hopper.jpg").read_bytes()
    row = dict(status="started", position=0, consented=time.time(), due=time.time()+120,
               seconds=60, questions=["Example question"])
    database = AsyncMock()
    database.find_one.return_value = row
    database.update_one.return_value = SimpleNamespace(matched_count=1)
    monkeypatch.setattr(routes, "collection", lambda: database)
    monkeypatch.setattr(routes, "consume_ws_ticket", lambda ticket,key: key == "live:test:0:0:expressions")
    monkeypatch.setattr(routes, "authorized", AsyncMock(return_value=SimpleNamespace(id="candidate")))

    def load(stream):
        stream.detector = cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml")
        stream.speech = SimpleNamespace(audio_buffer=[], shutdown=lambda: None, transcriber=SimpleNamespace(model=None))
    monkeypatch.setattr(websocket.StreamSession, "load", load)
    app = FastAPI()
    app.include_router(routes.router)
    with TestClient(app) as client:
        with client.websocket_connect("/ws/interview/test/0?ticket=test&expressions=1") as ws:
            assert ws.receive_json()["type"] == "auth_verified"
            ws.send_bytes(struct.pack(">BQI",1,1,len(frame))+frame)
            sample = ws.receive_json()["payload"]["expression"]
            assert len(sample["probabilities"]) == 7
            assert routes.live_expressions["test"][2] == sample
            ws.send_bytes(b"")
            assert ws.receive_json()["type"] == "saved"
    assert "test" not in routes.live_expressions
    saved = next(iter(database.update_one.call_args.args[1]["$set"].values()))
    assert saved["vision"]["expressions"]["samples"] == [sample]
