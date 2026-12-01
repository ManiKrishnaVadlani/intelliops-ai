import os
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from backend.db import session
from backend.rate_limit import limit_auth

router = APIRouter(dependencies=[Depends(limit_auth)])
bearer = HTTPBearer(auto_error=False)
hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
dummy_hash = hasher.hash(uuid4().hex)
DB = Annotated[object, Depends(session)]


class Credentials(BaseModel):
    email: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$"
        ),
    ]
    password: Annotated[str, StringConstraints(min_length=12, max_length=128)]


def signing_key():
    key = os.getenv("JWT_SECRET", "")
    if len(key.encode()) < 32:
        raise HTTPException(503, "Authentication is unconfigured")
    return key


def token(user_id, key):
    now = datetime.now(UTC)
    return {
        "access_token": jwt.encode(
            {
                "sub": str(user_id),
                "iss": "intelliops",
                "iat": now,
                "exp": now + timedelta(hours=1),
            },
            key,
            algorithm="HS256",
        ),
        "token_type": "bearer",
    }


def account(
    db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
):
    if credentials is None:
        return None
    try:
        claims = jwt.decode(
            credentials.credentials,
            signing_key(),
            algorithms=["HS256"],
            issuer="intelliops",
            options={"require": ["sub", "exp", "iat"]},
        )
        user_id = UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError) as error:
        raise HTTPException(401, "Invalid or expired session") from error
    if db is None:
        raise HTTPException(503, "Private workspaces are unavailable in this demo.")
    user = (
        db.execute(
            text("SELECT id, email, workspace_id, role FROM users WHERE id=:id"),
            {"id": user_id},
        )
        .mappings()
        .one_or_none()
    )
    if user is None:
        raise HTTPException(401, "Account is unavailable")
    return dict(user)


@router.post("/auth/register", status_code=201)
def register(payload: Credentials, db: DB):
    if (
        os.getenv("INTELLIOPS_PROFILE") == "free"
        or os.getenv("ALLOW_PUBLIC_REGISTRATION", "true").lower() != "true"
    ):
        raise HTTPException(403, "Public registration is disabled")
    key = signing_key()
    user_id, workspace_id = uuid4(), uuid4()
    db.execute(text("INSERT INTO workspaces VALUES (:id)"), {"id": workspace_id})
    try:
        db.execute(
            text("INSERT INTO users VALUES (:id,:email,:password,:ws,'owner')"),
            {
                "id": user_id,
                "email": payload.email.casefold(),
                "password": hasher.hash(payload.password),
                "ws": workspace_id,
            },
        )
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(409, "Account already registered") from error
    return token(user_id, key)


@router.post("/auth/login")
def login(payload: Credentials, db: DB):
    if db is None:
        raise HTTPException(503, "Private workspaces are unavailable in this demo.")
    key = signing_key()
    user = (
        db.execute(
            text("SELECT id,password_hash FROM users WHERE email=:email"),
            {"email": payload.email.casefold()},
        )
        .mappings()
        .one_or_none()
    )
    try:
        hasher.verify(user["password_hash"] if user else dummy_hash, payload.password)
    except (VerificationError, InvalidHashError) as error:
        raise HTTPException(401, "Invalid credentials") from error
    if user is None:
        raise HTTPException(401, "Invalid credentials")
    return token(user["id"], key)
