import json
import os
import wave

import numpy as np
import pytest

from eval_engine.core.audio.recording import (
    RATE, analyze, features, intervals, speaker_summary, timing, transcript_metrics
)


def tone(hz=200, amplitude=.25):
    return amplitude*np.sin(2*np.pi*hz*np.arange(RATE)/RATE)


def pcm(signal):
    return (signal*32767).astype("<i2").tobytes()


@pytest.mark.parametrize("frequency",[100,200,335])
def test_periodic_signal(frequency):
    metrics = analyze(pcm(tone(frequency)),[])
    assert metrics["pitch_hz"] == pytest.approx(frequency,abs=.5)
    assert metrics["rms_dbfs"] == pytest.approx(-15.05,abs=.03)
    assert metrics["hnr_db"] > 25
    assert len(metrics["mfcc"]) == 13
    if frequency==200:
        assert metrics["jitter_pct"] == 0 and metrics["shimmer_pct"] == 0
    json.dumps(metrics,allow_nan=False)


def test_disturbances_and_noise():
    lengths = [76,84]*100
    signal = np.concatenate([(.3 if i%2 else .2)*np.sin(2*np.pi*np.arange(n)/n)
                             for i,n in enumerate(lengths)])
    values = features(signal)
    assert values["pitch_hz"] == pytest.approx(200,abs=1)
    assert values["jitter_pct"] == pytest.approx(10,abs=.1)
    assert values["shimmer_pct"] > 25
    noise = np.random.default_rng(3).normal(0,.03,RATE)
    assert features(noise)["pitch_hz"] is None
    assert features(tone()+noise)["hnr_db"] < features(tone())["hnr_db"]


def test_silence_clipping_and_missing_values():
    metrics = analyze(bytes(2*RATE),[])
    assert metrics["active_seconds"] == metrics["pause_count"] == 0
    assert all(metrics[key] is None for key in ("pitch_hz","rms_dbfs","mfcc","transcript"))
    json.dumps(metrics,allow_nan=False)
    assert analyze(pcm(np.ones(800)),[])["clipping_pct"] == 100
    with pytest.raises(ValueError):
        analyze(b"",[])


def test_pause_excludes_outer_silence():
    signal = np.full(5*RATE,.01)
    result = timing(signal, [(RATE,2*RATE),(3*RATE,4*RATE)])
    assert result["pause_count"]==1 and result["pauses"]==[[2,3]]
    assert result["active_seconds"]==2 and result["inactive_seconds"]==3
    assert result["noise_dbfs"] == -40


def test_transcript_counts():
    assert transcript_metrics("Um, I I think you know.",6)==dict(words=6,wpm=60,fillers=2,repetitions=1)
    assert transcript_metrics("Hello",1)["wpm"] is None


def test_overlap_uses_distinct_speakers_and_unions():
    summary = speaker_summary([(0,3,"a"),(1,4,"a"),(2,5,"b"),(3,4,"c"),(5,6,"d")])
    assert summary["speakers"]==4 and summary["overlap_seconds"]==2


def test_offline_silero_pause():
    path = os.environ.get("AJNA_TEST_SPEECH")
    if not path:
        pytest.skip("Provide a short 16 kHz PCM speech sample")
    with wave.open(path) as source:
        speech = source.readframes(source.getnframes())
    result = analyze(speech+bytes(RATE*2)+speech,[])
    assert result["detector"]=="Silero"
    assert result["active_seconds"] > 1
    assert any(end-start>=.9 for start,end in result["pauses"])
    assert intervals(tone().astype(np.float32))[1] == []
