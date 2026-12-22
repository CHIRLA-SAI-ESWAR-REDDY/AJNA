"""HTTP contract checks. Run after installing the backend dev dependencies."""
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from eval_engine.main import app
from eval_engine.api.routes.auth import get_current_user
from eval_engine.api.routes.sessions import session_repo
from eval_engine.models.user import User, UserRole


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.addCleanup(app.dependency_overrides.clear)

    def identify(self, role, uid="staff"):
        user = User(id=uid, email="test@example.org", full_name="Test", hashed_password="", role=role)
        app.dependency_overrides[get_current_user] = lambda: user

    def test_denials(self):
        for path in ["/api/admin/config", "/api/sessions", "/api/sessions/a/report"]:
            self.assertEqual(self.client.get(path).status_code, 401)
        self.identify(UserRole.CANDIDATE)
        for path in ["/api/admin/config", "/api/sessions", "/api/sessions/a/report"]:
            self.assertEqual(self.client.get(path).status_code, 403)

    def test_staff_signup(self):
        for role in ["admin", "evaluator"]:
            response = self.client.post("/api/auth/register", json={
                "email": "test@example.org", "full_name": "Test", "password": "test-only", "role": role
            })
            self.assertEqual(response.status_code, 403)

    def test_cross_owner_denials(self):
        self.identify(UserRole.EVALUATOR, "other")
        db = AsyncMock()
        db.find_one.return_value = None
        with patch("eval_engine.api.routes.auth.get_sessions_collection", return_value=db):
            for suffix in ["", "/notes", "/rubric", "/evidence", "/events", "/telemetry", "/report"]:
                self.assertEqual(self.client.get("/api/sessions/a" + suffix).status_code, 404)
            for suffix in ["/start", "/stop"]:
                self.assertEqual(self.client.post("/api/sessions/a" + suffix).status_code, 404)
            self.assertEqual(self.client.post("/api/auth/ws-ticket", json={"session_id": "a"}).status_code, 404)
            db.find_one.assert_awaited_with({"id": "a", "status": "active", "owner_id": "other"}, {"_id": 1})

    @patch("eval_engine.api.routes.auth.get_sessions_collection", return_value=AsyncMock())
    def test_missing_report(self, _db):
        self.identify(UserRole.EVALUATOR)
        with patch.object(session_repo, "get_session", AsyncMock(return_value=None)):
            self.assertEqual(self.client.get("/api/sessions/a/report").status_code, 404)

    @patch("eval_engine.api.routes.auth.get_sessions_collection", return_value=AsyncMock())
    def test_invalid_rubric(self, _db):
        self.identify(UserRole.EVALUATOR)
        response = self.client.post("/api/sessions/a/rubric", json={"technical": 101})
        self.assertEqual(response.status_code, 422)
