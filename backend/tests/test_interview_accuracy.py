from eval_engine.core.nlp import answer_review as review


def test_technical_terms(monkeypatch):
    monkeypatch.setattr(review, "encoder", lambda: None)
    for term, spoken in [("FIFO","first in first out"), ("API","application programming interface"),
                         ("SQL","s q l"), ("C++","C plus plus"), ("C#","C sharp")]:
        result = review.analyze("Explain", spoken, term, [term])
        assert result["concepts"][0]["status"] == "Equivalent terminology"
    result = review.analyze("Explain", "A queue uses FIFO, not LIFO.", "A queue uses FIFO.", ["FIFO","LIFO"])
    assert [item["status"] for item in result["concepts"]] == ["Exact phrase","Check wording"]
    assert not result["conflicts"]
    assert review.conflict("FIFO", "It doesn\u2019t use FIFO")
    assert review.terminology("C++") != review.terminology("C#")
