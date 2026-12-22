"""Shared account writes and audit events. Never log a password, token or code."""
import hashlib
import logging
import time

from fastapi import HTTPException
from pydantic import EmailStr, TypeAdapter, ValidationError
from pymongo.errors import DuplicateKeyError

from ...database import get_database
from ...repositories.user_repo import user_repo


def live_session(user, sid):
    return bool(user and user.is_active and sid and sid == user.auth_session)


async def audit(action, actor, target=None):
    try:
        await get_database().auth_events.insert_one(
            {"at": time.time(), "action": action, "actor": actor, "target": target})
    except Exception:
        logging.getLogger(__name__).error("Could not persist account event %s", action)


def name(value):
    if not 1 <= len(value.strip()) <= 100:
        raise HTTPException(422, "Enter a name up to 100 characters")
    return value.strip()


def new_password(value):
    if len(value) < 12 or len(value.encode()) > 72 or not value.strip():
        raise HTTPException(422, "Use 12 or more characters and no more than 72 bytes")
    return value


def code_hash(code):
    return hashlib.sha256(code.strip().encode()).hexdigest()


async def new_user(payload):
    try:
        email = TypeAdapter(EmailStr).validate_python(payload.email.strip())
    except ValidationError as exc:
        raise HTTPException(422, "Enter a valid email address") from exc
    full_name = name(payload.full_name)
    password = new_password(payload.password)
    try:
        return await user_repo.create_user(email, password, full_name, payload.role)
    except (DuplicateKeyError, ValueError) as exc:
        raise HTTPException(409, "Account already exists") from exc
    except Exception as exc:
        raise HTTPException(503, "Account storage unavailable") from exc
