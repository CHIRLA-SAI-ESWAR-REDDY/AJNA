import struct
import time
from test_assignments import api, schedule
from eval_engine.api.routes.exam_monitor import Observations


def test_monitor_temporal_confirmation():
    state = Observations()
    assert not state.observe("camera","Low light",1,{})
    assert not state.observe("camera",None,2,{})
    assert not state.observe("camera","Low light",3,{})
    assert not state.observe("camera","Low light",4,{})
    first,event = state.observe("camera","Low light",5,{})
    assert first and event["duration"] == 2
    updated = state.observe("camera","Low light",7,{})
    assert not updated[0] and updated[1]["id"] == event["id"]
    assert not state.observe("camera","Low light",11,{})


def test_exam_observations(api):
    import cv2
    import numpy as np
    key = api("sam","POST","/bank",dict(prompt="Explain queues")).json()["id"]
    body = dict(schedule("Monitored"),mode="exam",questions=[],bank_ids=[key])
    group = api("sam","POST","",body).json()["assessment_id"]
    uid = next(r["id"] for r in api("amy").json() if r["assessment_id"]==group)
    path = "/"+uid
    def ticket(name,consent=True):
        return api(name,"POST",path+"/monitor",dict(consent=consent))
    assert ticket("amy").status_code == 404
    api("amy","POST",path+"/start",dict(revision=0))
    assert ticket("amy",False).status_code == 422
    assert ticket("ben").status_code == 404
    assert ticket("sam").status_code == 403
    token = ticket("amy").json()["ticket"]
    frame = cv2.imencode(".jpg",np.zeros((120,160,3),dtype=np.uint8))[1].tobytes()
    audio = np.full(8000,32767,dtype="<i2").tobytes()
    with api.socket(f"/ws/exam/{uid}?ticket={token}") as ws:
        assert ws.receive_json()["type"] == "auth_verified"
        for i in range(6):
            for kind,payload in [(1,frame),(2,audio)]:
                ws.send_bytes(struct.pack(">BQI",kind,i,len(payload))+payload)
            time.sleep(.5)
        ws.send_bytes(b"")
        while ws.receive()["type"] != "websocket.close":
            pass
    result = api("amy","PUT",path+"/answers",dict(revision=1,answers=["FIFO"],submit=True)).json()
    assert "events" not in result and ticket("amy").status_code == 404
    assert api("jay","GET",path).status_code == 404
    row = api("sam","GET",path).json()
    assert row["monitor_frames"] and row["monitor_samples"]
    assert {v["source"] for v in row["events"]} == {"camera","microphone"}
    assert all(v["duration"] >= 1.5 for v in row["events"])
    assert api("sam","PUT",path+"/events/"+row["events"][0]["id"],dict(reason="Reviewed")).is_success
