"""Separate candidate publication from the staff evidence overview."""
from ...database import get_database


def evidence(row,index):
    clips = [(key,run) for key,run in row.get("runs",{}).items() if run["question"]==index]
    valid = [key for key,r in clips if r.get("closed") and r["counts"]["frames"]
             and r["counts"]["voiced"] and r.get("chunks")]
    return clips,valid


def public_report(row):
    review = row["review"]
    items = review.get("items") or []
    questions = []
    for i,prompt in enumerate(row["questions"]):
        item = items[i] if i<len(items) else {}
        questions.append(dict(number=i+1,question=prompt,rating=item.get("rating"),
                              feedback=item.get("comment","")))
        if row.get("native_language"):
            questions[-1].update(task=task_label(row, i), pronunciation=item.get("pronunciation"))
    return dict(title=row["title"],assignment=row["id"],submitted=row["submitted"],
                published=row["published"],score=review["score"],feedback=review["feedback"],
                questions=questions)


async def overview(row):
    db = get_database()
    uid = row["id"]
    audio = {r["_id"]:r["metrics"] async for r in db.audio_reviews.find(
        {"assignment":uid,"version":2},{"metrics.active_seconds":1,"metrics.pause_count":1,"metrics.detector":1})}
    transcripts = {r["_id"].split(":")[0] async for r in db.transcript_reviews.find(
        {"assignment":uid,"version":1,"transcript.text":{"$ne":""}},{"_id":1})}
    keys = [f"{uid}:{i}" for i in range(len(row["questions"]))]
    decisions = {r["_id"]:r.get("decision",{}).get("verdict") async for r in db.answer_reviews.find(
        {"_id":{"$in":keys}},{"decision.verdict":1})}
    rows = []
    for i,key in enumerate(keys):
        clips,valid = evidence(row,i)
        counts = [r["counts"] for _,r in clips]
        metrics = [audio[k] for k,_ in clips if k in audio]
        rows.append(dict(number=i+1,clips=len(clips),complete=len(valid),
            interrupted=sum(not r["closed"] for _,r in clips),
            seconds=round(sum(c["samples"] for c in counts)/16000,2),
            frames=sum(c["frames"] for c in counts),
            no_face=sum(c["no_face"] for c in counts),multiple=sum(c["multiple"] for c in counts),
            analyzed=len(metrics),pauses=sum(m["pause_count"] for m in metrics) if metrics else None,
            transcripts=sum(k in transcripts for k,_ in clips),
            reviewed=key in decisions,decision=decisions.get(key),
            outcome=row.get("outcomes",{}).get(str(i),{}).get("state")))
    return dict(questions=rows,recorded=sum(bool(r["complete"]) for r in rows),
                total=len(rows),seconds=round(sum(r["seconds"] for r in rows),2))


def task_label(row, index):
    language = ("Telugu" if row["native_language"] == "te" else "Hindi") if index < 2 else "English"
    return language + (" reading" if index % 2 == 0 else " spontaneous speech")


async def communication_summary(row):
    db = get_database()
    texts = {r["_id"]: r["transcript"]["text"] async for r in db.transcript_reviews.find(
        {"assignment": row["id"], "version": 1}, {"transcript.text": 1})}
    tasks = []
    feedback = row.get("review", {}).get("items") or []
    for i in range(4):
        clips, valid = evidence(row, i)
        language = row["native_language"] if i < 2 else "en"
        parts = [texts.get(f"{key}:{language}", "").strip() for key in valid]
        seconds = sum(run["counts"]["samples"] for key, run in clips if key in valid) / 16000
        words = sum(len(t.split()) for t in parts) if parts and all(parts) and len(parts) == len(clips) else None
        tasks.append(dict(task=task_label(row, i), seconds=round(seconds, 2) if seconds else None,
                          words=words, wpm=round(words * 60 / seconds, 1) if words and seconds else None,
                          pronunciation=feedback[i].get("pronunciation") if i < len(feedback) else None))
    return dict(submitted=row["submitted"], tasks=tasks)
