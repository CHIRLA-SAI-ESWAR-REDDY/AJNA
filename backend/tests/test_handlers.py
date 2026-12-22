"""Run actual handler bodies with doubles when the FastAPI stack is unavailable."""
import ast
import logging
import unittest
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import AsyncMock
import time

ROOT = Path(__file__).resolve().parents[1] / "src/eval_engine"
ROUTES = ROOT / "api/routes"


class HttpError(Exception):
    def __init__(self, status_code, detail):
        self.status_code = status_code


def load_handlers(module, names, **deps):
    path = ROUTES / (module + ".py")
    tree = ast.parse(path.read_bytes())
    tree.body = [f for f in tree.body if isinstance(f, ast.AsyncFunctionDef) and f.name in names]
    for f in tree.body:
        f.decorator_list = []
    deps.update(HTTPException=HttpError, logger=logging.getLogger("test"), time=time)
    import __future__
    exec(compile(tree, str(path), "exec", flags=__future__.annotations.compiler_flag), deps)
    return Obj(**deps)


class HandlerTests(unittest.IsolatedAsyncioTestCase):
    async def check_error(self, code, action):
        with self.assertRaises(HttpError) as raised:
            await action
        self.assertEqual(raised.exception.status_code, code)

    async def test_evidence_and_events_distinguish_outage_from_empty(self):
        repo = AsyncMock()
        api = load_handlers("sessions", ["get_evidence", "get_events"], evidence_repo=repo)
        repo.get_by_session.return_value = []
        self.assertEqual(await api.get_evidence("a"), {"evidence": []})
        rows = [{"session_id": "a", "evidence_id": "ev1"}]
        repo.get_by_session.return_value = rows
        self.assertEqual(await api.get_events("a"), {"events": rows})
        repo.get_by_session.assert_called_with("a")
        repo.get_by_session.side_effect = OSError()
        await self.check_error(503, api.get_evidence("a"))
        await self.check_error(503, api.get_events("a"))

    async def test_lookup(self):
        repo = AsyncMock()
        cache = {}
        api = load_handlers("sessions", ["get_session_or_404"], session_repo=repo, _sessions_mem_fallback=cache)
        session = Obj(config=Obj(mode="communication"))
        repo.get_session.return_value = session
        self.assertIs(await api.get_session_or_404("a"), session)
        repo.get_session.return_value = None
        await self.check_error(404, api.get_session_or_404("missing"))
        self.assertFalse(cache)
        repo.get_session.side_effect = OSError()
        await self.check_error(503, api.get_session_or_404("a"))
        # A stale process-local record must never mask a database failure.
        cache["a"] = session
        await self.check_error(503, api.get_session_or_404("a"))

    async def test_transitions(self):
        repo = AsyncMock()
        repo.update_status.return_value = None
        api = load_handlers("sessions", ["_transition"], session_repo=repo, _sessions_mem_fallback={})
        await self.check_error(404, api._transition("a", "active"))
        repo.update_status.side_effect = OSError()
        await self.check_error(503, api._transition("a", "active"))

    async def test_review(self):
        db = AsyncMock()
        api = load_handlers("sessions", ["_update_review", "save_session_rubric", "add_session_note"],
                            get_sessions_collection=lambda: db)
        db.update_one.return_value = Obj(matched_count=1)
        result = await api.save_session_rubric("a", Obj(model_dump=lambda: {"technical": 70}))
        self.assertEqual(result["rubric"]["ai_ensemble_scores"], {})
        self.assertEqual(result["rubric"]["human_scores"]["technical"], 70)
        await self.check_error(422, api.add_session_note("a", Obj(text="  ")))
        db.update_one.return_value = Obj(matched_count=0)
        await self.check_error(404, api._update_review("a", {}))
        db.update_one.side_effect = OSError()
        await self.check_error(503, api._update_review("a", {}))

    async def test_signup(self):
        api = load_handlers("auth", ["register"], UserRole=Obj(CANDIDATE="candidate"))
        for role in ("admin", "evaluator"):
            await self.check_error(403, api.register(Obj(role=role)))

    async def test_stream_rejections(self):
        repo = AsyncMock()
        api = load_handlers("websocket", ["websocket_endpoint"], consume_ws_ticket=lambda *_: None,
                            decode_token=lambda t: {"type": t, "sub": "u"}, user_repo=repo)
        for ticket, token, active, role in [(None, None, True, "admin"), ("invalid", "access", True, "admin"),
                (None, "refresh", True, "admin"), (None, "access", False, "admin"),
                (None, "access", True, "candidate")]:
            ws = AsyncMock()
            repo.get_by_id.return_value = Obj(is_active=active, role=Obj(value=role))
            await api.websocket_endpoint(ws, "a", ticket, token)
            ws.close.assert_awaited_once_with(code=1008)
            ws.accept.assert_not_awaited()

    def test_router_guards(self):
        for module, role in [("admin", "ADMIN"), ("sessions", "EVALUATOR"), ("reports", "EVALUATOR")]:
            source = (ROUTES / (module + ".py")).read_text(encoding="utf8")
            self.assertIn(f"Depends(require_roles([UserRole.{role}]))", source)

    async def test_owner_scope(self):
        db = AsyncMock()
        record = {"id": "known", "owner_id": "one"}
        db.find_one.side_effect = lambda query, projection: (
            {"_id": 1} if all(record.get(k) == v for k, v in query.items()) else None
        )
        api = load_handlers("auth", ["check_session_access"], get_sessions_collection=lambda: db,
                            UserRole=Obj(EVALUATOR="evaluator", ADMIN="admin"))
        staff = Obj(id="one", role="evaluator", is_active=True)
        await api.check_session_access("known", staff)
        await self.check_error(404, api.check_session_access("known", staff, active_only=True))
        record["status"] = "active"
        await api.check_session_access("known", staff, active_only=True)
        staff.id = "two"
        await self.check_error(404, api.check_session_access("known", staff))
        record.pop("owner_id")
        await self.check_error(404, api.check_session_access("known", staff))
        staff.role = "admin"
        await api.check_session_access("known", staff)
        await self.check_error(404, api.check_session_access("missing", staff))
        db.find_one.side_effect = OSError()
        await self.check_error(503, api.check_session_access("known", staff))

    def test_compile(self):
        for path in ROOT.rglob("*.py"):
            compile(path.read_bytes(), str(path), "exec")
