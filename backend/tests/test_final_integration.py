import json
import numpy as np
import pytest
from eval_engine.core.audio.recording import features
from eval_engine.core.fusion.timeline import transitions, apply_quality_model
from eval_engine.events.event_bus import EventBus


def test_signal_summary():
    signal = np.concatenate([.3*np.sin(2*np.pi*hz*np.arange(16000)/16000) for hz in (180,250)])
    data = features(signal)
    assert data["pitch_track"][0][1] == pytest.approx(180,abs=1)
    assert data["pitch_track"][1][1] == pytest.approx(250,abs=1)
    assert data["centroid_hz"] == pytest.approx(215,abs=2)
    assert data["rolloff_hz"] > data["centroid_hz"]
    assert 0 < data["zero_crossing_rate"] < .1
    assert features(np.zeros(16000))["pitch_range"] is None


def test_recovery_only_for_observed_return():
    windows = [dict(start=i*2,activity_state=state,flags=[],frames=2,word_count=i)
               for i,state in enumerate(["Quiet","Active","Quiet","Quiet","Active","Quiet"])]
    events = transitions(windows)
    assert len(events)==1 and events[0]["duration"]==4 and events[0]["frames"]==4
    windows[3]["activity_state"]="Uncertain"
    assert transitions(windows)==[]


def test_quality_model_is_optional(tmp_path,monkeypatch):
    rows = [{"features":[.2,None,.1]}]
    monkeypatch.delenv("AJNA_QUALITY_MODEL",raising=False)
    assert apply_quality_model(rows)=="unconfigured" and "review_index" not in rows[0]
    path = tmp_path/"fixture.json"
    monkeypatch.setenv("AJNA_QUALITY_MODEL",str(path))
    assert apply_quality_model(rows)=="invalid"
    path.write_text(json.dumps(dict(parameters=[0]*10,windows={"test":2},full={"test":{"brier":.25}})))
    assert apply_quality_model(rows)=="experimental" and rows[0]["review_index"]==.5


def test_sync_event_producer():
    bus = EventBus()
    seen = []
    async def handler(event):
        seen.append(event.source)
    bus.subscribe("ANSWER_STARTED",handler)
    bus.emit("ANSWER_STARTED","speech")
    assert seen==["speech"]
