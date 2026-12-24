import time
from pathlib import Path
import pytest
from pymongo import MongoClient
from test_assignments import api, schedule


def test_governance(api, tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "tools"))
    from maintenance import backup, restore, purge

    for role in ("amy", "sam"):
        assert api.admin(role, "config").status_code == 403
        assert api.admin(role, "retention").status_code == 403
        assert api.admin(role, "config", {}).status_code == 403
    config = api.admin("pat", "config").json()
    assert api.admin("pat", "config", dict(config, active_llm_model="cloud:1")).status_code == 422
    config.update(coaching_enabled=False, retention_days=30, active_llm_model="custom:3b")
    assert api.admin("pat", "config", config).is_success
    assert api.admin("pat", "config", config).status_code == 409
    assert api.admin("pat", "config").json()["active_llm_model"] == "custom:3b"

    group = api("sam", "POST", "", schedule("Policy")).json()["assessment_id"]
    path = "/" + next(r["id"] for r in api("amy").json() if r["assessment_id"] == group)
    api("amy", "POST", path+"/start", dict(revision=0))
    api("amy", "PUT", path+"/answers", dict(revision=1, answers=["A","B"], submit=True))
    api("amy", "PUT", path+"/coaching-consent", {"allowed":True})
    assert api("sam", "POST", path+"/answers/0/coaching", {}).status_code == 409
    api("amy", "PUT", path+"/coaching-consent", {"allowed":False})
    with MongoClient("127.0.0.1", api.port) as client:
        db = client.assignment_tests
        assert {"coaching_allowed","coaching_withdrawn","policy_updated"} <= set(db.auth_events.distinct("action"))
        old = dict(status="published", published=time.time()-40*86400, questions=["Q"], revision=2)
        db.assignments.insert_one(dict(old, id="expired", runs={"clip":{}}))
        db.assignments.insert_one(dict(old, id="recent", corrected=time.time()))
        db.interview_audio.insert_one(dict(run="clip",seq=0,pcm=b"sample"))
        db.answer_reviews.insert_one({"_id":"expired:0"})
        db.transcript_reviews.insert_one(dict(assignment="expired"))
        db.audio_reviews.insert_one(dict(assignment="expired"))
        assert api.admin("pat","retention").json()["eligible"] == 1
        archive = tmp_path / "fixture.zip"
        counts = backup(db, archive)
        with pytest.raises(FileExistsError):
            backup(db, archive)
        with pytest.raises(ValueError):
            purge(db,"recent")
        purge(db,"expired")
        assert db.assignments.find_one({"id":"recent"})
        assert not db.assignments.find_one({"id":"expired"})
        for name in ("interview_audio","answer_reviews","audio_reviews","transcript_reviews"):
            assert not db[name].count_documents({})
        assert restore(client, archive, "ajna_restore_test") == counts
        recovered = client.ajna_restore_test
        assert recovered.interview_audio.find_one()["pcm"] == b"sample"
        assert not recovered.users.find_one({"auth_session":{"$exists":True}})
        assert recovered.assignments.find_one({"id":"expired"})
        with pytest.raises(ValueError):
            restore(client, archive, "ajna_restore_test")
