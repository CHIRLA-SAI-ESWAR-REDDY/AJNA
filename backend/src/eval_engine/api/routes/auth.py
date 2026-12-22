from ...database.collections import get_sessions_collection
from fastapi import Request, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional, List
import jwt
from ...models.user import (
    User, UserRole, UserResponse, LoginRequest, RegisterRequest,
    TokenResponse, RefreshTokenRequest, WSTicketRequest, WSTicketResponse
)
from ...core.auth.security import (
    verify_password, create_access_token,
    create_refresh_token, decode_token, create_ws_ticket
)
from ...repositories.user_repo import user_repo
from ...config import settings
import logging
import secrets
from ...database.collections import get_users_collection
from .account_ops import audit, new_user, live_session

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
security_scheme = HTTPBearer(auto_error=False)

def to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at
    )

async def get_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme)) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = credentials.credentials
    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type: access token expected"
            )
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload"
            )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired. Please refresh or log in again."
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials"
        )
        
    user = None
    try:
        user = await user_repo.get_by_id(user_id)
    except Exception as exc:
        raise HTTPException(503, "Account storage unavailable") from exc

    if not live_session(user, payload.get("sid")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account inactive or not found"
        )
    return user

def require_roles(allowed_roles: List[UserRole]):
    async def role_checker(current_user: User = Depends(get_current_user)):
        if current_user.role not in allowed_roles and current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: Requires role in {[r.value for r in allowed_roles]}"
            )
        return current_user
    return role_checker

async def check_session_access(session_id: str, user: User, *, active_only: bool = False):
    if not user.is_active or user.role not in (UserRole.EVALUATOR, UserRole.ADMIN):
        raise HTTPException(403, "Staff access required")
    query = {"id": session_id}
    if active_only:
        query["status"] = "active"
    if user.role != UserRole.ADMIN:
        query["owner_id"] = user.id
    try:
        match = await get_sessions_collection().find_one(query, {"_id": 1})
    except Exception as exc:
        raise HTTPException(503, "Session storage unavailable") from exc
    if match is None:
        raise HTTPException(404, "Session not found")


async def authorize_session_request(
    request: Request, current_user: User = Depends(get_current_user)
):
    if "session_id" in request.path_params:
        await check_session_access(request.path_params["session_id"], current_user)


def issue(user, sid, nonce):
    claims = {"sub": user.id, "sid": sid, "role": user.role.value}
    return TokenResponse(
        access_token=create_access_token(claims),
        refresh_token=create_refresh_token({**claims, "jti": nonce}),
        expires_in=settings.jwt_access_token_expire_minutes * 60,
        user=to_user_response(user)
    )


async def sign_in(user):
    sid, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    try:
        result = await get_users_collection().update_one(
            {"id": user.id, "is_active": True, "hashed_password": user.hashed_password,
             "role": user.role.value, "auth_session": user.auth_session},
            {"$set": {"auth_session": sid, "refresh_id": nonce}})
    except Exception as exc:
        raise HTTPException(503, "Account storage unavailable") from exc
    if not result.matched_count:
        raise HTTPException(409, "Account changed. Sign in again.")
    await audit("login", user.id)
    return issue(user, sid, nonce)


@router.post("/login", response_model=TokenResponse)
async def login(credentials: LoginRequest):
    try:
        user = await user_repo.get_by_email(credentials.email)
    except Exception as exc:
        raise HTTPException(503, "Account storage unavailable") from exc
    if not user or not verify_password(credentials.password, user.hashed_password) or not user.is_active:
        await audit("login_denied", user.id if user else None)
        raise HTTPException(401, "Invalid credentials or inactive account")
    return await sign_in(user)


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(payload: RegisterRequest):
    if payload.role != UserRole.CANDIDATE:
        raise HTTPException(403, "Staff accounts require provisioning")
    user = await new_user(payload)
    await audit("registered", user.id)
    return await sign_in(user)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token_endpoint(payload: RefreshTokenRequest):
    try:
        claims = decode_token(payload.refresh_token)
        if claims.get("type") != "refresh" or not all(claims.get(k) for k in ("sid","sub","jti","exp")):
            raise ValueError()
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise HTTPException(401, "Sign in again") from exc
    nonce = secrets.token_urlsafe(24)
    try:
        doc = await get_users_collection().find_one_and_update(
            {"id": claims["sub"], "is_active": True, "auth_session": claims["sid"],
             "refresh_id": claims["jti"]}, {"$set": {"refresh_id": nonce}})
    except Exception as exc:
        raise HTTPException(503, "Account storage unavailable") from exc
    if not doc:
        raise HTTPException(401, "Sign in again")
    await audit("refresh", claims["sub"])
    return issue(User(**doc), claims["sid"], nonce)


@router.post("/logout")
async def logout(user: User = Depends(get_current_user)):
    await get_users_collection().update_one(
        {"id":user.id, "auth_session":user.auth_session},
        {"$unset":{"auth_session":"","refresh_id":""}})
    await audit("logout",user.id)
    return {"status":"signed_out"}


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return to_user_response(current_user)

@router.post("/ws-ticket", response_model=WSTicketResponse)
async def get_websocket_ticket(
    payload: WSTicketRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Generates a cryptographically secure, single-use ticket for establishing
    a WebSocket connection without passing long-lived credentials in URLs.
    """
    if current_user.role not in (UserRole.ADMIN, UserRole.EVALUATOR):
        raise HTTPException(403, "Staff stream access required")
    await check_session_access(payload.session_id, current_user, active_only=True)
    ticket = create_ws_ticket(
        user_id=current_user.id,
        session_id=payload.session_id,
        role=current_user.role.value, auth_session=current_user.auth_session
    )
    return WSTicketResponse(
        ticket=ticket,
        session_id=payload.session_id,
        expires_in=settings.ws_ticket_expire_seconds
    )
