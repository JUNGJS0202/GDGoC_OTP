"""백엔드 테스트 공통: 테스트용 PostgreSQL + 가짜 LLM.

OTP_TEST_DATABASE_URL에 비워도 되는 테스트 전용 DB를 준다. 테스트마다 모든 테이블을 지우고 새로 만든다.
    docker run -d --name otp-pg-test -e POSTGRES_USER=otp -e POSTGRES_PASSWORD=otp -e POSTGRES_DB=otp_test -p 5433:5432 postgres:17
    OTP_TEST_DATABASE_URL=postgresql://otp:otp@localhost:5433/otp_test pytest
"""
from __future__ import annotations

import asyncio
import importlib.util
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent
AI_SAMPLES = REPO / "ai" / "samples"
VAL = AI_SAMPLES / "valset"
EDGE = AI_SAMPLES / "edge"
sys.path.insert(0, str(BACKEND))

TEST_DB = os.environ.get("OTP_TEST_DATABASE_URL", "")


def _load_contract():
    spec = importlib.util.spec_from_file_location("ai_backend", REPO / "schemas" / "ai_backend.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["ai_backend"] = mod
    spec.loader.exec_module(mod)
    return mod


S = _load_contract()   # schemas/ai_backend.py (AI ↔ 백엔드 규약)


def pytest_collection_modifyitems(config, items):
    if TEST_DB:
        return
    skip = pytest.mark.skip(reason="OTP_TEST_DATABASE_URL이 없어 DB 테스트를 건너뜀 (conftest.py 설명 참고)")
    for it in items:
        if "client" in it.fixturenames or "db_url" in it.fixturenames:
            it.add_marker(skip)


@pytest.fixture(scope="session", autouse=True)
def _edge_samples():
    if not (EDGE / "binary.py").exists():
        subprocess.run([sys.executable, str(AI_SAMPLES / "make_samples.py")], check=True)


def run_async(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


async def _reset_db(url: str) -> None:
    import asyncpg
    from app.db import TABLES
    conn = await asyncpg.connect(url)
    try:
        await conn.execute("DROP TABLE IF EXISTS " + ", ".join(TABLES) + " CASCADE")
    finally:
        await conn.close()


@pytest.fixture()
def db_url(monkeypatch):
    run_async(_reset_db(TEST_DB))
    from otp_ai import settings as ai_settings
    from app.config import settings
    monkeypatch.setattr(ai_settings, "llm_provider", "fake")
    monkeypatch.setattr(settings, "database_url", TEST_DB)
    monkeypatch.setattr(settings, "basic_auth", "")
    monkeypatch.setattr(settings, "debug_api", True)
    monkeypatch.setattr(settings, "cookie_secure", False)   # TestClient는 http라 Secure 쿠키를 보내지 않음
    from app.auth import reset_limits
    reset_limits()
    return TEST_DB


PASSWORD = "password123"


def login(c, username: str = "tester", password: str = PASSWORD, **extra) -> dict:
    """가입(이미 있으면 로그인). 쿠키는 TestClient가 기억한다."""
    r = c.post("/api/auth/signup", json={"username": username, "password": password, **extra})
    if r.status_code == 409:
        r = c.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code in (200, 201), r.text
    return r.json()


@pytest.fixture()
def client(db_url):
    """로그인한 사용자 "tester"의 TestClient."""
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        login(c)
        yield c


def wait_job(c, jid: str, timeout: float = 20) -> dict:
    t0 = time.time()
    while time.time() - t0 < timeout:
        st = c.get(f"/api/jobs/{jid}").json()
        if st["status"] in ("ready", "failed"):
            return st
        time.sleep(0.05)
    raise AssertionError(f"timeout: {st}")


def upload(c, path: Path, **data) -> str:
    r = c.post("/api/jobs", data=data, files={"file": (path.name, path.read_bytes())})
    assert r.status_code == 202, r.text
    return r.json()["job_id"]
