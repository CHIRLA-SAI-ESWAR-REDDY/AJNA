from unittest.mock import AsyncMock, patch
import pytest
from fastapi.testclient import TestClient
from eval_engine import main
from eval_engine.api.routes import auth

def test_database_required_for_startup():
    with patch.object(main, "connect_to_mongo", AsyncMock(side_effect=RuntimeError("offline"))), \
         patch.object(main, "close_mongo_connection", AsyncMock()) as close:
        with pytest.raises(RuntimeError, match="offline"):
            with TestClient(main.app):
                pytest.fail("startup should fail")
        close.assert_awaited_once()

def test_health_pings_database():
    db = AsyncMock()
    with patch.object(main, "get_database", return_value=db):
        client = TestClient(main.app)
        assert client.get("/health").json()["database"] == "ok"
        db.command.assert_awaited_once_with("ping")
        db.command.side_effect = RuntimeError("offline")
        assert client.get("/health").status_code == 503
        client.close()

def test_login_requires_real_storage():
    with patch.object(auth.user_repo, "get_by_email", AsyncMock(side_effect=RuntimeError("offline"))):
        client = TestClient(main.app)
        response = client.post("/api/auth/login", json={"email":"test@example.org","password":"fixture"})
        assert response.status_code == 503
        client.close()

def test_llm_does_not_invent_observations():
    import json
    import pytest
    from eval_engine.core.llm.llm_engine import InvalidDraft, validate

    claim = dict(evidence_id="example", quote="FIFO", text="Explains FIFO.")
    raw = json.dumps(dict(strengths=[], improvements=[], follow_ups=[claim]))
    for evidence in ([], [{"id": "example"}], [{"id": "example", "text": "Unrelated"}]):
        with pytest.raises(InvalidDraft):
            validate(raw, evidence, "English")
