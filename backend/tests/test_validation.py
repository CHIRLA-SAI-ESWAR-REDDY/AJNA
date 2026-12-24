from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from unittest.mock import patch

from pymongo.errors import AutoReconnect
from test_assignments import api, schedule


def test_concurrent_isolation_and_recovery(api):
    group = api("sam", "POST", "", schedule("Concurrent")).json()["assessment_id"]
    path = "/" + next(r["id"] for r in api("amy").json() if r["assessment_id"] == group)
    assert api("amy", "POST", path+"/start", {"revision": 0}).is_success

    def read(i):
        role = ("amy", "ben", "sam", "jay")[i % 4]
        start = perf_counter()
        response = api(role, "GET", path)
        assert response.status_code == (200 if role in ("amy", "sam") else 404)
        return perf_counter() - start

    def save(i):
        return api("amy", "PUT", path+"/answers", dict(revision=1, answers=[str(i), "draft"]))

    with ThreadPoolExecutor(max_workers=8) as workers:
        timings = sorted(workers.map(read, range(80)))
        results = list(workers.map(save, range(8)))
    print(f"80 reads, 8 workers, p95 {timings[75]*1000:.1f} ms")
    assert sorted(r.status_code for r in results) == [200]+[409]*7
    winner = next(r.json() for r in results if r.is_success)
    assert "answers" not in api("sam", "GET", path).json()
    with patch("eval_engine.api.routes.assignments.collection", side_effect=AutoReconnect("internal host")):
        failed = api("amy", "GET", path)
        assert failed.status_code == 503 and failed.headers["retry-after"] == "5"
        assert "internal host" not in failed.text
    assert api("amy", "GET", path).json() == winner
    assert api("amy", "PUT", path+"/answers", dict(revision=2, answers=winner["answers"], submit=True)).is_success
