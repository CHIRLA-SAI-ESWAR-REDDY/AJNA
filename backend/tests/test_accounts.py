"""Exercise real FastAPI endpoints, JWTs and bcrypt with isolated collections."""
from datetime import timedelta
from types import SimpleNamespace
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from eval_engine.api.routes import auth, accounts
from eval_engine.core.auth.security import create_access_token, decode_token, hash_password
from eval_engine.database.connection import db_manager
from eval_engine.models.user import User

PASSWORD = "long test password"
DETAILS = dict(email="alice@example.org", password=PASSWORD, full_name="Alice")


def matches(actual, want):
    if isinstance(want, dict):
        if "$in" in want:
            return actual in want["$in"]
        return actual is not None and actual > want["$gt"]
    return actual == want


class Collection(list):
    async def insert_one(self, row):
        self.append(row.copy())

    async def find_one(self, query, *args):
        return next((row.copy() for row in self if all(
            matches(row.get(k), v) for k, v in query.items())), None)

    async def find_one_and_update(self, query, updates, *args, return_document=False):
        before = await self.find_one(query)
        if before:
            row = self[self.index(before)]
            row.update(updates.get("$set", {}))
            for key in updates.get("$unset", {}):
                row.pop(key, None)
            return row.copy() if return_document else before

    async def update_one(self, *args):
        return SimpleNamespace(matched_count=bool(await self.find_one_and_update(*args)))

    def find(self, *args):
        return self

    def sort(self, *args):
        return self

    def limit(self, n):
        return self

    def skip(self, n):
        return self

    async def __aiter__(self):
        for row in self:
            yield row


class Database:
    def __init__(self):
        self.users = Collection()
        self.auth_events = Collection()

    def __getitem__(self, key):
        return getattr(self, key)


@pytest.fixture
def client(monkeypatch):
    db = Database()
    monkeypatch.setattr(db_manager, "db", db)
    app = FastAPI()
    app.include_router(auth.router)
    app.include_router(accounts.router)
    with TestClient(app) as c:
        c.db = db
        yield c


def header(tokens):
    return {"Authorization": "Bearer " + tokens["access_token"]}


def login(c, email=DETAILS["email"], password=PASSWORD):
    return c.post("/api/auth/login", json=dict(email=email, password=password)).json()


def test_rotation_expiry_and_logout(client):
    c = client
    assert c.post("/api/auth/register", json={**DETAILS, "role": "admin"}).status_code == 403
    first = c.post("/api/auth/register", json=DETAILS).json()
    headers = header(first)
    assert c.get("/api/admin/users", headers=headers).status_code == 403
    expired = create_access_token(decode_token(first["access_token"]), timedelta(seconds=-10))
    assert c.get("/api/auth/me", headers=header(dict(access_token=expired))).status_code == 401
    body = dict(refresh_token=first["refresh_token"])
    second = c.post("/api/auth/refresh", json=body).json()
    assert c.post("/api/auth/refresh", json=body).status_code == 401
    assert c.post("/api/auth/logout", headers=header(second)).status_code == 200
    assert c.get("/api/auth/me", headers=headers).status_code == 401
    assert c.post("/api/auth/refresh", json=dict(refresh_token=second["refresh_token"])).status_code == 401


def test_profile_and_replacement_login(client):
    c = client
    old = c.post("/api/auth/register", json=DETAILS).json()
    current = header(login(c))
    assert c.get("/api/auth/me", headers=header(old)).status_code == 401
    assert c.patch("/api/auth/me", headers=current, json={"full_name":"Bob"}).json()["full_name"] == "Bob"
    assert c.post("/api/auth/password", headers=current, json=dict(
        current_password=PASSWORD, new_password=PASSWORD+"2")).status_code == 200
    assert c.get("/api/auth/me", headers=current).status_code == 401
    assert login(c, password=PASSWORD+"2")["user"]["full_name"] == "Bob"


def test_admin_access_recovery_and_audit(client):
    c = client
    c.db.users.append(User(email="root@example.org", full_name="Root", role="admin",
                           hashed_password=hash_password(PASSWORD)).model_dump())
    admin = header(login(c, "root@example.org"))
    path = "/api/admin/users"
    created = c.post(path, headers=admin, json={**DETAILS, "role":"evaluator"}).json()
    url = path + "/" + created["id"]
    staff = header(login(c))
    assert c.get(path, headers=staff).status_code == 403
    assert c.post(url+"/recovery", headers=staff).status_code == 403
    assert "hashed_password" not in c.get(path, headers=admin).text
    assert c.patch(url, headers=admin, json={"role":"candidate"}).status_code == 200
    assert c.get("/api/auth/me", headers=staff).status_code == 401
    assert c.patch(url, headers=admin, json={"is_active":False}).status_code == 200
    assert "access_token" not in login(c)
    assert c.patch(url, headers=admin, json={"is_active":True}).status_code == 200
    body = dict(email=DETAILS["email"], new_password=PASSWORD+"3",
                code=c.post(url+"/recovery", headers=admin).json()["code"])
    c.db.users[-1]["reset_until"] = 0
    assert c.post("/api/auth/reset", json=body).status_code == 400
    body["code"] = c.post(url+"/recovery", headers=admin).json()["code"]
    assert c.post("/api/auth/reset", json=body).status_code == 200
    assert c.post("/api/auth/reset", json=body).status_code == 400
    assert login(c, password=PASSWORD+"3")["user"]["role"] == "candidate"
    events = c.get("/api/admin/account-events", headers=admin).text
    assert "password_reset" in events and PASSWORD not in events and body["code"] not in events
