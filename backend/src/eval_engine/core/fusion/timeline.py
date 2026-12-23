"""Recording-local evidence alignment. No inference about a person's traits."""
from collections import defaultdict
import math

import numpy as np

from ..audio.recording import RATE, dbfs, intervals
from ..speech.review import patterns
from .kalman_smoother import KalmanSmoother

WINDOW = 2


def camera_sample(bins, samples, state):
    # Use the audio cursor at packet arrival. Wall time can include inference delays.
    key = str(samples // (RATE*WINDOW))
    bucket = bins.setdefault(key,{})
    bucket[state] = bucket.get(state,0)+1


def word_bins(transcript, duration):
    bins = defaultdict(list)
    missing = 0
    for segment in (transcript or {}).get("segments",[]):
        words = segment.get("words") or []
        if not words and segment.get("text"):
            missing += 1
        for word in words:
            stamp = word.get("start")
            if stamp is None or not 0 <= stamp < duration:
                missing += 1
                continue
            bins[int(stamp//WINDOW)].append(word)
    return bins,missing


def activity_filter(fractions):
    # Two-state HMM forward filter for quiet/active audio. Fixed transition assumptions.
    posterior = np.array([.5,.5])
    transition = np.array([[.78,.22],[.22,.78]])
    for fraction in fractions:
        likelihood = .05+.9*fraction
        posterior = (posterior @ transition)*[1-likelihood,likelihood]
        posterior /= posterior.sum()
        yield round(float(posterior[1]),3)


def align(pcm, camera, transcript=None):
    audio = np.frombuffer(pcm,dtype="<i2").astype(np.float32)/32768
    if not len(audio):
        raise ValueError("Empty recording")
    duration = len(audio)/RATE
    words,missing = word_bins(transcript,duration)
    detector, spans = intervals(audio)
    active = np.zeros(len(audio),dtype=bool)
    for a,b in spans:
        active[a:b] = True
    step = RATE*WINDOW
    fractions = [float(active[i:i+step].mean()) for i in range(0,len(audio),step)]
    smoother = KalmanSmoother(process_variance=9,measurement_variance=16)
    rows = []
    for i,probability in enumerate(activity_filter(fractions)):
        block = audio[i*step:(i+1)*step]
        level = dbfs(block)
        # -96 dBFS is the display floor for silent 16-bit PCM.
        smoothed = smoother.filter("level",level if level is not None else -96)
        states = dict((camera or {}).get(str(i),{}))
        frames = sum(states.values())
        parts = words[i]
        scores = [w["confidence"] for w in parts if w.get("confidence") is not None]
        text = " ".join(w["text"] for w in parts)
        language = patterns(text)
        clipped = float(np.mean(np.abs(block)>=32767/32768))
        flags = []
        if clipped >= .01:
            flags.append("Clipping")
        if len(scores) and min(scores)<.5:
            flags.append("Check transcript")
        if frames and states.get("Clear",0)<frames*.5:
            flags.append("Check camera")
        confidence = round(sum(scores)/len(scores),3) if scores else None
        rows.append(dict(start=i*WINDOW,end=round(min(duration,(i+1)*WINDOW),3),
                         dbfs=level,smoothed_dbfs=round(smoothed,2),activity=round(fractions[i],3),
                         activity_state="Active" if probability>=.7 else "Quiet" if probability<=.3 else "Uncertain",
                         activity_uncertainty=round(-sum(p*math.log2(p) for p in (probability,1-probability)),3),
                         frames=frames,camera=states,text=text,confidence=confidence,
                         fillers=language["fillers"],repetitions=language["repetitions"],flags=flags,
                         features=[round(clipped,5),round(1-states.get("Clear",0)/frames,4) if frames else None,
                                   round(1-confidence,4) if scores else None]))
    return dict(duration=round(duration,3),detector=detector,windows=rows,unaligned=missing,
                camera_available=bool(camera),transcript_available=bool(transcript),
                mode=(transcript or {}).get("mode"),window_seconds=WINDOW)
