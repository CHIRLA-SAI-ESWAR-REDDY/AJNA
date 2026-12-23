"""Evaluate local labeled, consented WAV clips. Only aggregate metrics are printed."""
import argparse
import json
import os
from pathlib import Path
import sys
import wave

os.environ["HF_HUB_OFFLINE"] = "1"
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend/src"))
from eval_engine.core.speech.review import transcribe, compare


def evaluate(manifest):
    groups = {}
    for line_number,line in enumerate(manifest.read_text(encoding="utf-8-sig").splitlines(),1):
        if not line.strip():
            continue
        item = json.loads(line)
        language = item["language"]
        if language not in {"auto","en","hi","te","mixed"}:
            raise ValueError(f"Unsupported language on line {line_number}")
        with wave.open(str(manifest.parent/item["audio"])) as source:
            if (source.getframerate(),source.getsampwidth(),source.getnchannels()) != (16000,2,1):
                raise ValueError(f"Expected 16 kHz mono PCM16 WAV on line {line_number}")
            pcm = source.readframes(source.getnframes())
        transcript = transcribe(pcm,language)
        errors = compare(item["reference"],transcript["text"])
        stats = groups.setdefault(language, dict(clips=0,words=0,timed=0,confidence_count=0,
                                                 confidence_sum=0,wer=[0,0],cer=[0,0]))
        stats["clips"] += 1
        for name in ("wer","cer"):
            stats[name][0] += errors[name]["edits"]
            stats[name][1] += errors[name]["units"]
        for segment in transcript["segments"]:
            for word in segment["words"]:
                stats["words"] += 1
                stats["timed"] += int(word["start"] is not None)
                if word["confidence"] is not None:
                    stats["confidence_count"] += 1
                    stats["confidence_sum"] += word["confidence"]
    for stats in groups.values():
        for name in ("wer","cer"):
            edits,units = stats[name]
            stats[name] = round(100*edits/units,2)
        total = stats.pop("confidence_sum")
        count = stats["confidence_count"]
        stats["mean_word_confidence"] = round(total/count,4) if count else None
    if not groups:
        raise ValueError("No clips listed")
    return groups


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    print(json.dumps(evaluate(parser.parse_args().manifest),indent=2))
