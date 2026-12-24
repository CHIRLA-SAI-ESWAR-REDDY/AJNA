"""Per-recording visual observations. Never retain images or assign behavioural scores."""
import logging
import math
import os
from pathlib import Path

import cv2
import numpy as np

log = logging.getLogger(__name__)


def load_mesh():
    path = Path(os.environ.get("AJNA_FACE_MODEL") or
                Path.home() / "AppData/Local/AjnaLocal/face_landmarker.task")
    if not path.is_file():
        return None
    try:
        import mediapipe as mp
        vision = mp.tasks.vision
        options = vision.FaceLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(path)),
            num_faces=2, output_facial_transformation_matrixes=True)
        return vision.FaceLandmarker.create_from_options(options)
    except Exception:
        log.warning("Face landmark model unavailable. Using OpenCV.")
        return None


def mesh_signals(points, matrix):
    result = {"landmarks": len(points)}
    rotation = np.asarray(matrix, dtype=float)[:3, :3]
    if rotation.shape == (3, 3) and np.isfinite(rotation).all():
        pitch, yaw, roll = cv2.RQDecomp3x3(rotation)[0]
        result.update(yaw=round(yaw), pitch=round(pitch), roll=round(roll))
    if len(points) < 478:
        return result
    positions = []
    for a, b, iris, top, bottom in [(33,133,468,159,145), (362,263,473,386,374)]:
        axis = points[b]-points[a]
        width = np.linalg.norm(axis)
        if width < 12 or np.linalg.norm(points[top]-points[bottom]) < .12*width:
            return result
        positions.append(float((points[iris]-points[a]) @ axis / (width*width)))
    if min(positions) >= 0 and max(positions) <= 1 and abs(positions[0]-positions[1]) < .17:
        result["iris"] = round(sum(positions)/2, 2)
    return result


def eye_centres(face, detector):
    width = face.shape[1]
    boxes = detector.detectMultiScale(face[:int(.65*len(face))], 1.05, 3,
                                      minSize=(max(12,width//8),)*2)
    centres = sorted((x+w/2, y+h/2) for x,y,w,h in boxes if .2*len(face)<y+h/2<.55*len(face))
    if len(centres) != 2:
        return None
    (x,y),(u,v) = centres
    if x < width/2 < u and .25*width < u-x < .65*width and abs(v-y) < .17*width:
        return np.float32(centres)
    return None


class CameraReview:
    def __init__(self, detector, continuity=False):
        self.expression = None
        self.detector = detector
        self.eyes = cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_eye_tree_eyeglasses.xml")
        self.other_eyes = cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_righteye_2splits.xml")
        self.ranges = {}
        self.mesh = load_mesh()
        self.continuity = continuity
        self.reference = None
        self.previous = None
        self.tracks = 0
        self.events = []
        self.pending = None
        self.since = 0
        self.last = None
        self.measured = dict(eyes=0, pose=0, iris=0, compared=0)
        self.truncated = False

    def close(self):
        self.reference = None
        if self.mesh:
            self.mesh.close()
            self.mesh = None

    def summary(self):
        return dict(expressions=self.expression.summary() if self.expression else None,
                    engine="MediaPipe" if self.mesh else "OpenCV", continuity=self.continuity,
                    tracks=self.tracks, ranges=self.ranges.copy(), measured=self.measured.copy(), events=list(self.events),
                    truncated=self.truncated)

    def timeline(self, state, seconds):
        if self.pending != state or self.last is None or seconds-self.last > 1.5:
            self.pending, self.since = state, seconds
        self.last = seconds
        if state == "Clear" or seconds-self.since < 1:
            return
        if self.events and self.events[-1]["start"] == self.since and self.events[-1]["label"] == state:
            self.events[-1]["end"] = seconds
        elif len(self.events) < 100:
            self.events.append(dict(start=self.since, end=seconds, label=state))
        else:
            self.truncated = True

    def features(self, gray, box):
        x,y,w,h = map(int,box)
        face = gray[y:y+h,x:x+w]
        result = {}
        centres = None
        if self.mesh:
            try:
                import mediapipe as mp
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(gray,cv2.COLOR_GRAY2RGB))
                output = self.mesh.detect(image)
                if len(output.face_landmarks)==1 and len(output.facial_transformation_matrixes)==1:
                    points = np.array([(p.x*gray.shape[1],p.y*gray.shape[0]) for p in output.face_landmarks[0]])
                    result = mesh_signals(points, output.facial_transformation_matrixes[0])
                    centres = points[[33,263]]-[x,y]
            except Exception:
                log.warning("Disabling unavailable face landmarks")
                self.close()
        if centres is None and not self.eyes.empty():
            centres = eye_centres(face,self.eyes)
        if centres is None and not self.other_eyes.empty():
            centres = eye_centres(face,self.other_eyes)
        if centres is None:
            return result
        dx,dy = centres[1]-centres[0]
        if dx < 12:
            return result
        if self.expression:
            self.alignment = centres + [x,y]
        self.measured["eyes"] += 1
        result.setdefault("roll", round(math.degrees(math.atan2(dy,dx))))
        result.setdefault("landmarks",2)
        if "yaw" in result:
            self.measured["pose"] += 1
        if "iris" in result:
            self.measured["iris"] += 1
        if self.continuity and abs(result.get("yaw",0)) < 20:
            # Compare eye-aligned texture locally. No identity claim or retained template.
            mid = centres.mean(axis=0)
            transform = cv2.getRotationMatrix2D(tuple(map(float,mid)), math.degrees(math.atan2(dy,dx)),
                                                22/math.hypot(dx,dy))
            transform[:,2] += [24,16]-mid
            patch = cv2.warpAffine(face,transform,(48,48))[4:43,5:43]
            patch = cv2.GaussianBlur(cv2.equalizeHist(patch),(5,5),0)
            if self.reference is None:
                self.reference = patch
            else:
                score = cv2.matchTemplate(patch,self.reference,cv2.TM_CCOEFF_NORMED)[0,0]
                result["appearance"] = round(float(score),2)
                self.measured["compared"] += 1
        return result

    def observe(self, data, seconds):
        self.alignment = None
        frame = cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR if self.expression else cv2.IMREAD_GRAYSCALE)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if self.expression and frame is not None else frame
        if gray is None:
            raise ValueError("Invalid frame")
        if max(gray.shape)>720:
            scale = 720/max(gray.shape)
            gray = cv2.resize(gray,None,fx=scale,fy=scale)
            if self.expression:
                frame = cv2.resize(frame, gray.shape[::-1])
        mean, contrast = float(gray.mean()), float(gray.std())
        boxes = self.detector.detectMultiScale(gray,1.1,5,minSize=(40,40))
        # Keep original detections. Retry a missed frame with contrast normalization.
        enhanced = False
        if not len(boxes) and contrast >= 6:
            normalized = cv2.equalizeHist(gray)
            boxes = self.detector.detectMultiScale(normalized,1.07,6,minSize=(28,28))
            enhanced = bool(len(boxes))
        n = len(boxes)
        signals = {"face_count":n,"brightness":round(mean),"enhanced":enhanced}
        if contrast < 6:
            state = "Low detail or covered lens"
        elif mean < 45:
            state = "Low light"
        elif mean > 225:
            state = "Overexposed"
        elif n > 1:
            state = "Multiple face detections"
        elif not n:
            state = "Face left view or lost" if self.tracks else "No face detected"
        else:
            state = "Clear"
            x,y,w,h = boxes[0]
            center = np.array([x+w/2,y+h/2])
            if self.previous is None or np.linalg.norm(center-self.previous) > .65*w:
                self.tracks += 1
                if self.expression:
                    self.expression.reset()
            self.previous = center
            signals.update(self.features(gray,boxes[0]))
            for key in ("yaw","pitch","roll","iris"):
                if key in signals:
                    value = signals[key]
                    low,high = self.ranges.get(key,(value,value))
                    self.ranges[key] = (min(low,value),max(high,value))
            if abs(signals.get("yaw",0))>30 or abs(signals.get("pitch",0))>25:
                state = "Head turned"
            elif abs(signals.get("roll",0))>20:
                state = "Head tilted"
            elif abs(signals.get("iris",.5)-.5)>.16:
                state = "Iris offset"
            elif signals.get("appearance",1) < .45:
                state = "Appearance changed or alignment uncertain"
        if n != 1:
            self.previous = None
        if self.expression:
            eyes = self.alignment if state in ("Clear", "Iris offset") else None
            signals["expression"] = self.expression.observe(frame, eyes, seconds)
        self.timeline(state,round(seconds,2))
        signals["state"] = state
        return signals
