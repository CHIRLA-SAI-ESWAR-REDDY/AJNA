"""Bounded per-answer summaries. Keep raw words, private notes and guides out."""
from ...database import get_database


async def summaries(row, index, language=None):
    db = get_database()
    results = []
    clips = sorted(((k,r) for k,r in row.get("runs",{}).items() if r["question"] == index),
                   key=lambda pair: pair[1].get("started",0))
    for number,(key,run) in enumerate(clips[:10],1):
        if not run.get("closed"):
            results.append(f"Clip {number}: interrupted capture")
            continue
        counts = run["counts"]
        seconds = round(counts.get("samples",0)/16000,2)
        lines = [f"Clip {number}, 0-{seconds}s", f"frames {counts.get('frames',0)}"]
        if counts.get("frames"):
            lines.append(f"no face detected in {counts.get('no_face',0)} frames, multiple in {counts.get('multiple',0)}")
        for event in run.get("vision",{}).get("events",[])[:2]:
            lines.append(f"{event['start']}-{event['end']}s {event['label']}")
        audio = await db.audio_reviews.find_one({"_id":key,"assignment":row["id"],"version":2})
        if audio:
            m = audio["metrics"]
            lines.extend([f"{m['detector']} activity {m['active_seconds']}s",f"{m['pause_count']} internal gaps"])
            speakers = m.get("diarization")
            if speakers:
                lines.append(f"estimated speaker clusters {speakers['speakers']}, overlap {speakers['overlap_seconds']}s")
            for a,b in m.get("pauses",[])[:2]:
                lines.append(f"{a}-{b}s gap")
            if m.get("noise_dbfs") is not None:
                lines.append(f"inactive level {m['noise_dbfs']} dBFS")
        if language != "draft":
            query = {"assignment":row["id"],"version":1}
            modes = [language] if language else ["auto","en","hi","te","mixed"]
            query["_id"] = {"$in":[key+":"+mode for mode in modes]}
            saved = await db.transcript_reviews.find_one(query, sort=[("_id",1)])
            if saved:
                tr = saved["transcript"]
                for event in tr.get("transitions",[])[:2]:
                    lines.append(f"{event['start']}-{event['end']}s quiet window then resumed audio activity")
                scores = [w["confidence"] for s in tr.get("segments",[]) for w in s.get("words",[])
                          if w.get("confidence") is not None]
                if scores:
                    lines.append(f"mean ASR confidence {sum(scores)/len(scores):.2f}, {sum(x<.5 for x in scores)} words below 0.5")
                if tr.get("patterns"):
                    p = tr["patterns"]
                    lines.append(f"{p['words']} recognized words, {p['fillers']} possible fillers, {p['repetitions']} repetitions")
        results.append("; ".join(lines))
    if len(clips)>10:
        results.append("Only the first ten captures are summarized.")
    return results


async def transcript_quality(row, index, source):
    if source == "draft":
        return "Live draft. Check the recording before interpreting concepts."
    scores = []
    for key,run in row.get("runs",{}).items():
        if run["question"] != index or not run.get("chunks"):
            continue
        doc = await get_database().transcript_reviews.find_one(
            {"assignment":row["id"], "_id":key+":"+source, "version":1})
        for segment in (doc or {}).get("transcript",{}).get("segments",[]):
            scores.extend(w["confidence"] for w in segment.get("words",[]) if w.get("confidence") is not None)
    if not scores:
        return "Word confidence unavailable. Check the recording."
    uncertain = sum(value < .5 for value in scores)
    return f"{uncertain} of {len(scores)} measured words below 0.5 ASR confidence. Verify technical terms against audio."
