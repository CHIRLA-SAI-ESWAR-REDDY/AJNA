import cv2
import numpy as np
import pytest
from eval_engine.core.vision.live import CameraReview, mesh_signals


def jpeg(image):
    return cv2.imencode(".jpg",image)[1].tobytes()


def review(enabled=False):
    return CameraReview(cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml"),enabled)


def test_quality_and_sustained_intervals():
    camera = review()
    black = jpeg(np.zeros((120,160),np.uint8))
    for t in (0,.5,1,1.25):
        assert camera.observe(black,t)["state"] == "Low detail or covered lens"
    assert camera.events == [dict(start=0,end=1.25,label="Low detail or covered lens")]
    dark = np.tile(np.arange(40,dtype=np.uint8),(120,4))
    assert camera.observe(jpeg(dark),2)["state"] == "Low light"
    assert camera.observe(jpeg(255-dark),3)["state"] == "Overexposed"
    assert len(camera.events) == 1
    camera.close()


def test_mesh_geometry_and_missing_iris():
    points = np.zeros((478,2))
    for a,b,iris,top,bottom in [(33,133,468,159,145),(362,263,473,386,374)]:
        points[b]=[40,0]
        points[iris]=[24,0]
        points[bottom]=[0,10]
    matrix = cv2.Rodrigues(np.array([0.,0.,np.pi/6]))[0]
    data = mesh_signals(points,matrix)
    assert data["roll"]==30 and data["iris"]==.6
    assert "iris" not in mesh_signals(points[:468],matrix)
    points[145]=0
    assert "iris" not in mesh_signals(points,matrix)


def test_real_face_tracking_and_consent():
    from pathlib import Path
    sample = Path(pytest.importorskip("matplotlib").get_data_path())/"sample_data/grace_hopper.jpg"
    image = cv2.imread(str(sample))
    camera = review()
    for t in (0,.2):
        signal = camera.observe(jpeg(image),t)
        assert signal["face_count"] == 1 and "roll" in signal
    assert camera.reference is None and "appearance" not in signal
    assert camera.tracks == 1
    assert camera.observe(jpeg(np.hstack([image,image])),1)["face_count"] >= 2
    blank = np.tile(np.arange(180,dtype=np.uint8),(140,1))
    assert camera.observe(jpeg(blank),2)["state"] == "Face left view or lost"
    camera.close()
    enabled = review(True)
    enabled.observe(jpeg(image),0)
    assert enabled.observe(jpeg(image),1)["appearance"] > .95
    enabled.close()
    assert enabled.reference is None


def test_timeline_gaps_and_limits():
    camera = review()
    camera.timeline("Low light",0)
    camera.timeline("Low light",5)
    assert not camera.events
    for t in range(101):
        camera.timeline("Low light",10+3*t)
        camera.timeline("Low light",11+3*t)
    assert len(camera.events)==100 and camera.truncated
    camera.close()
