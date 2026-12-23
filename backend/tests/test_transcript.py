from types import SimpleNamespace
import pytest
from eval_engine.core.speech import review
from eval_engine.core.speech.asr_transcriber import ASRTranscriber
import numpy as np


@pytest.mark.parametrize("text",["Hello, WORLD!", "నాకు తెలుగు తెలుసు", "मुझे हिन्दी आती है", "నా project अच्छा है"])
def test_script_preservation(text):
    assert review.compare(text,text.casefold())["cer"]["percent"] == 0
    assert review.compare(text,text+" extra")["wer"]["edits"] == 1
    assert review.compare(text,"")["wer"]["percent"] == 100


def test_rates():
    assert review.compare("cat", "cut")["cer"]["percent"]==33.33
    assert review.compare("one","one two three")["wer"]["percent"]==200
    assert review.compare("కా", "కి")["cer"]["units"]==1
    with pytest.raises(ValueError):
        review.compare("...","text")
    assert review.distance("kitten","sitting")==3


def test_multilingual_disfluencies():
    result=review.patterns("Um, you know అంటే मतलब I think I think నేను నేను")
    assert result["fillers"]==4
    assert result["repetition_examples"]==["i think","నేను"]


@pytest.mark.parametrize("mode",["auto","mixed","te","hi","en"])
def test_mode_and_missing_alignment(monkeypatch,mode):
    def transcribe(samples,**kwargs):
        assert kwargs["multilingual"]==(mode=="mixed")
        assert kwargs["language"]==(None if mode in ("auto","mixed") else mode)
        return [SimpleNamespace(text="hello",start=0,end=1,words=[])],SimpleNamespace(language="en",language_probability=.9)
    monkeypatch.setattr(review,"model",lambda:SimpleNamespace(transcribe=transcribe))
    result=review.transcribe(bytes(32000),mode)
    assert result["segments"][0]["words"]==[]
    assert (result["language_probability"] is None)==(mode not in ("auto","mixed"))


def test_no_synthetic_confidence():
    item=SimpleNamespace(text="hello",words=None,start=0,end=1)
    engine=ASRTranscriber.__new__(ASRTranscriber)
    engine.model=SimpleNamespace(transcribe=lambda *args,**kwargs:([item],SimpleNamespace()))
    engine.use_fallback=False
    engine.time_offset=0
    row=engine.transcribe(np.ones(16000,dtype=np.float32))[0]
    assert row.words==[] and row.language_probability is None and row.avg_logprob is None


def test_silence_offset():
    import wave
    import os
    filename = os.getenv("AJNA_TEST_SPEECH")
    if not filename:
        pytest.skip("Provide AJNA_TEST_SPEECH")
    with wave.open(filename) as audio:
        pcm = audio.readframes(audio.getnframes())
    def first(data):
        return review.transcribe(data,"en")["segments"][0]["words"][0]["start"]
    assert first(bytes(64000)+pcm)-first(pcm)==pytest.approx(2,abs=.25)
