from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import asyncpg
import bcrypt
import jwt
from asyncpg.exceptions import UniqueViolationError
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings
from app.core.errors import DatabaseUnavailableError
from app.modules.users.repository import (
    create_user,
    fetch_user_by_account,
    fetch_user_by_id,
    touch_last_login,
    update_user_nickname,
)
from app.modules.users.schemas import (
    AuthTokenResponse,
    LoginRequest,
    ProfileResponse,
    ProfileUpdateRequest,
    RegisterRequest,
    UserPublic,
)

bearer_scheme = HTTPBearer(auto_error=False)


async def register_user(request: RegisterRequest) -> AuthTokenResponse:
    try:
        user = await create_user(
            account=request.account,
            password_hash=_hash_password(request.password),
            nickname=request.nickname,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "INVALID_PASSWORD", "message": str(exc)}) from exc
    except UniqueViolationError as exc:
        raise HTTPException(
            status_code=409, detail={"code": "ACCOUNT_EXISTS", "message": "Account already exists"}
        ) from exc
    except asyncpg.PostgresError as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "DATABASE_SCHEMA_UNAVAILABLE", "message": "Database schema is not ready"},
        ) from exc
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc
    return _token_response(user)


async def login_user(request: LoginRequest) -> AuthTokenResponse:
    try:
        user = await fetch_user_by_account(request.account)
    except asyncpg.PostgresError as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "DATABASE_SCHEMA_UNAVAILABLE", "message": "Database schema is not ready"},
        ) from exc
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc

    try:
        password_ok = user is not None and _verify_password(request.password, user["password_hash"])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "INVALID_PASSWORD", "message": str(exc)}) from exc

    if not password_ok:
        raise HTTPException(
            status_code=401, detail={"code": "INVALID_CREDENTIALS", "message": "Invalid account or password"}
        )
    await touch_last_login(user["id"])
    return _token_response(user)


async def ensure_dev_user() -> UserPublic:
    settings = get_settings()
    existing = await fetch_user_by_account(settings.dev_default_account)
    if existing is not None:
        return _public_user(existing)
    try:
        user = await create_user(
            account=settings.dev_default_account,
            password_hash=_hash_password(settings.dev_default_password),
            nickname="Android Dev",
        )
    except UniqueViolationError:
        user = await fetch_user_by_account(settings.dev_default_account)
    return _public_user(user)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> UserPublic:
    if credentials is None:
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "Missing bearer token"})

    try:
        payload = jwt.decode(
            credentials.credentials, get_settings().jwt_secret_key, algorithms=[get_settings().jwt_algorithm]
        )
        user_id = UUID(str(payload["sub"]))
        user = await fetch_user_by_id(user_id)
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=401, detail={"code": "INVALID_TOKEN", "message": "Invalid bearer token"}
        ) from exc
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc
    except asyncpg.PostgresError as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "DATABASE_SCHEMA_UNAVAILABLE", "message": "Database schema is not ready"},
        ) from exc

    if user is None:
        raise HTTPException(status_code=401, detail={"code": "INVALID_TOKEN", "message": "User no longer exists"})
    return _public_user(user)


async def get_optional_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> UserPublic | None:
    if credentials is None:
        return None
    return await get_current_user(credentials)


async def update_current_user_profile(user_id: str, request: ProfileUpdateRequest) -> ProfileResponse:
    try:
        user = await update_user_nickname(user_id=UUID(user_id), nickname=request.nickname)
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc
    except asyncpg.PostgresError as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "DATABASE_SCHEMA_UNAVAILABLE", "message": "Database schema is not ready"},
        ) from exc

    if user is None:
        raise HTTPException(status_code=404, detail={"code": "USER_NOT_FOUND", "message": "User not found"})
    return ProfileResponse(user=_public_user(user))


def _token_response(user: dict[str, Any]) -> AuthTokenResponse:
    public_user = _public_user(user)
    return AuthTokenResponse(access_token=_create_access_token(public_user.id), user=public_user)


def _public_user(user: dict[str, Any]) -> UserPublic:
    return UserPublic(id=str(user["id"]), account=user["account"], nickname=user.get("nickname"))


def _create_access_token(user_id: str) -> str:
    settings = get_settings()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": user_id, "exp": expires_at}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def _hash_password(password: str) -> str:
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 72:
        raise ValueError("password cannot be longer than 72 bytes")
    return bcrypt.hashpw(password_bytes, bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, password_hash: str) -> bool:
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 72:
        raise ValueError("password cannot be longer than 72 bytes")
    return bcrypt.checkpw(password_bytes, password_hash.encode("utf-8"))
