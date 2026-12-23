import pytest
from eval_engine.core.fusion.timeline import align,camera_sample
from eval_engine.core.fusion.attention_review import experiment


def test_alignment_and_uncertainty():
    bins={}
    camera_sample(bins,31999,"Clear")
    camera_sample(bins,32000,"Low light")
    t={"mode":"en","segments":[{"words":[{"text":"um","start":2,"confidence":.2},
                                          {"text":"unplaced","start":None}]}]}
    result=align(bytes(80000),bins,t)
    first,last=result["windows"]
    assert first["camera"]=={"Clear":1} and first["text"]==""
    assert last["end"]==2.5 and last["fillers"]==1
    assert last["flags"]==["Check transcript","Check camera"]
    assert result["unaligned"]==1
    assert first["activity_state"]=="Quiet" and 0<=first["activity_uncertainty"]<=1
    assert first["dbfs"] is None


def test_legacy_clip_and_clipping():
    result=align(b"\xff\x7f"*16000,None)
    assert not result["camera_available"] and not result["transcript_available"]
    assert result["windows"][0]["flags"]==["Clipping"]
    assert result["windows"][0]["features"]==[1,None,None]


def test_research_only_attention():
    rows=[dict(subject=str(i),split=split,license="synthetic fixture",features=[v,v,None if i==1 else v],
               needs_review=int(v>.5)) for i,split in enumerate(["train","validation","test"])
          for v in (.01,.1,.8,.95)]
    result=experiment(rows)
    assert len(result["parameters"])==10 and result["full"]["test"]["brier"]<.25
    assert "without_camera" in result
    rows[-1]["subject"]="0"
    with pytest.raises(ValueError,match="leakage"):
        experiment(rows)
