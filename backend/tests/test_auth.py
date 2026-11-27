"""로그인: 가입·로그인·로그아웃, 쿠키, 주인 확인, 한도, 옛 DB 마이그레이션."""
from __future__ import annotations

import asyncio

import pytest
from conftest import PASSWORD, TEST_DB, VAL, login, run_async, upload, wait_job


def _query(sql: str, *args):
    import asyncpg

    async def go():
        conn = await asyncpg.connect(TEST_DB)
        try:
            return [dict(r) for r in await conn.fetch(sql, *args)]
        finally:
            await conn.close()
    return run_async(go())


@pytest.fixture()
def anon(db_url):
    """로그인하지 않은 TestClient."""
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        yield c


# ------------------------------------------------------------------ 가입 · 로그인 · 로그아웃

def test_signup_login_logout(anon):
    c = anon
    r = c.post("/api/auth/signup", json={"username": "Alice", "password": PASSWORD})
    assert r.status_code == 201 and r.json()["username"] == "alice" and r.json()["pet_id"] is None
    cookie = r.headers["set-cookie"].lower()
    assert "otp_session=" in cookie and "httponly" in cookie and "samesite=lax" in cookie
    assert c.get("/api/auth/me").json()["username"] == "alice"

    assert c.post("/api/auth/logout").json()["ok"]
    assert c.get("/api/auth/me").status_code == 401

    assert c.post("/api/auth/login", json={"username": "ALICE", "password": "wrong-password"}).status_code == 401
    assert c.post("/api/auth/login", json={"username": "alice", "password": PASSWORD}).status_code == 200
    assert c.get("/api/auth/me").json()["username"] == "alice"


def test_change_password(anon):
    """프로필 비밀번호 재설정: 지금 비밀번호 확인 · 규칙 · 같은 비밀번호 거절, 바꾸면 다른 기기 로그인은 끊김."""
    # 앱(lifespan)은 프로세스에 하나라 TestClient를 둘 띄우면 DB 풀이 다른 이벤트 루프에 묶인다.
    # 클라이언트 하나에서 쿠키만 바꿔 "기기 A / 기기 B"를 흉내 낸다
    c = anon
    c.post("/api/auth/signup", json={"username": "paula", "password": PASSWORD})
    dev_a = c.cookies.get("otp_session")
    c.cookies.clear()
    c.post("/api/auth/login", json={"username": "paula", "password": PASSWORD})     # 다른 기기
    dev_b = c.cookies.get("otp_session")
    assert dev_a and dev_b and dev_a != dev_b

    def use(token):
        c.cookies.clear()
        c.cookies.set("otp_session", token)

    use(dev_a)
    url = "/api/auth/password"
    r = c.post(url, json={"current_password": "wrong-one", "new_password": "brand-new-pw"})
    assert r.status_code == 400 and r.json()["error"]["field"] == "current_password"
    r = c.post(url, json={"current_password": PASSWORD, "new_password": "short"})
    assert r.status_code == 400 and r.json()["error"]["field"] == "new_password"
    r = c.post(url, json={"current_password": PASSWORD, "new_password": PASSWORD})
    assert r.status_code == 400 and r.json()["error"]["code"] == "E_SAME_PASSWORD"
    assert c.post(url, json={"current_password": PASSWORD, "new_password": "brand-new-pw"}).json()["ok"]
    assert c.get("/api/auth/me").status_code == 200        # 바꾼 기기는 그대로

    use(dev_b)
    assert c.get("/api/auth/me").status_code == 401        # 다른 기기는 로그아웃
    c.cookies.clear()
    assert c.post("/api/auth/login", json={"username": "paula", "password": PASSWORD}).status_code == 401
    assert c.post("/api/auth/login", json={"username": "paula", "password": "brand-new-pw"}).status_code == 200


def test_password_is_hashed_and_session_token_not_stored(anon):
    anon.post("/api/auth/signup", json={"username": "bob", "password": PASSWORD})
    u = _query("SELECT password_hash FROM users WHERE username='bob'")[0]
    assert PASSWORD not in u["password_hash"] and u["password_hash"].startswith("scrypt$")
    token = anon.cookies.get("otp_session")
    stored = [r["token_hash"] for r in _query("SELECT token_hash FROM auth_sessions")]
    assert token and token not in stored and len(stored) == 1     # DB에는 토큰의 해시만


@pytest.mark.parametrize("body,code", [
    ({"username": "ab", "password": PASSWORD}, "E_BAD_USERNAME"),              # 너무 짧음
    ({"username": "한글아이디", "password": PASSWORD}, "E_BAD_USERNAME"),
    ({"username": "carol", "password": "short"}, "E_BAD_PASSWORD"),
])
def test_signup_validation(anon, body, code):
    r = anon.post("/api/auth/signup", json=body)
    assert r.status_code == 400 and r.json()["error"]["code"] == code
    assert r.json()["error"]["field"] == ("username" if code == "E_BAD_USERNAME" else "password")


@pytest.mark.parametrize("username,msg", [
    ("", "아이디를 입력해 주세요."),
    ("한글아이디", "영문 소문자, 숫자, _ . - 만 쓸 수 있어요."),
    ("ab", "아이디는 3~32자로 입력해 주세요."),
    ("a" * 33, "아이디는 3~32자로 입력해 주세요."),
])
def test_signup_username_messages(username, msg):
    """규칙마다 다른 문구 (frontend/js/views/login.js · mock.js 와 같아야 함). DB 없이 도는 단위 검사."""
    from app.auth import USERNAME_RE, username_problem
    assert username_problem(username) == msg and not USERNAME_RE.match(username)
    assert username_problem("ok_name.1-2") is None


def test_signup_password_messages():
    from app.auth import password_problem
    assert password_problem("") == "비밀번호를 입력해 주세요."
    assert password_problem("short") == "비밀번호는 8자 이상 입력해 주세요."
    assert password_problem("x" * 129) == "비밀번호는 128자 이하로 입력해 주세요."
    assert password_problem("x" * 8) is None


def test_bad_request_shape(anon):
    """형식 오류(422)도 {"error": {code, message, field}} 모양."""
    r = anon.post("/api/auth/signup", json={"username": "zed"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "E_BAD_REQUEST" and r.json()["error"]["field"] == "password"


def test_duplicate_username(anon):
    assert anon.post("/api/auth/signup", json={"username": "dave", "password": PASSWORD}).status_code == 201
    r = anon.post("/api/auth/signup", json={"username": "DAVE", "password": PASSWORD})
    assert r.status_code == 409 and r.json()["error"]["code"] == "E_USERNAME_TAKEN" and r.json()["error"]["field"] == "username"


def test_expired_session_is_rejected(anon):
    anon.post("/api/auth/signup", json={"username": "erin", "password": PASSWORD})
    _query("UPDATE auth_sessions SET expires_at = 0")
    assert anon.get("/api/auth/me").status_code == 401


# ------------------------------------------------------------------ 학습 메이트(펫) 선택

def test_pet_selection(anon):
    c = anon
    r = c.post("/api/auth/signup", json={"username": "gina", "password": PASSWORD, "pet_id": "pet3"})
    assert r.status_code == 201 and r.json()["pet_id"] == "pet3" and r.json()["pet_enabled"] is True
    assert c.patch("/api/auth/me", json={"pet_id": "none"}).json() == {**r.json(), "pet_id": "none", "pet_enabled": False}
    assert c.get("/api/auth/me").json()["pet_id"] == "none"            # 저장됨
    c.post("/api/auth/logout")
    assert c.post("/api/auth/login", json={"username": "gina", "password": PASSWORD}).json()["pet_id"] == "none"
    assert c.patch("/api/auth/me", json={"pet_id": "pet1"}).json()["pet_id"] == "pet1"
    assert _query("SELECT payload FROM events WHERE type='pet_select' ORDER BY id")[-1]["payload"]   # 바꾼 기록


@pytest.mark.parametrize("bad", ["pet5", "PET1", "", None])
def test_bad_pet(anon, bad):
    r = anon.post("/api/auth/signup", json={"username": "hank", "password": PASSWORD, "pet_id": bad or "x"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "E_BAD_PET"
    anon.post("/api/auth/signup", json={"username": "hank", "password": PASSWORD})
    r = anon.patch("/api/auth/me", json={"pet_id": bad})
    assert r.status_code in (400, 422)                                   # None은 형식 오류(422)
    assert anon.get("/api/auth/me").json()["pet_id"] is None            # 안 바뀜


# ------------------------------------------------------------------ 로그인 필수 · 주인 확인

def test_every_api_requires_login(anon):
    """새 엔드포인트를 만들고 로그인 의존성을 빼먹으면 여기서 걸린다."""
    from fastapi.routing import APIRoute
    from app.main import app
    public = {"/api/health", "/api/auth/signup", "/api/auth/login", "/api/auth/logout"}
    checked = 0
    for r in app.routes:
        if not isinstance(r, APIRoute) or not r.path.startswith("/api") or r.path in public:
            continue
        path = r.path.replace("{job_id}", "x").replace("{cid}", "c1")
        for m in r.methods:
            res = anon.request(m, path, json={})
            assert res.status_code == 401, (m, r.path, res.status_code)
            checked += 1
    assert checked >= 18


def test_other_users_job_is_404(client):
    jid = upload(client, VAL / "08_tiny.py")
    st = wait_job(client, jid)
    cid = st["concepts"][0]["id"]
    # 앱(lifespan)은 프로세스에 하나라 TestClient를 둘 띄우지 않고 쿠키만 바꿔 다른 사용자로 요청한다
    owner = client.cookies.get("otp_session")
    client.cookies.clear()
    login(client, "mallory")
    assert client.get("/api/jobs").json() == []
    for m, path in [("GET", f"/api/jobs/{jid}"), ("GET", f"/api/jobs/{jid}/source"),
                    ("GET", f"/api/jobs/{jid}/results"), ("GET", f"/api/jobs/{jid}/concepts/{cid}"),
                    ("POST", f"/api/jobs/{jid}/concepts/{cid}/explain"), ("POST", f"/api/jobs/{jid}/retry"),
                    ("DELETE", f"/api/jobs/{jid}")]:
        res = client.request(m, path, json={"text": "x"})
        assert res.status_code == 404, (m, path, res.status_code)
    client.cookies.clear()
    client.cookies.set("otp_session", owner)
    assert client.get(f"/api/jobs/{jid}").status_code == 200     # 주인은 그대로 보임


def test_user_records_are_kept(client):
    jid = upload(client, VAL / "08_tiny.py")
    cid = wait_job(client, jid)["concepts"][0]["id"]
    client.post(f"/api/jobs/{jid}/concepts/{cid}/explain", json={"text": "모르겠어요"})
    uid = client.get("/api/auth/me").json()["user_id"]
    assert _query("SELECT user_id FROM jobs WHERE id=$1", jid)[0]["user_id"] == uid
    assert _query("SELECT user_id FROM explain_attempts WHERE job_id=$1", jid)[0]["user_id"] == uid


# ------------------------------------------------------------------ 한도

def test_login_failures_are_limited(anon):
    anon.post("/api/auth/signup", json={"username": "frank", "password": PASSWORD})
    anon.post("/api/auth/logout")
    for _ in range(10):
        assert anon.post("/api/auth/login", json={"username": "frank", "password": "nope-nope"}).status_code == 401
    r = anon.post("/api/auth/login", json={"username": "frank", "password": PASSWORD})   # 맞는 비밀번호도 잠시 막힘
    assert r.status_code == 429


def test_signup_rate_limit(anon, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "max_signups_per_hour", 2)
    assert anon.post("/api/auth/signup", json={"username": "user1", "password": PASSWORD}).status_code == 201
    assert anon.post("/api/auth/signup", json={"username": "user2", "password": PASSWORD}).status_code == 201
    assert anon.post("/api/auth/signup", json={"username": "user3", "password": PASSWORD}).status_code == 429


def test_daily_job_quota(client, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "max_jobs_per_day", 2)
    upload(client, VAL / "08_tiny.py")
    jid = upload(client, VAL / "08_tiny.py")
    assert client.delete(f"/api/jobs/{jid}").status_code == 200        # 지워도 한도는 돌아오지 않는다
    r = client.post("/api/jobs", files={"file": ("08_tiny.py", (VAL / "08_tiny.py").read_bytes())})
    assert r.status_code == 429 and r.json()["error"]["code"] == "E_QUOTA"


# ------------------------------------------------------------------ 옛 DB (로그인 전 스키마)

def test_migrates_pre_login_database(db_url):
    """이미 배포된 DB(session_id 열, sessions 테이블)에서 앱이 떠도 user_id가 붙고, 옛 과제는 아무에게도 안 보인다."""
    import asyncpg

    async def make_old():
        conn = await asyncpg.connect(TEST_DB)
        await conn.execute("""
            CREATE TABLE sessions (id TEXT PRIMARY KEY, pet_enabled BOOLEAN NOT NULL, created_at DOUBLE PRECISION NOT NULL);
            CREATE TABLE jobs (id TEXT PRIMARY KEY, session_id TEXT, title TEXT, status TEXT NOT NULL, stage TEXT,
              error_code TEXT, error_message TEXT, goal TEXT NOT NULL, scope TEXT NOT NULL DEFAULT 'full',
              scope_effective TEXT, scope_note TEXT, todo_sites JSONB NOT NULL DEFAULT '[]', rule_added INTEGER NOT NULL DEFAULT 0,
              notes JSONB NOT NULL DEFAULT '[]', instructions TEXT, settings JSONB, stage_times JSONB NOT NULL DEFAULT '{}',
              created_at DOUBLE PRECISION NOT NULL, updated_at DOUBLE PRECISION NOT NULL, finished_at DOUBLE PRECISION);
            CREATE INDEX idx_jobs_session ON jobs (session_id, created_at DESC);
            CREATE TABLE hints (id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs (id)
              ON DELETE CASCADE, concept_id TEXT NOT NULL, session_id TEXT, hint TEXT NOT NULL, created_at DOUBLE PRECISION NOT NULL);
            INSERT INTO jobs (id, session_id, title, status, goal, created_at, updated_at)
              VALUES ('oldjob000001', 's1', 'old', 'ready', 'explain', 1, 1);
        """)
        await conn.close()
    asyncio.new_event_loop().run_until_complete(make_old())

    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        login(c)
        assert c.get("/api/jobs").json() == []
        assert c.get("/api/jobs/oldjob000001").status_code == 404
        jid = upload(c, VAL / "08_tiny.py")
        assert wait_job(c, jid)["status"] == "ready"
    cols = {r["table_name"] for r in _query("SELECT table_name FROM information_schema.columns WHERE column_name='user_id'")}
    assert {"jobs", "hints", "explain_attempts", "impl_checks", "events"} <= cols
