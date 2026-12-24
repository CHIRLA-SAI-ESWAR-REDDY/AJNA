"""Offline measurements for submitted 16 kHz mono PCM. No speaker identification."""
import logging
import os
from pathlib import Path

import numpy as np
from scipy.fft import dct
from scipy.signal import find_peaks

RATE = 16000
log = logging.getLogger(__name__)


def dbfs(samples):
    if not len(samples):
        return None
    power = float(np.mean(samples ** 2))
    return round(float(10*np.log10(power)), 2) if power else None


def intervals(audio):
    try:
        from faster_whisper.vad import get_speech_timestamps
        spans = get_speech_timestamps(audio, sampling_rate=RATE, min_speech_duration_ms=100,
                                      min_silence_duration_ms=250, speech_pad_ms=30)
        return "Silero", [(s["start"], min(len(audio), s["end"])) for s in spans]
    except Exception:
        log.warning("Silero unavailable, using energy activity only")
        blocks = np.pad(audio, (0, -len(audio)%320)).reshape(-1,320)
        edges = np.flatnonzero(np.diff(np.r_[False, blocks.std(axis=1) >= .008, False]))
        return "Energy only", [(int(a*320), min(len(audio),int(b*320))) for a,b in edges.reshape(-1,2)]


def timing(audio, spans):
    active = sum(b-a for a,b in spans)
    gaps = [(a,b) for (_,a),(b,_) in zip(spans,spans[1:]) if b-a >= RATE*.25]
    quiet = np.ones(len(audio),bool)
    for a,b in spans:
        quiet[a:b] = False
    return dict(active_seconds=round(active/RATE,3), inactive_seconds=round((len(audio)-active)/RATE,3),
                noise_dbfs=dbfs(audio[quiet]) if quiet.sum() >= RATE*.2 else None,
                pause_count=len(gaps), pause_seconds=round(sum(b-a for a,b in gaps)/RATE,3),
                pauses=[[round(a/RATE,2),round(b/RATE,2)] for a,b in gaps[:100]])


def mel_filters():
    edges = 700*(10**(np.linspace(0,2595*np.log10(1+8000/700),28)/2595)-1)
    freq = np.linspace(0,8000,513)
    return np.array([np.maximum(0,np.minimum((freq-a)/(b-a),(c-freq)/(c-b)))
                     for a,b,c in zip(edges,edges[1:],edges[2:])])


def features(audio):
    # Non-overlapping 50 ms windows, bounded memory even for ten-minute clips.
    frames = audio[:len(audio)//800*800].reshape(-1,800)
    pitches, ratios, jitter, shimmer = [], [], [], []
    filters = mel_filters()
    window = np.hanning(800)
    cepstra = np.zeros(13)
    spectral = np.zeros(4)
    frequencies = np.fft.rfftfreq(1024, 1/RATE)
    contour = {}
    total = 0
    for start in range(0,len(frames),256):
        block = frames[start:start+256]
        indices = np.flatnonzero(block.std(axis=1) >= .008)
        block = block[indices]
        if not len(block):
            continue
        block = block-block.mean(axis=1,keepdims=True)
        spectrum = np.abs(np.fft.rfft(block*window,1024))**2/1024
        weights = spectrum / np.maximum(spectrum.sum(axis=1,keepdims=True),1e-12)
        center = (weights*frequencies).sum(axis=1)
        width = np.sqrt((weights*(frequencies-center[:,None])**2).sum(axis=1))
        rolloff = frequencies[(np.cumsum(weights,axis=1)>=.85).argmax(axis=1)]
        zcr = np.mean(np.diff(np.signbit(block),axis=1),axis=1)
        spectral += [center.sum(),width.sum(),rolloff.sum(),zcr.sum()]
        bands = np.log(np.maximum(spectrum @ filters.T,1e-12))
        cepstra += dct(bands,type=2,norm="ortho",axis=1)[:,:13].sum(axis=0)
        total += len(block)
        corr = np.fft.irfft(np.abs(np.fft.rfft(block,2048))**2,2048)[:,:248]
        sums = np.cumsum(np.pad(block**2,((0,0),(1,0))),axis=1,dtype=float)
        norm = np.sqrt(sums[:,800:552:-1]*(sums[:,-1:]-sums[:,:248]))
        for idx, signal, curve in zip(indices,block,corr/np.maximum(norm,1e-9)):
            peaks = find_peaks(curve,height=.65)[0]
            peaks = peaks[peaks>=32]
            if not len(peaks):
                continue
            # Prefer the shortest strong cycle over a multiple of the period.
            lag = peaks[np.argmax(curve[peaks] >= .85*curve[peaks].max())]
            left,mid,right = curve[lag-1:lag+2]
            offset = .5*(left-right)/(left-2*mid+right) if left+right != 2*mid else 0
            period = float(lag+offset)
            pitches.append(RATE/period)
            contour.setdefault(int((start+idx)//20), []).append(pitches[-1])
            strength = min(.99999,float(mid))
            ratios.append(10*np.log10(strength/(1-strength)))
            # Interpolate rising crossings to reduce integer sample quantization.
            edges = np.flatnonzero((signal[:-1]<=0) & (signal[1:]>0))
            if len(edges)<4:
                continue
            crossings = edges-signal[edges]/(signal[edges+1]-signal[edges])
            cycles = np.rint(crossings).astype(int)
            lengths = np.diff(crossings)
            if len(lengths)<3 or np.any(abs(lengths-period)>.25*period):
                continue
            heights = np.array([np.ptp(signal[a:b]) for a,b in zip(cycles,cycles[1:])])
            jitter.append(np.mean(abs(np.diff(lengths)))/lengths.mean())
            if heights.min()>0:
                shimmer.append(np.mean(abs(np.diff(heights)))/heights.mean())
    def estimate(values, factor=1):
        return round(float(np.median(values))*factor,3) if len(values)>=3 else None
    spectrum_stats = dict(zip(("centroid_hz","bandwidth_hz","rolloff_hz","zero_crossing_rate"),
                              (spectral/total).round(4).tolist() if total else [None]*4))
    return dict(**spectrum_stats,
                pitch_track=[[sec,estimate(values)] for sec,values in contour.items() if len(values)>=3],
                pitch_range=np.percentile(pitches,[5,95]).round(1).tolist() if len(pitches)>=20 else None,
                pitch_hz=estimate(pitches), hnr_db=estimate(ratios),
                jitter_pct=estimate(jitter,100), shimmer_pct=estimate(shimmer,100),
                periodic_frames=len(pitches), mfcc=(cepstra/total).round(3).tolist() if total else None)


def transcript_metrics(text, seconds):
    from ..speech.review import patterns
    result = patterns(text)
    count = result["words"]
    if not count:
        return None
    return dict(words=count, wpm=round(60*count/seconds) if seconds>=3 else None,
                fillers=result["fillers"], repetitions=result["repetitions"])


def speaker_summary(turns):
    edges = {}
    speakers = set()
    for start,end,speaker in turns:
        if end<=start:
            continue
        speakers.add(speaker)
        edges.setdefault(start,[]).append((speaker,1))
        edges.setdefault(end,[]).append((speaker,-1))
    active = {}
    previous = overlap = 0
    for stamp in sorted(edges):
        if sum(v>0 for v in active.values())>1:
            overlap += stamp-previous
        for speaker,delta in edges[stamp]:
            active[speaker] = active.get(speaker,0)+delta
        previous = stamp
    return {"speakers":len(speakers),"overlap_seconds":round(overlap,3),
            "turns":[[round(a,2),round(b,2),str(s)] for a,b,s in turns[:100] if b>a]}


def optional_models(audio):
    result = {"egemaps":None,"diarization":None}
    if len(audio)<RATE:
        return result
    try:
        import opensmile
        extractor = opensmile.Smile(feature_set=opensmile.FeatureSet.eGeMAPSv02,
                                    feature_level=opensmile.FeatureLevel.Functionals)
        values = extractor.process_signal(audio,RATE).iloc[0]
        result["egemaps"] = {str(k):round(float(v),5) if np.isfinite(v) else None
                             for k,v in values.items()}
    except ImportError:
        pass
    except Exception:
        log.warning("eGeMAPS extraction failed")
    config = os.environ.get("AJNA_DIARIZATION_CONFIG")
    if config and Path(config).is_file():
        try:
            import torch
            from pyannote.audio import Pipeline
            pipeline = Pipeline.from_pretrained(config)
            output = pipeline({"waveform":torch.from_numpy(audio[None,:]),"sample_rate":RATE})
            annotation = getattr(output,"speaker_diarization",output)
            result["diarization"] = speaker_summary([(t.start,t.end,s) for t,_,s in
                                                     annotation.itertracks(yield_label=True)])
        except Exception:
            log.warning("Local diarization unavailable")
    return result


def analyze(pcm, segments):
    audio = np.frombuffer(pcm,dtype="<i2").astype(np.float32)/32768
    if not len(audio):
        raise ValueError("Empty recording")
    seconds = len(audio)/RATE
    detector,spans = intervals(audio)
    return dict(duration=round(seconds,3), detector=detector, rms_dbfs=dbfs(audio),
                clipping_pct=round(float(np.mean(abs(audio)>=32767/32768))*100,3),
                transcript=transcript_metrics(" ".join(s["text"] for s in segments),seconds),
                **timing(audio,spans), **features(audio), **optional_models(audio))
