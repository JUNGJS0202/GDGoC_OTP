"""보상 테이블(db.py): 만들어지는지, DB 제약이 규칙을 지키는지. 지급 로직(2단계)은 아직 없다."""
from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from conftest import TEST_DB, VAL, login, run_async, upload, wait_job


def _db(fn):
    """테스트 전용 연결 하나로 fn(conn)을 실행 (앱의 풀·이벤트 루프와 섞지 않음)."""
    import asyncpg

    async def go():
        conn = await asyncpg.connect(TEST_DB)
        try:
            return await fn(conn)
        finally:
            await conn.close()
    return run_async(go())


LEDGER = ("INSERT INTO point_ledger (user_id, type, job_id, concept_id, item_id, points, day, created_at)"
          " VALUES ($1, $2, $3, $4, $5, $6, $7, 0) ON CONFLICT DO NOTHING RETURNING id")
DAY = date(2026, 11, 27)


def _uid(c) -> int:
    return c.get("/api/auth/me").json()["user_id"]


def test_reward_tables_exist(client):
    async def f(conn):
        tables = {r["table_name"] for r in await conn.fetch(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")}
        idx = {r["indexname"] for r in await conn.fetch("SELECT indexname FROM pg_indexes WHERE tablename = 'point_ledger'")}
        return tables, idx
    tables, idx = _db(f)
    assert {"user_progress", "point_ledger", "attendance", "user_badges"} <= tables
    assert {"uq_ledger_bundle", "uq_ledger_completion", "uq_ledger_report", "idx_ledger_user_day"} <= idx


def test_schema_is_idempotent(client):
    """이미 배포된 DB에서 앱이 다시 떠도(스키마를 한 번 더 실행해도) 오류 없이 그대로."""
    from app.db import SCHEMA

    async def f(conn):
        await conn.execute(SCHEMA)
        await conn.execute(SCHEMA)
    _db(f)


def test_bundle_completion_report_once(client):
    uid = _uid(client)

    async def f(conn):
        ins = lambda *a: conn.fetchval(LEDGER, uid, *a)   # noqa: E731
        return [
            await ins("bundle", "j1", "c1", None, 623, DAY),
            await ins("bundle", "j1", "c1", None, 623, DAY),        # 같은 개념 두 번 → 무시
            await ins("bundle", "j1", "c2", None, 300, DAY),        # 다른 개념은 됨
            await ins("bundle", "j2", "c1", None, 300, DAY),        # 다른 과제의 같은 개념 id도 됨
            await ins("completion", "j1", None, None, 369, DAY),
            await ins("completion", "j1", None, None, 369, DAY),    # 완주 보너스 두 번 → 무시
            await ins("report", "j1", "c1", None, 125, DAY),
            await ins("report", "j1", "c1", None, 125, DAY),        # 같은 개념 신고 두 번 → 무시
            await ins("purchase", None, None, "freeze", -1500, DAY),
            await ins("purchase", None, None, "freeze", -1500, DAY),  # 구매는 여러 번 가능
        ]
    got = [x is not None for x in _db(f)]
    assert got == [True, False, True, True, True, False, True, False, True, True]


def test_same_concept_for_another_user(client):
    a = _uid(client)
    client.cookies.clear()
    b = login(client, "other")["user_id"]

    async def f(conn):
        return [await conn.fetchval(LEDGER, u, "bundle", "j1", "c1", None, 500, DAY) for u in (a, b)]
    assert all(x is not None for x in _db(f))


@pytest.mark.parametrize("sql", [
    "INSERT INTO user_progress (user_id, points, updated_at) VALUES ($1, -1, 0)",          # 잔액 음수
    "INSERT INTO user_progress (user_id, freezes, updated_at) VALUES ($1, 3, 0)",          # 정지권 최대 2
    "INSERT INTO user_progress (user_id, boosts, updated_at) VALUES ($1, -1, 0)",
    "INSERT INTO point_ledger (user_id, type, points, day, created_at) VALUES ($1, 'gift', 1, '2026-11-27', 0)",
    "INSERT INTO attendance (user_id, day, status) VALUES ($1, '2026-11-27', 'late')",
])
def test_check_constraints(client, sql):
    import asyncpg
    uid = _uid(client)
    with pytest.raises(asyncpg.CheckViolationError):
        _db(lambda conn: conn.execute(sql, uid))


def test_spending_below_zero_is_rejected(client):
    """구매(2단계)는 UPDATE ... SET points = points - 가격 → 모자라면 CHECK가 막는다."""
    import asyncpg
    uid = _uid(client)

    async def f(conn):
        await conn.execute("INSERT INTO user_progress (user_id, points, updated_at) VALUES ($1, 1000, 0)", uid)
        await conn.execute("UPDATE user_progress SET points = points - 1000 WHERE user_id = $1", uid)
        with pytest.raises(asyncpg.CheckViolationError):
            await conn.execute("UPDATE user_progress SET points = points - 1 WHERE user_id = $1", uid)
        return await conn.fetchval("SELECT points FROM user_progress WHERE user_id = $1", uid)
    assert _db(f) == 0


def test_attendance_one_row_per_day(client):
    uid = _uid(client)

    async def f(conn):
        up = ("INSERT INTO attendance (user_id, day, status) VALUES ($1, $2, $3)"
              " ON CONFLICT (user_id, day) DO UPDATE SET status = 'active'")   # 정지권으로 메운 날에 출석하면 active로
        await conn.execute(up, uid, DAY, "frozen")
        await conn.execute(up, uid, DAY, "active")
        await conn.execute(up, uid, DAY, "active")
        return await conn.fetch("SELECT status FROM attendance WHERE user_id = $1", uid)
    assert [r["status"] for r in _db(f)] == ["active"]


def test_deleting_job_keeps_points(client):
    jid = upload(client, VAL / "08_tiny.py")
    cid = wait_job(client, jid)["concepts"][0]["id"]
    uid = _uid(client)
    _db(lambda conn: conn.fetchval(LEDGER, uid, "bundle", jid, cid, None, 623, DAY))
    assert client.delete(f"/api/jobs/{jid}").status_code == 200
    assert _db(lambda conn: conn.fetchval("SELECT count(*) FROM point_ledger WHERE job_id = $1", jid)) == 1


def test_deleting_user_removes_rewards(client):
    uid = _uid(client)

    async def f(conn):
        await conn.execute("INSERT INTO user_progress (user_id, points, updated_at) VALUES ($1, 500, 0)", uid)
        await conn.fetchval(LEDGER, uid, "bundle", "j1", "c1", None, 500, DAY)
        await conn.execute("INSERT INTO attendance (user_id, day, status) VALUES ($1, $2, 'active')", uid, DAY)
        await conn.execute("INSERT INTO user_badges (user_id, badge_id, earned_at) VALUES ($1, 'newbie', 0)", uid)
        await conn.execute("DELETE FROM users WHERE id = $1", uid)
        return [await conn.fetchval(f"SELECT count(*) FROM {t} WHERE user_id = $1", uid)
                for t in ("user_progress", "point_ledger", "attendance", "user_badges")]
    assert _db(f) == [0, 0, 0, 0]


@pytest.mark.parametrize("utc,want", [
    ("2026-11-26T14:59:59", date(2026, 11, 26)),   # 한국 23:59:59
    ("2026-11-26T15:00:00", date(2026, 11, 27)),   # 한국 자정
    ("2026-11-27T00:30:00", date(2026, 11, 27)),   # 한국 09:30 (UTC로는 같은 날)
])
def test_kst_day(utc, want):
    from app.db import kst_day
    t = datetime.fromisoformat(utc).replace(tzinfo=timezone.utc).timestamp()
    assert kst_day(t) == want
