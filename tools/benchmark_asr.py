"""Evaluate local labeled, consented WAV clips. Only aggregate metrics are printed."""
import argparse
import json
import os
from pathlib import Path
import sys
import wave

os.environ["HF_HUB_OFFLINE"] = "1"
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend/src"))


def validate_split(items, base):
    """Check supplied train and test inventories before any model call."""
    import hashlib
    speakers = {"train": set(), "test": set()}
    seen = set()
    for item in items:
        split = item["split"]
        speaker = item["speaker"].strip()
        if split not in speakers or not speaker:
            raise ValueError("Expected a train/test split and pseudonymous speaker ID")
        speakers[split].add(speaker)
        with wave.open(str(base / item["audio"])) as audio:
            digest = hashlib.sha256(audio.readframes(audio.getnframes())).digest()
        if digest in seen:
            raise ValueError("Duplicate audio in inventory")
        seen.add(digest)
        if split == "test" and (item.get("consent") is not True or not item["reference"].strip()):
            raise ValueError("Test clips need consent and a reference")
    if not all(speakers.values()) or speakers["train"] & speakers["test"]:
        raise ValueError("Provide disjoint training and test speakers")


def evaluate(manifest, held_out=False):
    from eval_engine.core.speech.review import transcribe, compare
    groups = {}
    items = [json.loads(line) for line in manifest.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    if held_out:
        validate_split(items, manifest.parent)
    for line_number,item in enumerate(items,1):
        if held_out and item["split"] != "test":
            continue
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
        if held_out:
            stats.setdefault("speakers", set()).add(item["speaker"].strip())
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
        if held_out:
            stats["speakers"] = len(stats["speakers"])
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
    parser.add_argument("--held-out",action="store_true")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.manifest, args.held_out),indent=2))
