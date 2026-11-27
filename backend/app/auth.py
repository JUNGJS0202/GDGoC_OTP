"""아이디·비밀번호 로그인과 세션 쿠키.

- 비밀번호: 표준 라이브러리 scrypt(메모리를 많이 쓰는 해시)로만 저장한다. 평문·단순 SHA는 쓰지 않는다.
  해시 계산(약 50ms)은 CPU 작업이라 asyncio.to_thread로 돌려 이벤트 루프를 막지 않는다.
- 세션: 로그인하면 랜덤 토큰을 쿠키(HttpOnly; Secure; SameSite=Lax)로 주고, DB에는 토큰의 SHA-256만 저장한다.
  SameSite=Lax라 다른 사이트에서 보낸 POST·DELETE에는 쿠키가 붙지 않는다(CSRF 방어).
- API는 `user: dict = Depends(current_user)`를 받으면 로그인을 요구한다 (없으면 401).
- 누구나 가입할 수 있어서 LLM 비용을 막는 한도: 서버 전체 시간당 가입 수, 사용자당 하루 업로드 수(main.py),
  같은 아이디의 연속 로그인 실패. 인스턴스가 1개라 실패 횟수는 메모리에 둔다.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import re
import secrets
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel

from .config import settings
from .db import now

COOKIE = "otp_session"
# 학습 메이트(펫) ID. 이름·그림·성격은 프론트가 ID에 매칭한다. 새 캐릭터는 뒤에 추가만 하고,
# 이미 쓴 ID의 의미를 바꾸거나 다시 쓰지 않는다 (고른 사용자에게 다른 캐릭터가 보이게 됨)
PET_IDS = ("pet1", "pet2", "pet3", "pet4")   # 오티 · 실피 · 포포 · 복치 (frontend/js/pet.js · mates.js)
PET_CHOICES = PET_IDS + ("none",)       # none = 펫 없이 사용
USERNAME_RE = re.compile(r"^[a-z0-9_.-]{3,32}$")
PASSWORD_MIN, PASSWORD_MAX = 8, 128

# scrypt 매개변수: N=2^14, r=8 → 메모리 약 16MB, 한 번에 수십 ms
_N, _R, _P = 2 ** 14, 8, 1


class AuthError(Exception):
    """main.py의 APIError와 같은 모양으로 응답한다 ({"error": {"code", "message", "field"?}}).
    field = 문제가 된 입력칸 (username | password). 프론트가 그 칸에 빨간 테두리와 문구를 단다."""

    def __init__(self, status: int, code: str, message: str, field: str | None = None):
        self.status, self.code, self.message, self.field = status, code, message, field


# 가입 규칙마다 다른 문구 (frontend/js/views/login.js · mock.js 도 같은 문구를 쓴다)
_USERNAME_CHARS_RE = re.compile(r"^[a-z0-9_.-]*$")


def username_problem(username: str) -> str | None:
    """아이디가 USERNAME_RE를 어긴 이유 한 문장. 문제없으면 None."""
    if not username:
        return "아이디를 입력해 주세요."
    if not _USERNAME_CHARS_RE.match(username):
        return "영문 소문자, 숫자, _ . - 만 쓸 수 있어요."
    if not 3 <= len(username) <= 32:
        return "아이디는 3~32자로 입력해 주세요."
    return None


def password_problem(password: str) -> str | None:
    if not password:
        return "비밀번호를 입력해 주세요."
    if len(password) < PASSWORD_MIN:
        return f"비밀번호는 {PASSWORD_MIN}자 이상 입력해 주세요."
    if len(password) > PASSWORD_MAX:
        return f"비밀번호는 {PASSWORD_MAX}자 이하로 입력해 주세요."
    return None


# ------------------------------------------------------------------ 비밀번호 해시

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    b = lambda x: base64.b64encode(x).decode()   # noqa: E731
    return f"scrypt${_N}${_R}${_P}${b(salt)}${b(h)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, n, r, p, salt, h = stored.split("$")
        if algo != "scrypt":
            return False
        want = base64.b64decode(h)
        got = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=len(want))
        return hmac.compare_digest(got, want)
    except Exception:
        return False


# 없는 아이디로 로그인할 때도 해시 한 번을 계산해서, 응답 시간으로 아이디가 있는지 알 수 없게 한다
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# ------------------------------------------------------------------ 한도 (메모리, 인스턴스 1개 전제)

_failures: dict[str, deque] = defaultdict(deque)   # 아이디 → 실패 시각들
_signups: deque = deque()                           # 최근 가입 시각들
FAIL_WINDOW = 15 * 60


def _recent(q: deque, window: float) -> int:
    t = time.time()
    while q and q[0] < t - window:
        q.popleft()
    return len(q)


def reset_limits() -> None:
    """테스트용."""
    _failures.clear()
    _signups.clear()


# ------------------------------------------------------------------ 세션

async def _create_session(request: Request, response: Response, user_id: int) -> None:
    db = request.app.state.db
    token = secrets.token_urlsafe(32)
    t = now()
    await db.execute("DELETE FROM auth_sessions WHERE expires_at < $1", t)   # 만료된 것 정리 (가끔 하면 충분)
    await db.execute("INSERT INTO auth_sessions (token_hash, user_id, created_at, expires_at) VALUES ($1,$2,$3,$4)",
                     _token_hash(token), user_id, t, t + settings.session_days * 86400)
    response.set_cookie(COOKIE, token, max_age=settings.session_days * 86400, httponly=True,
                        secure=settings.cookie_secure, samesite="lax", path="/")


def _user_view(u: dict) -> dict:
    # pet_enabled는 pet_id에서 계산한 편의 값 (예전 A/B 필드 이름을 쓰는 화면용)
    return {"user_id": u["id"], "username": u["username"], "pet_id": u["pet_id"], "pet_enabled": u["pet_id"] in PET_IDS}


def _check_pet(pet_id: str | None) -> None:
    if pet_id not in PET_CHOICES:
        raise AuthError(400, "E_BAD_PET", f"학습 메이트는 {', '.join(PET_CHOICES)} 중 하나예요.")


async def optional_user(request: Request) -> dict | None:
    """쿠키가 가리키는 사용자 (없거나 만료면 None)."""
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    return await request.app.state.db.fetchrow(
        "SELECT u.id, u.username, u.pet_id FROM auth_sessions s JOIN users u ON u.id = s.user_id"
        " WHERE s.token_hash=$1 AND s.expires_at > $2", _token_hash(token), now())


async def current_user(user: dict | None = Depends(optional_user)) -> dict:
    """로그인 필수 API에 거는 의존성."""
    if not user:
        raise AuthError(401, "E_AUTH_REQUIRED", "로그인이 필요해요.")
    return user


# ------------------------------------------------------------------ API

router = APIRouter(prefix="/api/auth")


class SignupIn(BaseModel):
    username: str
    password: str
    pet_id: str | None = None    # pet1|pet2|pet3|pet4|none. 없으면 NULL → 로그인 뒤 선택 화면


class LoginIn(BaseModel):
    username: str
    password: str


class MeIn(BaseModel):
    pet_id: str


class PasswordIn(BaseModel):
    current_password: str
    new_password: str


@router.post("/signup", status_code=201)
async def signup(body: SignupIn, request: Request, response: Response):
    username = body.username.strip().lower()
    if msg := username_problem(username):
        raise AuthError(400, "E_BAD_USERNAME", msg, "username")
    if not USERNAME_RE.match(username):   # username_problem과 같은 규칙이지만, 둘이 어긋나도 규칙은 지킨다
        raise AuthError(400, "E_BAD_USERNAME", "영문 소문자, 숫자, _ . - 로 3~32자를 입력해 주세요.", "username")
    if msg := password_problem(body.password):
        raise AuthError(400, "E_BAD_PASSWORD", msg, "password")
    if _recent(_signups, 3600) >= settings.max_signups_per_hour:
        raise AuthError(429, "E_RATE_LIMIT", "지금은 가입이 많아요. 잠시 뒤에 다시 시도해 주세요.")
    if body.pet_id is not None:
        _check_pet(body.pet_id)
    pw_hash = await asyncio.to_thread(hash_password, body.password)
    db = request.app.state.db
    uid = await db.fetchval(
        "INSERT INTO users (username, password_hash, pet_id, created_at) VALUES ($1,$2,$3,$4)"
        " ON CONFLICT (username) DO NOTHING RETURNING id", username, pw_hash, body.pet_id, now())
    if uid is None:
        raise AuthError(409, "E_USERNAME_TAKEN", "이미 가입된 아이디라 쓸 수 없어요.", "username")
    _signups.append(time.time())
    await db.execute("INSERT INTO events (user_id, type, payload, created_at) VALUES ($1,$2,$3,$4)",
                     uid, "signup", {"pet_id": body.pet_id}, now())
    await _create_session(request, response, uid)
    return _user_view({"id": uid, "username": username, "pet_id": body.pet_id})


@router.post("/login")
async def login(body: LoginIn, request: Request, response: Response):
    username = body.username.strip().lower()
    if not username:
        raise AuthError(400, "E_BAD_USERNAME", "아이디를 입력해 주세요.", "username")
    if not body.password:
        raise AuthError(400, "E_BAD_PASSWORD", "비밀번호를 입력해 주세요.", "password")
    # .get: 실패한 적 없는 아이디로 물어볼 때마다 빈 기록이 쌓이지 않게
    if _recent(_failures.get(username, deque()), FAIL_WINDOW) >= settings.max_login_failures:
        raise AuthError(429, "E_RATE_LIMIT", "로그인 실패가 많아요. 15분 뒤에 다시 시도해 주세요.")
    db = request.app.state.db
    u = await db.fetchrow("SELECT * FROM users WHERE username=$1", username)
    ok = await asyncio.to_thread(verify_password, body.password, u["password_hash"] if u else _DUMMY_HASH)
    if not (u and ok):
        _failures[username].append(time.time())
        raise AuthError(401, "E_LOGIN_FAILED", "아이디 또는 비밀번호가 맞지 않아요.", "password")
    _failures.pop(username, None)
    await db.execute("UPDATE users SET last_login_at=$2 WHERE id=$1", u["id"], now())
    await _create_session(request, response, u["id"])
    return _user_view(u)


@router.post("/logout")
async def logout(request: Request, response: Response):
    token = request.cookies.get(COOKIE)
    if token:
        await request.app.state.db.execute("DELETE FROM auth_sessions WHERE token_hash=$1", _token_hash(token))
    response.delete_cookie(COOKIE, path="/", secure=settings.cookie_secure, httponly=True, samesite="lax")
    return {"ok": True}


@router.get("/me")
async def me(user: dict = Depends(current_user)):
    return _user_view(user)


@router.post("/password")
async def change_password(body: PasswordIn, request: Request, user: dict = Depends(current_user)):
    """비밀번호 재설정 (프로필). 지금 비밀번호를 확인하고 바꾼 뒤, 이 기기 말고 다른 곳의 로그인은 모두 끊는다.
    지금 비밀번호 실패는 로그인 실패와 같은 한도로 센다 (세션을 훔친 사람이 비밀번호를 알아내지 못하게)."""
    key = user["username"]
    if _recent(_failures.get(key, deque()), FAIL_WINDOW) >= settings.max_login_failures:
        raise AuthError(429, "E_RATE_LIMIT", "비밀번호를 여러 번 틀렸어요. 15분 뒤에 다시 시도해 주세요.")
    if not body.current_password:
        raise AuthError(400, "E_BAD_PASSWORD", "지금 비밀번호를 입력해 주세요.", "current_password")
    db = request.app.state.db
    stored = await db.fetchval("SELECT password_hash FROM users WHERE id=$1", user["id"])
    if not await asyncio.to_thread(verify_password, body.current_password, stored or _DUMMY_HASH):
        _failures[key].append(time.time())
        raise AuthError(400, "E_WRONG_PASSWORD", "지금 비밀번호가 맞지 않아요.", "current_password")
    _failures.pop(key, None)
    if msg := password_problem(body.new_password):
        raise AuthError(400, "E_BAD_PASSWORD", msg, "new_password")
    if body.new_password == body.current_password:
        raise AuthError(400, "E_SAME_PASSWORD", "지금 비밀번호와 다른 비밀번호를 입력해 주세요.", "new_password")
    pw_hash = await asyncio.to_thread(hash_password, body.new_password)
    token = request.cookies.get(COOKIE) or ""
    async with db.transaction() as c:
        await c.execute("UPDATE users SET password_hash=$2 WHERE id=$1", user["id"], pw_hash)
        await c.execute("DELETE FROM auth_sessions WHERE user_id=$1 AND token_hash <> $2", user["id"], _token_hash(token))
    await db.execute("INSERT INTO events (user_id, type, payload, created_at) VALUES ($1,$2,$3,$4)",
                     user["id"], "password_change", {}, now())
    return {"ok": True}


@router.patch("/me")
async def update_me(body: MeIn, request: Request, user: dict = Depends(current_user)):
    """학습 메이트 고르기·바꾸기 (none = 펫 없이). 한 번 고르면 다시 '안 고름(NULL)'으로는 못 돌림."""
    _check_pet(body.pet_id)
    db = request.app.state.db
    await db.execute("UPDATE users SET pet_id=$2 WHERE id=$1", user["id"], body.pet_id)
    await db.execute("INSERT INTO events (user_id, type, payload, created_at) VALUES ($1,$2,$3,$4)",
                     user["id"], "pet_select", {"pet_id": body.pet_id, "from": user["pet_id"]}, now())
    return _user_view({**user, "pet_id": body.pet_id})
