from eval_engine.api.routes import reports

def test_whole_answer(monkeypatch):
    class Model:
        max_seq_length = 4
        def tokenizer(self, value, truncation):
            assert not truncation
            return {"input_ids": value.split()}
    class Analyzer:
        model = Model()
        def compute_similarity(self, text, ref):
            assert text == "first in first out"
            return float(text == ref)
    monkeypatch.setattr(reports, "report_model", Analyzer)
    data = dict(capture_pending=False, transcript=[{"text":"first in "}, {"text":"first out"}])
    assert reports.whole_answer(data, "first in first out") == 1
    assert reports.whole_answer(data, "other") == 0
    assert reports.whole_answer(data, "one two three four five") is None
    assert reports.whole_answer(data, "") is None
    data["capture_pending"] = True
    assert reports.whole_answer(data, "other") is None
