"""Email/password auth: bcrypt + signed cookie sessions in Postgres."""
from __future__ import annotations

import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from fastapi import Cookie, Depends, HTTPException, Request
from itsdangerous import BadSignature, URLSafeSerializer

from db import conn

SESSION_SECRET = os.environ["SESSION_SECRET"]
SESSION_COOKIE = "phtnai_session"
SESSION_TTL = timedelta(days=14)

_serializer = URLSafeSerializer(SESSION_SECRET, salt="phtnai.session")

Role = str  # 'admin' | 'operator' | 'viewer'


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except ValueError:
        return False


def create_session(user_id: int) -> str:
    sid = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + SESSION_TTL
    with conn() as c, c.cursor() as cur:
        cur.execute(
            "INSERT INTO sessions(id,user_id,expires_at) VALUES (%s,%s,%s)",
            (sid, user_id, expires),
        )
    return _serializer.dumps(sid)


def destroy_session(cookie_value: str) -> None:
    try:
        sid = _serializer.loads(cookie_value)
    except BadSignature:
        return
    with conn() as c, c.cursor() as cur:
        cur.execute("DELETE FROM sessions WHERE id=%s", (sid,))


def _resolve_user(cookie_value: Optional[str]) -> Optional[dict]:
    if not cookie_value:
        return None
    try:
        sid = _serializer.loads(cookie_value)
    except BadSignature:
        return None
    with conn() as c, c.cursor() as cur:
        cur.execute(
            """
            SELECT u.id, u.email, u.role, s.expires_at
              FROM sessions s JOIN users u ON u.id = s.user_id
             WHERE s.id = %s
            """,
            (sid,),
        )
        row = cur.fetchone()
    if not row:
        return None
    if row["expires_at"] < datetime.now(timezone.utc):
        return None
    return {"id": row["id"], "email": row["email"], "role": row["role"]}


def default_user() -> dict:
    """Open-access fallback. Login has been removed from the product, so any
    request without a valid session is served as the bootstrap admin. Picks the
    lowest-id admin (or any user) and creates one if the table is empty so runs
    always have a valid ``started_by`` FK."""
    with conn() as c, c.cursor() as cur:
        cur.execute("SELECT id, email, role FROM users WHERE role='admin' ORDER BY id LIMIT 1")
        row = cur.fetchone()
        if not row:
            cur.execute("SELECT id, email, role FROM users ORDER BY id LIMIT 1")
            row = cur.fetchone()
        if not row:
            cur.execute(
                "INSERT INTO users(email,password_hash,role) VALUES (%s,%s,'admin') "
                "RETURNING id, email, role",
                ("admin@phtn.ai", hash_password(secrets.token_urlsafe(24))),
            )
            row = cur.fetchone()
    return {"id": row["id"], "email": row["email"], "role": row["role"]}


def current_user(
    session_cookie: Optional[str] = Cookie(default=None, alias=SESSION_COOKIE),
) -> dict:
    user = _resolve_user(session_cookie)
    if user is None:
        return default_user()
    return user


def require_role(*roles: Role):
    def _dep(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(status_code=403, detail="forbidden")
        return user

    return _dep


def maybe_user_from_request(request: Request) -> Optional[dict]:
    return _resolve_user(request.cookies.get(SESSION_COOKIE))
