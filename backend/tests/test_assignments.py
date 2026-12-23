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

from eval_engine.api.routes import auth, assignments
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
    app.include_router(auth.router)
    app.include_router(assignments.router)
    try:
        with TestClient(app) as client:
            headers = {}
            for name in roles:
                response = client.post("/api/auth/login", json={"email":name+"@example.org", "password":password})
                headers[name] = {"Authorization":"Bearer "+response.json()["access_token"]}

            def call(name, method="GET", path="", data=None):
                return client.request(method, "/api/assignments"+path, headers=headers[name], json=data)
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
