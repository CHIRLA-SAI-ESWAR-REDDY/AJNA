"""Run against a temporary, loopback-only MongoDB, never the user's database."""
import shutil
import socket
import subprocess
import time
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from motor.motor_asyncio import AsyncIOMotorClient

from eval_engine.api.routes import auth, assignments, interviews
from eval_engine.database.collections import create_indexes
from eval_engine.database.connection import db_manager
from eval_engine.models.user import User
from eval_engine.core.auth.security import hash_password


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    binary = shutil.which("mongod") or next(Path("C:/Program Files/MongoDB/Server").glob("*/bin/mongod.exe"), None)
    if not binary:
        pytest.skip("Install MongoDB to run assignment integration tests")
    folder = tmp_path_factory.mktemp("assignments")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    proc = subprocess.Popen([str(binary), "--dbpath", str(folder), "--bind_ip", "127.0.0.1",
                             "--port", str(port), "--logpath", str(folder/"test.log")],
                            stdout=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    password = "temporary integration password"
    roles = {"amy":"candidate", "ben":"candidate", "sam":"evaluator", "jay":"evaluator", "pat":"admin"}

    @asynccontextmanager
    async def lifespan(app):
        mongo = AsyncIOMotorClient("127.0.0.1", port, serverSelectionTimeoutMS=15000)
        old = db_manager.db
        try:
            await mongo.admin.command("ping")
            assert proc.poll() is None
            db_manager.db = mongo.assignment_tests
            await create_indexes()
            hashed = hash_password(password)
            for name, role in roles.items():
                await db_manager.db.users.insert_one(User(
                    email=name+"@example.org", full_name=name, role=role, hashed_password=hashed).model_dump())
            yield
        finally:
            db_manager.db = old
            mongo.close()

    app = FastAPI(lifespan=lifespan)
    from eval_engine.api.routes import admin, exam_monitor
    app.include_router(exam_monitor.router)
    from eval_engine.main import database_unavailable
    from pymongo.errors import ConnectionFailure
    app.add_exception_handler(ConnectionFailure, database_unavailable)
    app.include_router(admin.router)
    app.include_router(auth.router)
    app.include_router(assignments.router)
    app.include_router(interviews.router)
    try:
        with TestClient(app) as client:
            headers = {}
            for name in roles:
                response = client.post("/api/auth/login", json={"email":name+"@example.org", "password":password})
                headers[name] = {"Authorization":"Bearer "+response.json()["access_token"]}

            def call(name, method="GET", path="", data=None):
                return client.request(method, "/api/assignments"+path, headers=headers[name], json=data)
            call.admin = lambda name, path, body=None: client.request(
                "GET" if body is None else "POST", "/api/admin/"+path, headers=headers[name], json=body)
            call.http = client.request
            call.port = port
            call.portal = client.portal
            call.socket = client.websocket_connect
            yield call
    finally:
        proc.terminate()
        proc.wait(timeout=15)


def schedule(title):
    return dict(title=title, questions=["Explain a queue.", "Give an example."],
                emails=["amy@example.org", "ben@example.org"], due=time.time()+3600)


def test_shared_assessment_and_publication(api):
    body = schedule("Queues")
    assert api("amy","POST","",body).status_code == 403
    group = api("sam","POST","",body).json()["assessment_id"]
    rows = [r for r in api("sam").json() if r["assessment_id"] == group]
    assert len(rows) == 2
    for name in ("amy","ben"):
        path = "/"+next(r["id"] for r in rows if r["email"].startswith(name))
        assert api("jay","GET",path).status_code == 404
        assert api("ben" if name=="amy" else "amy","GET",path).status_code == 404
        assert "questions" not in api(name,"GET",path).json()
        assert api("pat","POST",path+"/start",{"revision":0}).status_code == 403
        assert api(name,"POST",path+"/start",{"revision":0}).json()["questions"] == body["questions"]
        draft = dict(revision=1, answers=["FIFO",""])
        assert api(name,"PUT",path+"/answers",draft).status_code == 200
        assert "answers" not in api("sam","GET",path).json()
        assert api(name,"GET",path).json()["answers"] == draft["answers"]
        assert api(name,"PUT",path+"/answers",draft).status_code == 409
        draft.update(revision=2,submit=True)
        assert api(name,"PUT",path+"/answers",draft).status_code == 422
        draft["answers"][1] = name+" at a ticket counter"
        assert api(name,"PUT",path+"/answers",draft).json()["status"] == "submitted"
        assert api(name,"PUT",path+"/answers",draft).status_code == 409
        review = dict(revision=3,score=85,feedback="Clear example, "+name)
        assert api("jay","PUT",path+"/review",review).status_code == 409
        assert api(name,"PUT",path+"/review",review).status_code == 403
        assert api("sam","GET",path).json()["answers"] == draft["answers"]
        assert api("sam","PUT",path+"/review",review).status_code == 200
        assert "review" not in api(name,"GET",path).json()
        assert all("review" not in row for row in api(name).json())
        review.update(revision=4,publish=True)
        assert api("sam","PUT",path+"/review",review).status_code == 200
        assert api(name,"GET",path).json()["review"]["feedback"] == review["feedback"]
        assert api("sam","PUT",path+"/review",review).status_code == 409


def test_scheduling_and_invalid_candidates(api):
    body = schedule("Scheduled")
    assert api("sam","POST","",{**body,"due":1}).status_code == 422
    assert api("sam","POST","",{**body,"emails":["amy@example.org","jay@example.org"]}).status_code == 422
    assert not any(r["title"]=="Scheduled" for r in api("amy").json())
    body["opens"] = time.time()+600
    group = api("sam","POST","",body).json()["assessment_id"]
    path = "/"+next(r["id"] for r in api("amy").json() if r["assessment_id"]==group)
    assert api("amy","POST",path+"/start",{"revision":0}).status_code == 409


def test_deadline_during_attempt(api, monkeypatch):
    body = schedule("Deadline")
    group = api("sam","POST","",body).json()["assessment_id"]
    path = "/"+next(r["id"] for r in api("amy").json() if r["assessment_id"]==group)
    assert api("amy","POST",path+"/start",{"revision":0}).status_code == 200
    monkeypatch.setattr(assignments, "time", SimpleNamespace(time=lambda: body["due"]))
    answers = dict(revision=1, answers=["one", "two"], submit=True)
    assert api("amy","PUT",path+"/answers",answers).status_code == 409
    assert api("amy","GET",path).json()["status"] == "started"


def test_live_capture(api):
    import struct
    import cv2
    import numpy as np
    body = dict(schedule("Interview"), mode="live", seconds=90)
    group = api("sam","POST","",body).json()["assessment_id"]
    uid = next(r["id"] for r in api("amy").json() if r["assessment_id"] == group)
    path = "/"+uid
    row = api("amy","POST",path+"/start",{"revision":0}).json()
    assert row["questions"] == []
    consent = dict(revision=1, position=0, consent=True)
    assert api("ben","POST",path+"/ticket",consent).status_code == 409
    assert api("amy","POST",path+"/ticket",dict(consent,consent=False)).status_code == 422
    assert api("amy","POST",path+"/advance",{"revision":1}).status_code == 409
    assert api("amy","PUT",path+"/answers",dict(revision=1,answers=["a","b"],submit=True)).status_code == 409
    frame = cv2.imencode(".jpg",np.zeros((120,160,3),dtype=np.uint8))[1].tobytes()
    audio = np.array([1200,-1200]*4000,dtype="<i2").tobytes()
    for pos in [0,0,1]:
        consent.update(position=pos, revision=pos+1, continuity=bool(pos))
        ticket = api("amy","POST",path+"/ticket",consent).json()["ticket"]
        with api.socket(f"/ws/interview/{uid}/{pos}?continuity={pos}&ticket={ticket}") as ws:
            ready = ws.receive_json()
            assert ready["type"] == "auth_verified"
            assert ready["question"] == body["questions"][pos]
            if pos == 0 and "until" in row:
                assert row["until"] == ready["until"]
            for kind, payload in [(1,frame),(2,audio)]:
                ws.send_bytes(struct.pack(">BQI",kind,1,len(payload))+payload)
                assert ws.receive_json()["type"] == "telemetry_update"
            ws.send_bytes(b"")
            while ws.receive_json()["type"] != "saved":
                pass
        if "until" not in row and pos==0:
            row = api("amy","GET",path).json()
            assert "runs" not in api("sam","GET",path).json()
            continue
        row = api("amy","POST",path+"/advance",{"revision":pos+1}).json()
    assert row["status"] == "submitted" and len(row["runs"]) == 3
    review_url = path+"/answers/0/review"
    guide = {"source":"en","reference":"Expected","concepts":["FIFO"]}
    assert api("sam","POST",review_url,guide).status_code==409
    assert api("ben","POST",review_url,guide).status_code==403
    assert api("jay","POST",review_url,guide).status_code==404
    for key, run in row["runs"].items():
        assert run["vision"]["continuity"] == bool(run["question"])
        assert "events" in run["vision"]
        assert run["closed"] and run["counts"]["frames"] == 1
        url = path+"/audio/"+key
        assert api("jay","GET",url).status_code == 404
        assert api("amy","GET",url).status_code == 403
        wav = api("sam","GET",url).content
        timeline = url+"/timeline"
        assert api("amy","GET",timeline).status_code==403
        assert api("jay","GET",timeline).status_code==404
        evidence = api("sam","GET",timeline).json()
        assert evidence["windows"][0]["frames"]==1 and not evidence["transcript_available"]
        analysis = url+"/analysis"
        assert api("amy","POST",analysis).status_code == 403
        assert api("jay","POST",analysis).status_code == 404
        result = api("sam","POST",analysis)
        assert result.status_code == 200, result.text
        assert result.json()["duration"] == .5
        assert result.json()["rms_dbfs"] == -28.73
        assert api("sam","POST",analysis).json() == result.json()
        assert api("pat","POST",analysis+"?refresh=true").status_code == 200
        assert wav.startswith(b"RIFF") and wav[44:] == audio

    assert api("amy","GET",path+"/overview").status_code==403
    assert api("jay","GET",path+"/overview").status_code==404
    summary = api("sam","GET",path+"/overview").json()
    assert summary["recorded"]==2 and summary["seconds"]==1.5
    assert summary["questions"][0]["analyzed"]==2
    assert summary["questions"][1]["outcome"]=="recorded"
    report = path+"/interview-report"
    assert api("amy","GET",report).status_code==404
    review = dict(revision=row["revision"],feedback="Overall feedback",score=82,publish=True)
    assert api("sam","PUT",path+"/review",review).status_code==422
    review.update(items=[dict(rating="Strong",comment="Clear reasoning"),{}],publish=False)
    saved = api("sam","PUT",path+"/review",review).json()
    assert saved["review"]["items"][0]["rating"]=="Strong"
    assert "review" not in api("amy","GET",path).json()
    review.update(revision=saved["revision"],publish=True)
    assert api("sam","PUT",path+"/review",review).status_code==422
    review["items"][1]=dict(rating="Satisfactory",comment="Add detail")
    assert api("sam","PUT",path+"/review",review).status_code==200
    assert api("sam","PUT",path+"/review",review).status_code==409
    assert api("ben","GET",report).status_code==404
    published = api("amy","GET",report).json()
    assert published["questions"][1]["feedback"]=="Add detail"
    assert published["score"]==82 and len(published["questions"])==2
    assert not {"runs","decision","reviewer","email","reference"} & published.keys()


def test_local_whisper_recording(api):
    import os
    import wave
    import struct
    filename = os.environ.get("AJNA_TEST_SPEECH")
    if not filename:
        pytest.skip("Set AJNA_TEST_SPEECH to a 16kHz mono PCM WAV saying first in first out")
    body = dict(schedule("Speech"), mode="live", questions=["Describe FIFO"])
    group = api("sam","POST","",body).json()["assessment_id"]
    uid = next(r["id"] for r in api("amy").json() if r["assessment_id"] == group)
    path = "/"+uid
    api("amy","POST",path+"/start",{"revision":0})
    consent = dict(revision=1,position=0,consent=True)
    ticket = api("amy","POST",path+"/ticket",consent).json()["ticket"]
    with api.socket(f"/ws/interview/{uid}/0?ticket={ticket}") as ws, wave.open(filename) as source:
        assert ws.receive_json()["transcription"]
        assert (source.getframerate(),source.getnchannels(),source.getsampwidth()) == (16000,1,2)
        import cv2
        import numpy as np
        frame = cv2.imencode(".jpg",np.zeros((120,160,3),dtype=np.uint8))[1].tobytes()
        ws.send_bytes(struct.pack(">BQI",1,1,len(frame))+frame)
        assert ws.receive_json()["type"] == "telemetry_update"
        while chunk := source.readframes(1600):
            ws.send_bytes(struct.pack(">BQI",2,1,len(chunk))+chunk)
            while ws.receive_json()["type"] != "telemetry_update":
                pass
            time.sleep(.1)
        ws.send_bytes(b"")
        while ws.receive_json()["type"] != "saved":
            pass
    run = next(iter(api("amy","GET",path).json()["runs"].values()))
    text = " ".join(s["text"] for s in run["segments"]).lower()
    assert "first" in text and "out" in text, text
    key = next(iter(api("amy","GET",path).json()["runs"]))
    url = path+"/audio/"+key+"/transcript"
    assert api("sam","POST",url,{}).status_code == 404
    assert api("amy","POST",path+"/advance",{"revision":1}).status_code == 200
    assert api("amy","POST",url,{}).status_code == 403
    assert api("jay","POST",url,{}).status_code == 404
    assert api("sam","POST",url,{"language":"bad"}).status_code == 422
    response = api("sam","POST",url,{"language":"en"})
    assert response.status_code==200, response.text
    data=response.json()
    assert data["segments"] and "first" in data["text"].lower()
    for seg in data["segments"]:
        assert seg["words"]
        for word in seg["words"]:
            assert 0 <= word["confidence"] <= 1
            if word["start"] is not None:
                assert 0 <= word["start"] < word["end"] <= source.getnframes()/16000+.001
    matching = api("sam","POST",url,{"language":"en","reference":data["text"]}).json()
    assert matching["errors"]["wer"]["percent"]==0
    fusion=api("sam","GET",path+"/audio/"+key+"/timeline?language=en").json()
    assert fusion["transcript_available"] and fusion["camera_available"]
    assert any("first" in w["text"].lower() for w in fusion["windows"])
    report = api("sam","POST",path+"/answers/0/review",
                 {"source":"en","reference":"First in first out","concepts":["first"]})
    assert report.status_code == 200, report.text
    assert report.json()["answer"] == data["text"]
    assert "errors" not in api("pat","POST",url,{"language":"en"}).json()


def test_timed_exam(api, monkeypatch):
    question = dict(prompt="Choose two", options=["1", "2"], correct="2")
    assert api("amy", "GET", "/bank").status_code == 403
    assert api("sam", "POST", "/bank", dict(question, correct="3")).status_code == 422
    ids = [api("sam", "POST", "/bank", q).json()["id"]
           for q in [question, dict(prompt="Explain your answer")]]
    exam = dict(schedule("Numbers"), mode="exam", questions=[], bank_ids=ids, minutes=1)
    assert api("jay", "POST", "", exam).status_code == 422
    group = api("sam", "POST", "", exam).json()["assessment_id"]
    row = next(r for r in api("amy").json() if r["assessment_id"] == group)
    path = "/" + row["id"]
    assert "keys" not in row and "options" not in api("amy", "GET", path).json()
    active = api("amy", "POST", path+"/start", dict(revision=0)).json()
    assert active["due"] == active["started"] + 60
    assert "keys" not in active and active["options"] == [["1", "2"], []]
    assert api("amy", "POST", path+"/events", dict(kind="hidden")).is_success
    draft = dict(revision=1, answers=["3", "Explanation"])
    assert api("amy", "PUT", path+"/answers", draft).status_code == 422
    draft["answers"][0] = "2"
    assert api("amy", "PUT", path+"/answers", draft).is_success
    assert "answers" not in api("sam", "GET", path).json()
    monkeypatch.setattr(assignments, "time", SimpleNamespace(time=lambda: active["due"]))
    assert api("amy", "PUT", path+"/answers", dict(draft, revision=2)).status_code == 409
    result = api("sam", "GET", path).json()
    assert result["automatic"] and result["answers"] == draft["answers"]
    assert result["keys"] == ["2", None] and result["revision"] == 3
    event = path+"/events/"+result["events"][0]["id"]
    reason = dict(reason="Interrupted")
    assert api("jay", "PUT", event, reason).status_code == 409
    assert api("sam", "PUT", event, reason).is_success
    assert api("sam", "PUT", event, reason).status_code == 409
    assert api("sam", "PUT", path+"/review", dict(revision=3, score=90, feedback="Good", publish=True)).is_success
    report = api("amy", "GET", path).json()
    assert report["review"]["score"] == 90 and "events" not in report and "keys" not in report


def test_communication(api):
    body = dict(schedule("Speech"), mode="live", native_language="te")
    assert api("sam", "POST", "", body).status_code == 422
    body["questions"] = ["Read", "Discuss", "Read English", "Discuss English"]

    async def seed(uid, submitted):
        db = db_manager.db
        run = dict(question=0, closed=True, chunks=1,
                   counts=dict(samples=32000, frames=1, voiced=1))
        await db.assignments.update_one({"id":uid}, {"$set":dict(
            status="submitted", submitted=submitted, runs={uid:run})})
        await db.transcript_reviews.insert_one(dict(
            _id=uid+":te", assignment=uid, version=1, transcript={"text":"one two three"}))

    for attempt in (1, 2):
        group = api("sam", "POST", "", body).json()["assessment_id"]
        uid = next(r["id"] for r in api("amy").json() if r["assessment_id"] == group)
        api.portal.call(seed, uid, attempt)
        path = "/"+uid
        progress = path+"/communication"
        assert api("amy","GET",progress).status_code == 404
        assert api("jay","GET",progress).status_code == 404
        items = [dict(rating="Insufficient evidence",comment="Missing audio",pronunciation="Unavailable")
                 for _ in range(4)]
        items[0] = dict(rating="Strong",comment="Clear words")
        review = dict(score=50, feedback="Practice", items=items, revision=0, publish=True)
        assert api("sam","PUT",path+"/review",review).status_code == 422
        items[0]["pronunciation"] = "Clear"
        items[1]["pronunciation"] = "Clear"
        assert api("sam","PUT",path+"/review",review).status_code == 422
        items[1]["pronunciation"] = "Unavailable"
        assert api("sam","PUT",path+"/review",review).is_success
        assert api("ben","GET",progress).status_code == 404
        sessions = api("amy","GET",progress).json()
        assert len(sessions) == attempt
        tasks = sessions[0]["tasks"]
        assert tasks[0]["wpm"] == 90 and tasks[1]["wpm"] is None
        assert tasks[3]["task"] == "English spontaneous speech"
        assert "one two three" not in str(sessions)
        report = api("amy","GET",path+"/interview-report").json()
        assert report["questions"][0]["pronunciation"] == "Clear"
        assert "frames 1" in report["questions"][0]["observations"][0]
        assert "one two three" not in str(report)


def test_reports_and_corrections(api):
    group = api("sam", "POST", "", schedule("Results")).json()["assessment_id"]
    uid = next(r["id"] for r in api("amy").json() if r["assessment_id"] == group)
    path = "/" + uid
    report = path + "/report"
    history = "/reports/history"
    api("amy", "POST", path+"/start", dict(revision=0))
    api("amy", "PUT", path+"/answers", dict(revision=1, answers=["private", "example"], submit=True))
    review = dict(revision=2, score=60, feedback="Draft")
    assert api("sam","PUT",path+"/review",review).is_success
    for name in ("sam","amy"):
        assert api(name,"GET",report).status_code == 404
        assert uid not in api(name,"GET",history).text
    review.update(revision=3, publish=True, feedback="Final")
    assert api("sam","PUT",path+"/review",review).is_success
    correction = dict(revision=4, score=78, reason="Private calculation error")
    for name in ("ben","jay"):
        assert api(name,"GET",report).status_code == 404
        assert uid not in api(name,"GET",history).text
    for name,code in [("amy",403),("jay",404)]:
        assert api(name,"PUT",path+"/correction",correction).status_code == code
    assert api("sam","PUT",path+"/correction",dict(correction,reason=" ")).status_code == 422
    saved = api("sam","PUT",path+"/correction",correction).json()
    assert saved["corrections"][0]["previous"] == 60
    assert saved["corrections"][0]["reason"] == correction["reason"]
    assert api("sam","PUT",path+"/correction",correction).status_code == 409
    for url in (path, history, report, ""):
        assert correction["reason"] not in api("amy","GET",url).text
    result = api("amy","GET",report)
    assert result.headers["cache-control"] == "no-store"
    assert result.json()["score"] == 78 and result.json()["feedback"] == "Final"
    assert "private" not in result.text and "reviewer" not in result.text
    for name in ("amy","sam","pat"):
        row = next(r for r in api(name,"GET",history).json()["rows"] if r["id"] == uid)
        assert row["review"] == {"score":78}
        assert ("email" in row) == (name != "amy")
