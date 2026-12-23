import pytest
from test_assignments import api, schedule
from eval_engine.core.nlp import answer_review as review


def test_local_embeddings():
    if review.encoder() is None:
        pytest.skip("Local MiniLM cache required")
    result = review.analyze("Explain a queue",
                            "A queue removes items in arrival order. The earliest entry leaves first.",
                            "A queue removes the oldest item first.",
                            ["The oldest entry is removed first","binary tree"])
    assert result["similarity"] > .7
    assert result["concepts"][0]["status"]=="Possible paraphrase"
    assert result["concepts"][1]["status"]=="No clear match"
    assert result["continuity"] is not None
    assert review.encoder().encode(["queue "*500]).shape==(1,384)


def test_unavailable_model(monkeypatch):
    monkeypatch.setattr(review,"encoder",lambda:None)
    data = review.analyze("Queues","A queue does not follow FIFO. They is waiting.",
                          "A queue follows FIFO.",["FIFO","addition"])
    assert data["similarity"] is None
    assert data["agreement_checks"]==["They is"]
    assert data["concepts"][0]["status"]=="Check wording"
    assert data["conflicts"][0]["reason"]=="Different negation"
    assert data["concepts"][1]["excerpt"] is None
    assert review.conflict("A queue uses FIFO","A queue uses LIFO")=="Opposing terms"
    assert review.conflict("Dogs do not bark","A queue uses FIFO") is None
    with pytest.raises(ValueError):
        review.analyze("Test","...","Expected",["test"])


def test_private_review(api):
    body = schedule("Private rubric")
    group = api("sam","POST","",body).json()["assessment_id"]
    uid = next(r["id"] for r in api("amy").json() if r["assessment_id"]==group)
    path = "/"+uid
    url = path+"/answers/0/review"
    guide = dict(reference="A queue uses first in first out.",concepts=["FIFO"])
    assert api("sam","POST",url,guide).status_code==404
    api("amy","POST",path+"/start",{"revision":0})
    api("amy","PUT",path+"/answers",dict(revision=1,answers=["FIFO","example"],submit=True))
    assert api("amy","GET",url).status_code==403
    assert api("jay","POST",url,guide).status_code==404
    response = api("sam","POST",url,guide)
    assert response.status_code==200,response.text
    data=response.json()
    assert data["answer"]=="FIFO"
    assert api("sam","POST",url,guide).status_code==409
    decision=dict(version=data["version"],verdict="Partially correct",notes="Follow up privately")
    assert api("sam","PUT",url,decision).status_code==200
    assert api("sam","PUT",url,decision).status_code==409
    assert api("pat","GET",url).json()["decision"]["notes"]==decision["notes"]
    assert api("sam","PUT",path+"/review",dict(revision=2,score=70,feedback="Good",publish=True)).status_code==200
    public=api("amy","GET",path).text
    assert decision["notes"] not in public and guide["reference"] not in public

