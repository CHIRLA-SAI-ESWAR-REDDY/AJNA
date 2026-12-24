"""Optional per-recording expression measurements. Never used for scoring."""
from collections import Counter
from hashlib import sha256
import logging
import os
from pathlib import Path

import cv2
import numpy as np

LABELS = ("Angry", "Disgust", "Fearful", "Happy", "Neutral", "Sad", "Surprised")
DIGEST = "4f61307602fc089ce20488a31d4e4614e3c9753a7d6c41578c854858b183e1a9"
MODEL = "OpenCV Zoo MobileFaceNet 2022-07"
LIMIT = 360


def load_net():
    weights = Path(__file__).with_name("fer.onnx").read_bytes()
    if sha256(weights).hexdigest() != DIGEST:
        raise ValueError("Expression weights failed verification")
    return cv2.dnn.readNetFromONNX(np.frombuffer(weights, dtype=np.uint8))


def align(frame, eyes):
    left, right = np.asarray(eyes, dtype=float)
    dx, dy = right - left
    if dx < 16 or abs(dy) > dx * .5:
        return None
    centre = (left + right) / 2
    matrix = cv2.getRotationMatrix2D(tuple(centre), np.degrees(np.arctan2(dy, dx)),
                                    35.24 / np.hypot(dx, dy))
    matrix[:, 2] += [56, 51.6] - centre
    return cv2.warpAffine(frame, matrix, (112, 112), borderMode=cv2.BORDER_REPLICATE)


class ExpressionReview:
    def __init__(self):
        self.samples = []
        self.counts = Counter()
        self.previous = None
        self.last = None
        self.truncated = False
        self.net = None
        try:
            self.interval = 1 / min(5., max(.2, float(os.getenv("AJNA_EXPRESSION_HZ", "2"))))
            self.net = load_net()
        except (OSError, ValueError, cv2.error):
            logging.warning("Expression classifier unavailable")

    def reset(self):
        self.previous = None

    def observe(self, frame, eyes, seconds):
        if self.net is None:
            return {"status": "Unavailable"}
        if eyes is None:
            self.reset()
            return {"status": "No reliable alignment"}
        if self.last is not None and seconds - self.last < self.interval:
            return self.samples[-1] if self.previous is not None else None
        if self.last is None or seconds - self.last > 1.5:
            self.reset()
        try:
            crop = align(frame, eyes)
            if crop is None:
                self.reset()
                return {"status": "No reliable alignment"}
            blob = cv2.dnn.blobFromImage(crop, 1/127.5, (112, 112), (127.5,)*3, swapRB=True)
            self.net.setInput(blob)
            logits = self.net.forward().reshape(7).astype(float)
            if not np.isfinite(logits).all():
                raise ValueError("Invalid model output")
        except (cv2.error, ValueError):
            self.net = None
            return {"status": "Unavailable"}
        probs = np.exp(logits - logits.max())
        probs /= probs.sum()
        smooth = probs if self.previous is None else .65 * probs + .35 * self.previous
        self.previous, self.last = smooth, seconds
        best = int(smooth.argmax())
        label = LABELS[best] if min(probs[best], smooth[best]) >= .60 else "Uncertain"
        sample = dict(seconds=round(seconds, 2), label=label,
                      probabilities=smooth.round(5).tolist(), confidence=round(float(smooth[best]), 4))
        self.counts[label] += 1
        if len(self.samples) >= LIMIT:
            self.truncated = True
            self.samples.pop(0)
        self.samples.append(sample)
        return sample

    def summary(self):
        return dict(model=MODEL, available=self.net is not None, labels=list(LABELS),
                    counts=dict(self.counts), samples=list(self.samples), truncated=self.truncated)
