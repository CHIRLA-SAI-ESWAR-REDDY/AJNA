"""Recording-relative transcription and Unicode-aware review metrics."""
import math
import unicodedata
from functools import lru_cache

import numpy as np
import regex

FILLERS = {"um", "umm", "uh", "uhh", "erm", "you know", "kind of", "sort of",
           "అంటే", "అలా", "ఉమ్", "ఆ", "मतलब", "उम", "अं", "यानी", "आप जानते हैं"}


def tokens(text):
    return regex.findall(r"[\p{L}\p{N}][\p{L}\p{M}\p{N}]*",
                         unicodedata.normalize("NFC", text.casefold().replace("’","").replace("'","")))


def patterns(text):
    words = tokens(text)
    fillers, repeats = [], []
    i = 0
    while i < len(words):
        for size in range(min(3,len(words)-i),0,-1):
            phrase = " ".join(words[i:i+size])
            if phrase in FILLERS:
                fillers.append(phrase)
                i += size
                break
        else:
            i += 1
    i = 1
    while i < len(words):
        for n in range(min(4,i,len(words)-i),0,-1):
            if words[i-n:i] == words[i:i+n]:
                repeats.append(" ".join(words[i:i+n]))
                i += n
                break
        else:
            i += 1
    return dict(words=len(words), fillers=len(fillers), repetitions=len(repeats),
                filler_examples=fillers[:15], repetition_examples=repeats[:15])


def distance(reference, hypothesis):
    # Bit-parallel Levenshtein distance. Short references stay inexpensive.
    if not reference:
        return len(hypothesis)
    masks = {}
    for i, item in enumerate(reference):
        masks[item] = masks.get(item,0) | (1 << i)
    positive, negative = -1, 0
    score = len(reference)
    last = 1 << (score-1)
    for item in hypothesis:
        equal = masks.get(item,0)
        vertical = equal | negative
        horizontal = (((equal & positive)+positive)^positive) | equal
        plus = negative | ~(horizontal | positive)
        minus = positive & horizontal
        score += bool(plus & last) - bool(minus & last)
        plus = (plus << 1) | 1
        positive = (minus << 1) | ~(vertical | plus)
        negative = plus & vertical
    return score


def compare(reference, recognized):
    expected, actual = tokens(reference), tokens(recognized)
    if not expected:
        raise ValueError("Enter a reference transcript containing words.")
    def metric(a,b):
        edits = distance(a,b)
        return {"edits":edits, "units":len(a), "percent":round(100*edits/len(a),2)}
    def characters(words):
        return regex.findall(r"\X","".join(words))
    return {"wer":metric(expected,actual), "cer":metric(characters(expected),characters(actual))}


def probability(value):
    return round(float(value),4) if value is not None and math.isfinite(value) and 0<=value<=1 else None


@lru_cache(maxsize=1)
def model():
    from faster_whisper import WhisperModel
    return WhisperModel("tiny", device="cpu", compute_type="int8", local_files_only=True)


def transcribe(pcm, language):
    samples = np.frombuffer(pcm,dtype="<i2").astype(np.float32)/32768
    duration = len(samples)/16000
    automatic = language in ("auto","mixed")
    segments,info = model().transcribe(
        samples, language=None if automatic else language, task="transcribe",
        multilingual=language=="mixed", word_timestamps=True, beam_size=5, temperature=0,
        vad_filter=True, vad_parameters={"min_silence_duration_ms":450,"speech_pad_ms":120},
        condition_on_previous_text=False)
    lines = []
    def seconds(t):
        return round(max(0,min(float(t),duration)),3)
    for segment in segments:
        if not segment.text.strip():
            continue
        words = []
        for word in segment.words or []:
            if not word.word.strip():
                continue
            timed = word.start is not None and word.end is not None and 0<=word.start<word.end and word.start<duration
            words.append(dict(text=word.word.strip(), start=seconds(word.start) if timed else None,
                              end=seconds(word.end) if timed else None,
                              confidence=probability(getattr(word,"probability",None))))
        lines.append(dict(text=segment.text.strip(),start=seconds(segment.start),end=seconds(segment.end),words=words))
    text = " ".join(line["text"] for line in lines)
    return dict(mode=language,model="Whisper tiny",text=text,segments=lines,patterns=patterns(text),
                detected=info.language if automatic and lines else None,
                language_probability=probability(info.language_probability) if automatic and lines else None)
