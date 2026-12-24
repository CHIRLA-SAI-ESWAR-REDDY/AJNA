"""Scheduled written assessments. Each invitation owns one independent attempt."""
import asyncio
import logging
import time
from uuid import uuid4
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints
from pymongo import ReturnDocument

from ...database import get_database, get_users_collection
from ...models.user import User, UserRole
from .observations import summaries, transcript_quality
from .auth import get_current_user, require_roles

router = APIRouter(prefix="/api/assignments", tags=["Assignments"])
staff = Depends(require_roles([UserRole.EVALUATOR]))
candidate = Depends(require_roles([UserRole.CANDIDATE]))
Prompt = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]
Answer = Annotated[str, StringConstraints(max_length=10000)]


class Schedule(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    title: str = Field(min_length=1, max_length=120)
    emails: list[EmailStr] = Field(min_length=1, max_length=30)
    questions: list[Prompt] = Field(default_factory=list, max_length=20)
    bank_ids: list[str] = Field(default_factory=list, max_length=20)
    native_language: Literal["te", "hi"] | None = None
    minutes: int = Field(default=30, ge=1, le=240)
    opens: float | None = None
    due: float
    mode: Literal["written", "live", "exam"] = "written"
    seconds: int = Field(default=120, ge=30, le=600)


class Revision(BaseModel):
    revision: int = Field(ge=0)


class Responses(Revision):
    answers: list[Answer] = Field(min_length=1, max_length=20)
    submit: bool = False


class QuestionFeedback(BaseModel):
    pronunciation: Literal["Clear", "Occasional difficulty", "Frequent difficulty", "Unavailable"] | None = None
    rating: Literal["Strong","Satisfactory","Needs work","Insufficient evidence"] | None = None
    comment: str = Field(default="",max_length=1500)


class Review(Revision):
    items: list[QuestionFeedback] | None = Field(default=None,max_length=20)
    score: int = Field(ge=0, le=100, strict=True)
    feedback: str = Field(min_length=1, max_length=5000)
    publish: bool = False


def collection():
    return get_database().assignments


def scope(user):
    if user.role == UserRole.CANDIDATE:
        return {"candidate_id": user.id}
    if user.role == UserRole.EVALUATOR:
        return {"owner_id": user.id}
    return {}


def view(doc, user):
    row = dict(doc)
    if user.role == UserRole.CANDIDATE:
        row.pop("corrections", None)
        if "review" in row:
            row["review"] = {k: v for k, v in row["review"].items() if k != "reviewer"}
    if row.get("mode") == "exam":
        row["server_time"] = time.time()
        if user.role == UserRole.CANDIDATE:
            row.pop("keys", None)
            row.pop("events", None)
            if row["status"] == "assigned":
                row.pop("options", None)

    row.pop("_id", None)
    if row.get("mode") == "live":
        if user.role == UserRole.CANDIDATE and row["status"] == "started" and "questions" in row:
            row["questions"] = row["questions"][:row["position"]+int(bool(row.get("until")))]
        if user.role != UserRole.CANDIDATE and row["status"] not in ("submitted", "published"):
            row.pop("runs", None)
    if user.role == UserRole.CANDIDATE:
        if row["status"] == "assigned":
            row.pop("questions", None)
        if row["status"] != "published":
            row.pop("review", None)
    elif row["status"] == "started":
        row.pop("answers", None)
    return row


class BankQuestion(BaseModel):
    prompt: Prompt
    options: list[Prompt] = Field(default_factory=list, max_length=8)
    correct: Prompt | None = None


@router.post("/bank", status_code=201)
async def add_question(body: BankQuestion, user: User = staff):
    choices = body.options
    if choices:
        if len(choices) < 2 or len(set(choices)) != len(choices) or body.correct not in choices:
            raise HTTPException(422, "Choose a key and enter 2 to 8 distinct options.")
    elif body.correct is not None:
        raise HTTPException(422, "Descriptive questions have no key.")
    item = dict(id=str(uuid4()), owner_id=user.id, created=time.time(), **body.model_dump())
    await get_database().exam_bank.insert_one(item.copy())
    return item


@router.get("/bank")
async def bank(user: User = staff):
    return await get_database().exam_bank.find({"owner_id": user.id}, {"_id": 0}).sort("created", -1).to_list(None)


async def expire_exams():
    await collection().update_many(
        {"mode": "exam", "status": "started", "due": {"$lte": time.time()}},
        [{"$set": {"status": "submitted", "submitted": "$due", "automatic": True,
                   "revision": {"$add": ["$revision", 1]}}}])


async def exam_clock():
    while True:
        try:
            await expire_exams()
        except Exception:
            logging.exception("Exam expiry delayed. Retrying.")
        await asyncio.sleep(5)


@router.post("", status_code=201)
async def assign(body: Schedule, user: User = staff):
    now = time.time()
    opens = now if body.opens is None else body.opens
    if not body.title.strip() or body.due <= max(now, opens):
        raise HTTPException(422, "Enter a title and a future deadline after opening.")
    extra = {}
    if body.mode == "exam":
        ids = body.bank_ids
        if not ids or len(set(ids)) != len(ids) or body.questions:
            raise HTTPException(422, "Select 1 to 20 different bank questions.")
        cursor = get_database().exam_bank.find({"owner_id": user.id, "id": {"$in": ids}})
        bank_items = {item["id"]: item async for item in cursor}
        if len(bank_items) != len(ids):
            raise HTTPException(422, "Question unavailable.")
        body.questions = [bank_items[i]["prompt"] for i in ids]
        extra = dict(options=[bank_items[i]["options"] for i in ids],
                     keys=[bank_items[i]["correct"] for i in ids], minutes=body.minutes, events=[])
    elif not body.questions or body.bank_ids:
        raise HTTPException(422, "Enter assessment questions.")
    if body.native_language:
        if body.mode != "live" or len(body.questions) != 4:
            raise HTTPException(422, "Communication assessments require four live tasks.")
        extra["native_language"] = body.native_language
    group = str(uuid4())
    rows = []
    for email in dict.fromkeys(e.lower() for e in body.emails):
        person = await get_users_collection().find_one(
            {"email": email, "role": "candidate", "is_active": True}, {"id": 1})
        if not person:
            raise HTTPException(422, f"No active candidate found for {email}")
        rows.append(dict(id=str(uuid4()), assessment_id=group, title=body.title.strip(),
                         owner_id=user.id, evaluator=user.full_name, candidate_id=person["id"],
                         email=email, questions=body.questions, opens=opens, due=body.due,
                         created=now, status="assigned", revision=0, mode=body.mode,
                         seconds=body.seconds, position=0, total=len(body.questions), **extra))
    await collection().insert_many(rows)
    return {"assessment_id": group, "count": len(rows)}


@router.get("")
async def inbox(offset: int = Query(0, ge=0), user: User = Depends(get_current_user)):
    await expire_exams()
    cursor = collection().find(scope(user), {"_id": 0, "keys": 0, "options": 0, "events": 0, "corrections": 0, "questions": 0, "answers": 0, "review": 0, "runs": 0})
    return [view(row, user) async for row in cursor.sort([("created", -1), ("id", 1)]).skip(offset).limit(25)]


async def lookup(uid, user):
    doc = await collection().find_one({"id": uid, **scope(user)})
    if not doc:
        raise HTTPException(404, "Assignment not found.")
    return doc


@router.get("/reports/history")
async def history(response: Response, offset: int = Query(0, ge=0),
                  user: User = Depends(get_current_user)):
    response.headers["Cache-Control"] = "no-store"
    query = {**scope(user), "status": "published"}
    fields = {"_id": 0, "id": 1, "title": 1, "mode": 1, "native_language": 1,
              "published": 1, "review.score": 1, "corrected": 1}
    fields["evaluator" if user.role == UserRole.CANDIDATE else "email"] = 1
    cursor = collection().find(query, fields).sort([("published", -1), ("id", 1)])
    rows = await cursor.skip(offset).limit(11).to_list(11)
    return {"rows": rows[:10], "more": len(rows) > 10}


@router.get("/{uid}/report")
async def published_result(uid: str, response: Response, user: User = Depends(get_current_user)):
    from .interview_report import public_report
    response.headers["Cache-Control"] = "no-store"
    row = await lookup(uid, user)
    if row["status"] != "published":
        raise HTTPException(404, "No published result.")
    return dict(public_report(row), mode="communication" if row.get("native_language") else row["mode"],
                corrected=row.get("corrected"), evaluator=row["evaluator"], candidate=row["email"])


class Correction(Revision):
    score: int = Field(ge=0, le=100, strict=True)
    reason: Prompt


@router.put("/{uid}/correction")
async def correct_score(uid: str, body: Correction, user: User = staff):
    row = await lookup(uid, user)
    if row["status"] != "published" or row["revision"] != body.revision:
        raise HTTPException(409, "Reopen the latest published report.")
    previous = row["review"]["score"]
    if body.score == previous:
        raise HTTPException(422, "Enter a different score.")
    now = time.time()
    entry = dict(previous=previous, score=body.score, reason=body.reason, by=user.id, at=now)
    updated = await collection().find_one_and_update(
        {"id": uid, **scope(user), "revision": body.revision, "status": "published"},
        {"$set": {"review.score": body.score, "corrected": now},
         "$inc": {"revision": 1}, "$push": {"corrections": entry}},
        return_document=ReturnDocument.AFTER)
    if not updated:
        raise HTTPException(409, "Score changed. Reopen the report.")
    return view(updated, user)


@router.get("/{uid}")
async def detail(uid: str, user: User = Depends(get_current_user)):
    await expire_exams()
    return view(await lookup(uid, user), user)


async def transition(uid, user, revision, status, changes, timed=False):
    query = {"id": uid, **scope(user), "revision": revision, "status": status}
    if timed:
        now = time.time()
        query.update(opens={"$lte": now}, due={"$gt": now})
    doc = await collection().find_one_and_update(
        query, {"$set": changes, "$inc": {"revision": 1}}, return_document=ReturnDocument.AFTER)
    if not doc:
        raise HTTPException(409, "Check the schedule or reopen this assignment. Its status or version may have changed.")
    return view(doc, user)


@router.post("/{uid}/start")
async def start(uid: str, body: Revision, user: User = candidate):
    if user.role != UserRole.CANDIDATE:
        raise HTTPException(403, "Candidate account required.")
    doc = await lookup(uid, user)
    now = time.time()
    changes = dict(status="started", started=now)
    if doc.get("mode") == "exam":
        changes.update(due=min(doc["due"], now + doc["minutes"] * 60),
                       answers=[""] * doc["total"])
    return await transition(uid, user, body.revision, "assigned", changes, True)


class ExamEvent(BaseModel):
    kind: Literal["hidden", "visible"]


@router.post("/{uid}/events")
async def record_event(uid: str, body: ExamEvent, user: User = candidate):
    if user.role != UserRole.CANDIDATE:
        raise HTTPException(403, "Candidate required.")
    now = time.time()
    event = dict(id=str(uuid4()), kind=body.kind, at=now)
    result = await collection().update_one(
        {"id": uid, **scope(user), "mode": "exam", "status": "started",
         "due": {"$gt": now}, "events.199": {"$exists": False}},
        {"$push": {"events": event}})
    if not result.modified_count:
        raise HTTPException(409, "Event unavailable.")
    return {"recorded": True}


class Dismissal(BaseModel):
    reason: Prompt


@router.put("/{uid}/events/{event_id}")
async def dismiss(uid: str, event_id: str, body: Dismissal, user: User = staff):
    result = await collection().update_one(
        {"id": uid, **scope(user), "mode": "exam", "status": "submitted",
         "events": {"$elemMatch": {"id": event_id, "dismissal": {"$exists": False}}}},
        {"$set": {"events.$.dismissal": dict(reason=body.reason, by=user.id, at=time.time())}})
    if not result.modified_count:
        raise HTTPException(409, "Event unavailable or already dismissed.")
    return {"dismissed": True}


@router.put("/{uid}/answers")
async def answer(uid: str, body: Responses, user: User = candidate):
    if user.role != UserRole.CANDIDATE:
        raise HTTPException(403, "Candidate account required.")
    doc = await lookup(uid, user)
    if doc.get("mode") == "live":
        raise HTTPException(409, "Use the interview controls.")
    if len(body.answers) != len(doc["questions"]) or (body.submit and not all(a.strip() for a in body.answers)):
        raise HTTPException(422, "Answer every question before submitting.")
    if doc.get("mode") == "exam":
        for value, choices in zip(body.answers, doc["options"]):
            if choices and value and value not in choices:
                raise HTTPException(422, "Invalid answer option.")
    changes = {"answers": body.answers, "saved": time.time()}
    if body.submit:
        changes.update(status="submitted", submitted=time.time())
    return await transition(uid, user, body.revision, "started", changes, True)


@router.put("/{uid}/review")
async def review(uid: str, body: Review, user: User = staff):
    if not body.feedback.strip():
        raise HTTPException(422, "Enter feedback.")
    from .interview_report import evidence
    row = await collection().find_one({"id":uid,**scope(user),"revision":body.revision,"status":"submitted"})
    if not row:
        raise HTTPException(409,"Submission changed or unavailable. Reopen the assignment.")
    changes = {"review": {"score": body.score, "feedback": body.feedback.strip(), "reviewer": user.id}}
    if row.get("mode")=="live":
        if body.items is None or len(body.items)!=len(row["questions"]):
            raise HTTPException(422,"Review each interview question before saving.")
        items = []
        for i,item in enumerate(body.items):
            if body.publish and (not item.rating or not item.comment.strip()):
                raise HTTPException(422,f"Add a rating and feedback for question {i+1}.")
            if item.rating and item.rating!="Insufficient evidence" and not evidence(row,i)[1]:
                raise HTTPException(422,f"Mark question {i+1} as insufficient evidence.")
            feedback = dict(rating=item.rating, comment=item.comment.strip())
            if row.get("native_language"):
                if body.publish and not item.pronunciation:
                    raise HTTPException(422, f"Review pronunciation for task {i+1}.")
                if item.pronunciation not in (None, "Unavailable") and not evidence(row,i)[1]:
                    raise HTTPException(422, "Pronunciation requires a complete recording.")
                feedback["pronunciation"] = item.pronunciation
            if body.publish:
                mode = (row["native_language"] if i<2 else "en") if row.get("native_language") else None
                feedback["observations"] = await summaries(row,i,mode)
            items.append(feedback)
        changes["review"]["items"] = items
    if body.publish:
        changes.update(status="published", published=time.time())
    return await transition(uid, user, body.revision, "submitted", changes)


class AnswerGuide(BaseModel):
    reference: str = Field(min_length=1,max_length=4000)
    concepts: list[Annotated[str, StringConstraints(strip_whitespace=True,min_length=1,max_length=240)]] = Field(min_length=1,max_length=20)
    source: Literal["draft","auto","en","te","hi","mixed"] = "draft"
    version: str | None = None


class Decision(BaseModel):
    version: str
    verdict: Literal["Correct","Partially correct","Incorrect","Insufficient evidence"]
    notes: str = Field(max_length=2000)


async def review_target(uid,index,user,response):
    response.headers["Cache-Control"] = "no-store"
    row = await lookup(uid,user)
    if row["status"] not in ("submitted","published") or not 0 <= index < len(row["questions"]):
        raise HTTPException(404,"No submitted answer.")
    return row, {"_id":f"{uid}:{index}"}


async def submitted_text(row,index,source):
    if row.get("mode")!="live":
        return row["answers"][index]
    clips = sorted((r["started"],key,r) for key,r in row.get("runs",{}).items()
                   if r["question"]==index and r["chunks"])
    parts = []
    for _,key,run in clips:
        if source=="draft":
            parts.append(" ".join(s["text"] for s in run["segments"]))
        else:
            saved = await get_database().transcript_reviews.find_one(
                {"_id":key+":"+source,"assignment":row["id"],"version":1})
            if not saved:
                raise HTTPException(409,"Transcribe every clip for this question in the selected mode first.")
            parts.append(saved["transcript"]["text"])
    if not parts or any(not part.strip() for part in parts):
        raise HTTPException(422,"A clip has no recognized words. Check the recordings before evaluating.")
    return "\n".join(parts)


answer_lock = asyncio.Lock()


@router.get("/{uid}/answers/{index}/review")
async def read_analysis(uid: str,index: int,response: Response,user: User = staff):
    _,query = await review_target(uid,index,user,response)
    return await get_database().answer_reviews.find_one(query,{"_id":0}) or {}


@router.post("/{uid}/answers/{index}/review")
async def analyze_submission(uid: str,index: int,body: AnswerGuide,response: Response,user: User = staff):
    from ...core.nlp.answer_review import analyze, tokens

    row,query = await review_target(uid,index,user,response)
    if not tokens(body.reference) or not all(tokens(c) for c in body.concepts):
        raise HTTPException(422,"Enter a reference and readable concepts.")
    answer = await submitted_text(row,index,body.source)
    if len(answer)>30000:
        raise HTTPException(422,"Answer exceeds the 30,000 character analysis limit.")
    async with answer_lock:
        try:
            result = await asyncio.to_thread(analyze,row["questions"][index],answer,body.reference,body.concepts)
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
        if row.get("mode") == "live":
            result["transcription_check"] = await transcript_quality(row,index,body.source)
        record = dict(guide=body.model_dump(exclude={"version"}),answer=answer,result=result,
                      version=str(uuid4()),reviewer=user.id,updated=time.time())
        reviews = get_database().answer_reviews
        if body.version is None:
            previous = await reviews.find_one_and_update(query,{"$setOnInsert":record},upsert=True)
            ok = previous is None
        else:
            write = await reviews.replace_one({**query,"version":body.version},record)
            ok = write.matched_count
        if not ok:
            raise HTTPException(409,"Review changed. Reopen this assignment.")
    return record


@router.put("/{uid}/answers/{index}/review")
async def decide(uid: str,index: int,body: Decision,response: Response,user: User = staff):
    _,query = await review_target(uid,index,user,response)
    decision = dict(verdict=body.verdict,notes=body.notes.strip(),reviewer=user.id,at=time.time())
    updated = await get_database().answer_reviews.find_one_and_update(
        {**query,"version":body.version},{"$set":{"decision":decision,"version":str(uuid4())}},
        {"_id":0},return_document=ReturnDocument.AFTER)
    if not updated:
        raise HTTPException(409,"Review changed. Reopen this assignment.")
    return updated


class CoachingConsent(BaseModel):
    observations: bool = Field(default=False, strict=True)
    allowed: bool = Field(strict=True)


class CoachingRequest(BaseModel):
    language: Literal["English","Hindi","Telugu"] = "English"
    source: Literal["draft","auto","en","te","hi","mixed"] = "draft"


@router.put("/{uid}/coaching-consent")
async def coaching_consent(uid: str, body: CoachingConsent, user: User = candidate):
    if user.role != UserRole.CANDIDATE:
        raise HTTPException(403,"Only the candidate can change consent.")
    consent = {"allowed":body.allowed,"observations":body.allowed and body.observations,"updated":time.time(),"version":str(uuid4())}
    result = await collection().update_one(
        {"id":uid,"candidate_id":user.id,"status":{"$in":["assigned","started","submitted"]}},
        {"$set":{"coaching_consent":consent}})
    if not result.matched_count:
        raise HTTPException(409,"Reopen the assessment to check its status.")
    from .account_ops import audit
    await audit("coaching_allowed" if body.allowed else "coaching_withdrawn", user.id, uid)
    return consent


coaching_lock = asyncio.Lock()


@router.post("/{uid}/answers/{index}/coaching")
async def coaching(uid: str,index: int,body: CoachingRequest,response: Response,user: User = staff):
    import hashlib
    from ...core.llm.llm_engine import LLMEngine, InvalidDraft, ProviderUnavailable

    row,_ = await review_target(uid,index,user,response)
    consent = row.get("coaching_consent",{})
    if not consent.get("allowed"):
        raise HTTPException(403,"Candidate consent is required.")
    if row["status"]!="submitted" or coaching_lock.locked():
        raise HTTPException(409,"Check the assessment status or retry when the model is free.")
    answer = await submitted_text(row,index,body.source)
    question = row["questions"][index]
    if not answer.strip() or len((answer+question).encode())>11500:
        raise HTTPException(422,"Answer missing or exceeds the local model limit. Review manually.")
    evidence = []
    for i,line in enumerate(answer.splitlines()):
        if not line.strip():
            continue
        key = hashlib.sha256(f"{uid}/{index}/{i}/{line}".encode()).hexdigest()[:16]
        evidence.append({"id":f"Q{index+1}-{key}","text":line})
    if row.get("mode")=="live" and consent.get("observations"):
        for n,line in enumerate(await summaries(row,index,body.source)):
            if sum(len(e["text"].encode()) for e in evidence)+len(line.encode())>13500 or len(evidence)>=40:
                break
            evidence.append({"id":f"Q{index+1}-capture-{n+1}", "text":line})
    if len(evidence)>40:
        raise HTTPException(422,"Too many evidence lines. Review manually.")
    query = {"id":uid,**scope(user),"status":"submitted","coaching_consent.version":consent["version"],
             "coaching_consent.allowed":True}
    async with coaching_lock:
        if not await collection().find_one(query,{"id":1}):
            raise HTTPException(409,"Consent or submission changed.")
        from ...governance import policy
        config = await policy(get_database())
        if not config.coaching_enabled:
            raise HTTPException(409, "Local AI coaching is disabled by the administrator.")
        engine = LLMEngine()
        engine.model = config.active_llm_model
        try:
            draft = await engine.process(dict(question=question,evidence=evidence,language=body.language))
        except ProviderUnavailable as exc:
            raise HTTPException(503,"Local Ollama model unavailable. Manual evaluation remains available.") from exc
        except InvalidDraft as exc:
            raise HTTPException(502,"Invalid draft or unmatched evidence. Review manually or retry.") from exc
        finally:
            await engine.shutdown()
    if not await collection().find_one(query,{"id":1}):
        raise HTTPException(409,"Consent or submission changed. Draft discarded.")
    if (await policy(get_database())).revision != config.revision:
        raise HTTPException(409, "Policy changed. Draft discarded.")
    return dict(draft=draft,model=engine.model,language=body.language,evidence=evidence)


@router.get("/{uid}/interview-report")
async def interview_report(uid: str,response: Response,user: User = Depends(get_current_user)):
    from .interview_report import public_report
    response.headers["Cache-Control"]="no-store"
    row = await lookup(uid,user)
    if row.get("mode")!="live" or row["status"]!="published":
        raise HTTPException(404,"No published interview report.")
    return public_report(row)


@router.get("/{uid}/overview")
async def interview_overview(uid: str,response: Response,user: User = staff):
    from .interview_report import overview
    response.headers["Cache-Control"]="no-store"
    row = await lookup(uid,user)
    if row.get("mode")!="live" or row["status"] not in ("submitted","published"):
        raise HTTPException(404,"No submitted interview.")
    return await overview(row)


@router.get("/{uid}/communication")
async def communication(uid: str, response: Response, user: User = Depends(get_current_user)):
    from .interview_report import communication_summary
    response.headers["Cache-Control"] = "no-store"
    row = await lookup(uid, user)
    if not row.get("native_language") or row["status"] not in ("submitted", "published"):
        raise HTTPException(404, "No completed communication assessment.")
    if user.role == UserRole.CANDIDATE and row["status"] != "published":
        raise HTTPException(404, "Results not published.")
    history = collection().find({
        "owner_id": row["owner_id"], "candidate_id": row["candidate_id"],
        "native_language": row["native_language"], "questions": row["questions"],
        "status": "published", "submitted": {"$lt": row["submitted"]},
    }).sort("submitted", -1).limit(4)
    return [await communication_summary(row)] + [await communication_summary(old) async for old in history]
