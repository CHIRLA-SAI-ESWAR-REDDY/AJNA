"""Scheduled written assessments. Each invitation owns one independent attempt."""
import asyncio
import time
from uuid import uuid4
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints
from pymongo import ReturnDocument

from ...database import get_database, get_users_collection
from ...models.user import User, UserRole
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
    questions: list[Prompt] = Field(min_length=1, max_length=20)
    opens: float | None = None
    due: float
    mode: Literal["written", "live"] = "written"
    seconds: int = Field(default=120, ge=30, le=600)


class Revision(BaseModel):
    revision: int = Field(ge=0)


class Responses(Revision):
    answers: list[Answer] = Field(min_length=1, max_length=20)
    submit: bool = False


class QuestionFeedback(BaseModel):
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


@router.post("", status_code=201)
async def assign(body: Schedule, user: User = staff):
    now = time.time()
    opens = now if body.opens is None else body.opens
    if not body.title.strip() or body.due <= max(now, opens):
        raise HTTPException(422, "Enter a title and a future deadline after opening.")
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
                         seconds=body.seconds, position=0, total=len(body.questions)))
    await collection().insert_many(rows)
    return {"assessment_id": group, "count": len(rows)}


@router.get("")
async def inbox(offset: int = Query(0, ge=0), user: User = Depends(get_current_user)):
    cursor = collection().find(scope(user), {"_id": 0, "questions": 0, "answers": 0, "review": 0, "runs": 0})
    return [view(row, user) async for row in cursor.sort([("created", -1), ("id", 1)]).skip(offset).limit(25)]


async def lookup(uid, user):
    doc = await collection().find_one({"id": uid, **scope(user)})
    if not doc:
        raise HTTPException(404, "Assignment not found.")
    return doc


@router.get("/{uid}")
async def detail(uid: str, user: User = Depends(get_current_user)):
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
    return await transition(uid, user, body.revision, "assigned",
                            {"status": "started", "started": time.time()}, True)


@router.put("/{uid}/answers")
async def answer(uid: str, body: Responses, user: User = candidate):
    if user.role != UserRole.CANDIDATE:
        raise HTTPException(403, "Candidate account required.")
    doc = await lookup(uid, user)
    if doc.get("mode") == "live":
        raise HTTPException(409, "Use the interview controls.")
    if len(body.answers) != len(doc["questions"]) or (body.submit and not all(a.strip() for a in body.answers)):
        raise HTTPException(422, "Answer every question before submitting.")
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
            items.append(dict(rating=item.rating,comment=item.comment.strip()))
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
    allowed: bool = Field(strict=True)


class CoachingRequest(BaseModel):
    language: Literal["English","Hindi","Telugu"] = "English"
    source: Literal["draft","auto","en","te","hi","mixed"] = "draft"


@router.put("/{uid}/coaching-consent")
async def coaching_consent(uid: str, body: CoachingConsent, user: User = candidate):
    if user.role != UserRole.CANDIDATE:
        raise HTTPException(403,"Only the candidate can change consent.")
    consent = {"allowed":body.allowed,"updated":time.time(),"version":str(uuid4())}
    result = await collection().update_one(
        {"id":uid,"candidate_id":user.id,"status":{"$in":["assigned","started","submitted"]}},
        {"$set":{"coaching_consent":consent}})
    if not result.matched_count:
        raise HTTPException(409,"Reopen the assessment to check its status.")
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
    if len(evidence)>40:
        raise HTTPException(422,"Too many evidence lines. Review manually.")
    query = {"id":uid,**scope(user),"status":"submitted","coaching_consent.version":consent["version"],
             "coaching_consent.allowed":True}
    async with coaching_lock:
        if not await collection().find_one(query,{"id":1}):
            raise HTTPException(409,"Consent or submission changed.")
        engine = LLMEngine()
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
