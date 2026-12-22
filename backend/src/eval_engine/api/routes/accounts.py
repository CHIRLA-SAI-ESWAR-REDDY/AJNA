"""Account administration, self-service profile and administrator-assisted recovery."""
import secrets
import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from pymongo import ReturnDocument

from ...core.auth.security import hash_password, verify_password
from ...database import get_database, get_users_collection
from ...models.user import User, UserResponse, UserRole, RegisterRequest
from .auth import get_current_user, require_roles, to_user_response
from .account_ops import audit, code_hash, name, new_password, new_user

router = APIRouter(prefix="/api", tags=["Accounts"])
admin_only = Depends(require_roles([UserRole.ADMIN]))
signed_in = Depends(get_current_user)
REVOKE = {"auth_session": "", "refresh_id": "", "reset_hash": "", "reset_until": ""}


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Profile(Input):
    full_name: str


class ChangePassword(Input):
    current_password: str
    new_password: str


class Reset(Input):
    email: str
    code: str = Field(min_length=1, max_length=128)
    new_password: str


class Access(Input):
    is_active: bool | None = None
    role: Literal["candidate", "evaluator"] | None = None


def non_admin(uid, actor):
    if actor.id == uid:
        raise HTTPException(403, "You cannot change your own access")
    return {"id": uid, "role": {"$in": ["candidate", "evaluator"]}}


async def change_secret(query, value, event):
    password = hash_password(new_password(value))
    doc = await get_users_collection().find_one_and_update(
        {**query, "is_active": True},
        {"$set": {"hashed_password": password}, "$unset": REVOKE},
        {"id": 1})
    if not doc:
        raise HTTPException(400, "Invalid or expired code or login")
    await audit(event, doc["id"])
    return {"status": "sign_in_again"}


@router.patch("/auth/me", response_model=UserResponse)
async def edit_profile(payload: Profile, user: User = signed_in):
    doc = await get_users_collection().find_one_and_update(
        {"id": user.id, "is_active": True, "auth_session": user.auth_session},
        {"$set": {"full_name": name(payload.full_name)}}, return_document=ReturnDocument.AFTER)
    if not doc:
        raise HTTPException(401, "Sign in again")
    await audit("profile_updated", user.id)
    return to_user_response(User(**doc))


@router.post("/auth/password")
async def password(payload: ChangePassword, user: User = signed_in):
    if not verify_password(payload.current_password, user.hashed_password):
        raise HTTPException(400, "Current password is incorrect")
    return await change_secret({"id": user.id, "auth_session": user.auth_session},
                               payload.new_password, "password_changed")


@router.post("/auth/reset")
async def reset(payload: Reset):
    return await change_secret(
        {"email": payload.email.strip().lower(), "reset_hash": code_hash(payload.code),
         "reset_until": {"$gt": time.time()}, "role": {"$in": ["candidate","evaluator"]}},
        payload.new_password, "password_reset")


@router.get("/admin/users", response_model=list[UserResponse])
async def users(offset: int = Query(0, ge=0), actor: User = admin_only):
    cursor = get_users_collection().find({}, {"_id": 0, **{k: 1 for k in UserResponse.model_fields}})
    return [UserResponse(**doc) async for doc in cursor.sort("id", 1).skip(offset).limit(50)]


@router.post("/admin/users", response_model=UserResponse, status_code=201)
async def create(payload: RegisterRequest, actor: User = admin_only):
    if payload.role not in (UserRole.CANDIDATE, UserRole.EVALUATOR):
        raise HTTPException(403, "Provision administrators from the local console")
    user = await new_user(payload)
    await audit("created_" + user.role.value, actor.id, user.id)
    return to_user_response(user)


@router.patch("/admin/users/{uid}", response_model=UserResponse)
async def change(uid: str, payload: Access, actor: User = admin_only):
    updates = payload.model_dump(exclude_none=True)
    if len(updates) != 1:
        raise HTTPException(422, "Change one access setting at a time")
    doc = await get_users_collection().find_one_and_update(
        non_admin(uid, actor), {"$set": updates, "$unset": REVOKE}, return_document=ReturnDocument.AFTER)
    if not doc:
        raise HTTPException(404, "No editable account found")
    action = ("role_" + payload.role) if payload.role else ("activated" if payload.is_active else "deactivated")
    await audit(action, actor.id, uid)
    return to_user_response(User(**doc))


@router.post("/admin/users/{uid}/recovery")
async def recovery(uid: str, response: Response, actor: User = admin_only):
    code = secrets.token_urlsafe(24)
    result = await get_users_collection().update_one(
        {**non_admin(uid, actor), "is_active": True},
        {"$set": {"reset_hash": code_hash(code), "reset_until": time.time() + 900}})
    if not result.matched_count:
        raise HTTPException(404, "No active, editable account found")
    await audit("recovery_issued", actor.id, uid)
    response.headers["Cache-Control"] = "no-store"
    return {"code": code, "expires_in": 900}


@router.get("/admin/account-events")
async def events(actor: User = admin_only):
    return [row async for row in get_database().auth_events.find(
        {}, {"_id": 0, "at": 1, "action": 1, "actor": 1, "target": 1}).sort("at", -1).limit(100)]
