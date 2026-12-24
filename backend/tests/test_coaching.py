import asyncio
import json

import httpx
import pytest
from test_assignments import api, schedule
from eval_engine.core.llm.llm_engine import LLMEngine, InvalidDraft, ProviderUnavailable, validate


def draft(key,quote="FIFO",text="Explain how FIFO is applied."):
    return dict(strengths=[],improvements=[],follow_ups=[dict(evidence_id=key,quote=quote,text=text)])


@pytest.mark.parametrize("language,text",[("English","Explain FIFO."),("Hindi","उदाहरण दीजिए।"),("Telugu","ఒక ఉదాహరణ చెప్పండి.")])
def test_language_and_citations(language,text):
    evidence=[dict(id="Q1",text="FIFO queue")]
    assert validate(json.dumps(draft("Q1",text=text)),evidence,language)
    for bad in [draft("fake"),draft("Q1","other"),dict(draft("Q1"),score=90),{}]:
        with pytest.raises(InvalidDraft):
            validate(json.dumps(bad),evidence,"English")


def test_outage_and_invalid_response():
    def offline(request):
        raise httpx.ConnectError("offline")
    def remote(request):
        assert request.url.path=="/api/show"
        return httpx.Response(200,json={"remote_host":"external"})
    def malformed(request):
        if request.url.path=="/api/show":
            return httpx.Response(200,json={"details":{"parameter_size":"3B"}})
        return httpx.Response(200,json={"done":True,"message":{"content":"invalid"}})
    def timeout(request):
        raise httpx.ReadTimeout("timeout")
    for handler,error in [(timeout,ProviderUnavailable),(offline,ProviderUnavailable),(remote,ProviderUnavailable),(malformed,InvalidDraft)]:
        with pytest.raises(error):
            asyncio.run(LLMEngine(httpx.MockTransport(handler)).process(
                dict(question="What?",language="English",evidence=[])))


def test_coaching_access_and_publication(api,monkeypatch):
    from eval_engine.core.llm import llm_engine
    config = api.admin("pat", "config").json()
    config["active_llm_model"] = "fixture:3b"
    assert api.admin("pat", "config", config).is_success
    calls=[]
    def reply(request):
        assert request.url.host=="127.0.0.1"
        if request.url.path=="/api/show":
            return httpx.Response(200,json={"details":{"parameter_size":"3B"}})
        payload=json.loads(request.content)
        assert payload["model"] == "fixture:3b"
        data=json.loads(payload["messages"][1]["content"])
        assert set(data)=={"question","evidence"} and data["evidence"][0]["text"]=="FIFO"
        assert "example.org" not in str(payload)
        calls.append(data)
        content=json.dumps(draft(data["evidence"][0]["id"]))
        return httpx.Response(200,json={"done":True,"message":{"content":content}})
    monkeypatch.setattr(llm_engine,"LLMEngine",lambda:LLMEngine(httpx.MockTransport(reply)))
    group=api("sam","POST","",schedule("Coaching")).json()["assessment_id"]
    path="/"+next(r["id"] for r in api("amy").json() if r["assessment_id"]==group)
    consent=path+"/coaching-consent"
    url=path+"/answers/0/coaching"
    assert api("sam","POST",url,{}).status_code==404
    api("amy","POST",path+"/start",{"revision":0})
    api("amy","PUT",path+"/answers",dict(revision=1,answers=["FIFO","another answer"],submit=True))
    assert api("sam","POST",url,{}).status_code==403
    for person in ("sam","pat","ben"):
        assert api(person,"PUT",consent,{"allowed":True}).status_code!=200
    assert api("amy","PUT",consent,{"allowed":True}).status_code==200
    assert api("amy","POST",url,{}).status_code==403
    assert api("jay","POST",url,{}).status_code==404
    assert not calls
    result=api("sam","POST",url,{})
    assert result.status_code==200,result.text
    assert result.json()["draft"]["follow_ups"][0]["quote"]=="FIFO"
    assert "draft" not in api("amy","GET",path).json()
    assert api("amy","PUT",consent,{"allowed":False}).status_code==200
    assert api("sam","POST",url,{}).status_code==403 and len(calls)==1
    assert api("sam","PUT",path+"/review",dict(revision=2,score=70,feedback="Manual",publish=True)).status_code==200
    assert api("amy","GET",path).json()["review"]["feedback"]=="Manual"


def test_capture_permission_is_separate_and_revocable(api, monkeypatch):
    from eval_engine.database.connection import db_manager
    from eval_engine.core.llm.llm_engine import LLMEngine

    received = []

    async def inspect(self, data):
        received.append(data)
        return draft(data["evidence"][0]["id"])

    monkeypatch.setattr(LLMEngine, "process", inspect)
    body = dict(schedule("Observation consent"), mode="live", questions=["Explain FIFO"])
    group = api("sam","POST","",body).json()["assessment_id"]
    uid = next(r["id"] for r in api("amy").json() if r["assessment_id"]==group)

    async def seed():
        clip = dict(started=1,question=0,chunks=1,closed=True,segments=[{"text":"FIFO"}],
                    counts=dict(frames=10,samples=64000,voiced=1),
                    vision={"events":[{"label":"Low light","start":1,"end":3}]})
        await db_manager.db.assignments.update_one({"id":uid},{"$set":{"status":"submitted","runs":{"test":clip}}})
        await db_manager.db.audio_reviews.insert_one(dict(_id="test",assignment=uid,version=2,
            metrics=dict(detector="Silero",active_seconds=3,pause_count=1,pauses=[[1,2]])))

    api.portal.call(seed)
    policy = "/"+uid+"/coaching-consent"
    coach = "/"+uid+"/answers/0/coaching"
    for enabled in (False, True):
        assert api("amy","PUT",policy,dict(allowed=True,observations=enabled)).is_success
        assert api("sam","POST",coach,{}).is_success
        payload = json.dumps(received[-1])
        assert ("Low light" in payload) == enabled
        assert ("Silero" in payload) == enabled
        assert "example.org" not in payload
    assert api("amy","PUT",policy,dict(allowed=False,observations=True)).is_success
    assert api("sam","POST",coach,{}).status_code == 403
    assert len(received)==2
