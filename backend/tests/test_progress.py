"""지급 로직 (progress.py): 출석 · 스트릭 · 정지권 · 개념 보상 · 하루 상한 · 완주 보너스 · 뱃지, GET /api/progress."""
from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta

import pytest
from conftest import TEST_DB, VAL, login, run_async, upload, wait_job

D1 = date(2026, 11, 27)
ONE = timedelta(days=1)


def _db(fn):
    """테스트 전용 연결 하나로 fn(conn) 실행 (앱의 풀 · 이벤트 루프와 섞지 않음)."""
    import asyncpg

    async def go():
        conn = await asyncpg.connect(TEST_DB)
        try:
            return await fn(conn)
        finally:
            await conn.close()
    return run_async(go())


def _at(monkeypatch, day: date, hour: int = 12):
    """progress.py가 보는 '지금'을 한국 시간 day hour시로."""
    import app.progress as P
    from app.db import KST
    t = datetime(day.year, day.month, day.day, hour, tzinfo=KST).timestamp()
    monkeypatch.setattr(P, "now", lambda: t)


def _job(c):
    jid = upload(c, VAL / "01_fc_layer.py", goal="explain")
    st = wait_job(c, jid)
    assert st["status"] == "ready"
    return jid, [x["id"] for x in st["concepts"] if x["status"] == "ok"]


def _concept(c, jid, cid) -> dict:
    return c.get(f"/api/jobs/{jid}/concepts/{cid}").json()["concept"]


def _explain(c, jid, cid, good: bool = True) -> dict:
    """good=True면 가짜 채점기가 모든 포인트를 met으로 보는 설명 (루브릭 포인트 문장을 그대로 씀)."""
    name = _concept(c, jid, cid)["name"]
    text = f"{name}의 입력과 출력. {name}의 핵심 계산 과정. {name}에서 주의할 경계 조건." if good else "모르겠어요"
    r = c.post(f"/api/jobs/{jid}/concepts/{cid}/explain", json={"text": text})
    assert r.status_code == 200, r.text
    a = r.json()
    assert a["passed"] is good
    return a


def _ledger_sum(uid: int) -> int:
    return _db(lambda conn: conn.fetchval("SELECT COALESCE(SUM(points), 0) FROM point_ledger WHERE user_id = $1", uid))


def _uid(c) -> int:
    return c.get("/api/auth/me").json()["user_id"]


# ------------------------------------------------------------------ 계산 (DB 없이)

def test_streak_and_best_rules():
    from app.progress import best, streak
    A, F = "active", "frozen"
    days = {D1 - 4 * ONE: A, D1 - 3 * ONE: F, D1 - 2 * ONE: A, D1 - ONE: A}
    assert streak(days, D1) == 3                     # 오늘 아직 전이면 어제까지 · 정지권 날은 이어 주되 세지 않음
    assert streak({**days, D1: A}, D1) == 4
    assert streak({D1 - 2 * ONE: A}, D1) == 0        # 어제 빠짐 → 끊김
    assert best({**days, D1 - 6 * ONE: A, D1 - 7 * ONE: A}) == 3
    assert best({}) == 0 and streak({}, D1) == 0


# ------------------------------------------------------------------ 출석 · 개념 보상

def test_failed_explain_marks_attendance_and_first_badge(client):
    jid, cids = _job(client)
    a = _explain(client, jid, cids[0], good=False)
    assert a["reward"]["bundle"] is None and a["reward"]["streak_days"] == 1
    assert a["reward"]["new_badges"] == ["newbie"]                      # 첫 설명 = 1일 뱃지
    assert _explain(client, jid, cids[0], good=False)["reward"]["new_badges"] == []   # 같은 뱃지는 한 번만

    p = client.get("/api/progress").json()
    assert p["balance"] == 0 and p["streak"] == {"current": 1, "best": 1}
    assert p["days"] == [{"day": p["today"], "status": "active", "passed": 0}]
    from app.progress import ALL_BADGES
    got = {b["id"]: b["earned_at"] for b in p["badges"]}
    assert got["newbie"] and got["three"] is None and len(got) == len(ALL_BADGES) == 16
    assert [b["group"] for b in p["badges"]].count("bundle") == 6 and p["bundles_solved"] == 0


def test_pass_rewards_once(client):
    from app.reward import bundle_reward
    jid, cids = _job(client)
    a = _explain(client, jid, cids[0], good=False)
    a = _explain(client, jid, cids[0])                                    # 두 번째 시도에서 통과
    want = bundle_reward("explain", _concept(client, jid, cids[0]), 1, a["try_no"])
    assert a["reward"]["bundle"] == {"points": want["points"], "capped": False, "factors": want["factors"]}
    assert a["reward"]["balance"] == want["points"]

    again = _explain(client, jid, cids[0])                                # 같은 개념 다시 통과 → 보상 없음
    assert again["reward"]["bundle"] is None and again["reward"]["balance"] == want["points"]
    p = client.get("/api/progress").json()
    assert p["balance"] == want["points"] == _ledger_sum(_uid(client))
    assert p["today_counts"]["bundles"] == 1 and p["days"][0]["passed"] == 1


def test_followup_pass_rewards(client):
    jid, cids = _job(client)
    a = _explain(client, jid, cids[0], good=False)
    assert a["followup"]
    name = _concept(client, jid, cids[0])["name"]
    f = client.post(f"/api/jobs/{jid}/concepts/{cids[0]}/followup",
                    json={"text": f"{name}의 입력과 출력. {name}의 핵심 계산 과정. {name}에서 주의할 경계 조건."}).json()
    assert f["passed"] and f["reward"]["bundle"]["points"] > 0


def test_completion_bonus_once(client):
    from app.reward import completion_bonus
    jid, cids = _job(client)
    assert len(cids) >= 2
    got = []
    for i, cid in enumerate(cids):
        r = _explain(client, jid, cid)["reward"]
        got.append(r["bundle"]["points"])
        if i < len(cids) - 1:
            assert r["completion"] is None
    assert r["completion"] == {"points": completion_bonus(got)}
    assert r["job_summary"] == {"bundles": sum(got), "count": len(cids), "completion": completion_bonus(got)}
    assert r["balance"] == sum(got) + completion_bonus(got) == _ledger_sum(_uid(client))
    assert _explain(client, jid, cids[-1])["reward"]["completion"] is None   # 다시 통과해도 완주 보너스는 한 번


def test_daily_cap(client, monkeypatch):
    import app.progress as P
    monkeypatch.setattr(P, "DAILY_BUNDLE_CAP", 1)
    jid, cids = _job(client)
    first = _explain(client, jid, cids[0])["reward"]["bundle"]
    second = _explain(client, jid, cids[1])["reward"]["bundle"]
    assert first["points"] > 0 and not first["capped"]
    assert second == {**second, "points": 0, "capped": True}            # 상한을 넘으면 0점으로 기록 (다시 받을 수 없음)
    p = client.get("/api/progress").json()
    assert p["balance"] == first["points"] and p["today_counts"]["bundles"] == 2


def test_reward_failure_does_not_break_grading(client, monkeypatch):
    import app.progress as P

    async def boom(*a, **k):
        raise RuntimeError("db down")
    monkeypatch.setattr(P, "on_explain", boom)
    jid, cids = _job(client)
    a = _explain(client, jid, cids[0])
    assert a["reward"] is None and a["score"] > 0                         # 채점 결과는 그대로


# ------------------------------------------------------------------ 여러 날: 스트릭 · 뱃지 · 정지권

def test_streak_grows_and_unlocks_badge(client, monkeypatch):
    from app.reward import streak_coef
    jid, cids = _job(client)
    for k in (0, 1):
        _at(monkeypatch, D1 + k * ONE)
        _explain(client, jid, cids[0], good=False)
    _at(monkeypatch, D1 + 2 * ONE, hour=23)
    r = _explain(client, jid, cids[1])["reward"]
    assert r["streak_days"] == 3 and r["new_badges"] == ["three"]
    assert r["bundle"]["factors"]["streak"] == pytest.approx(streak_coef(3))
    _at(monkeypatch, D1 + 5 * ONE)                                         # 이틀 빠짐 → 끊김, 뱃지는 그대로
    p = client.get("/api/progress").json()
    assert p["streak"] == {"current": 0, "best": 3}
    assert {b["id"] for b in p["badges"] if b["earned_at"]} == {"newbie", "three"}


def test_return_badge_after_rest(client, monkeypatch):
    """3일 이상 쉬고(정지권으로 메운 날 제외) 그날 처음 제출하면 '일광욕'. 2일만 쉬면 아님, 한 번만."""
    jid, cids = _job(client)
    _at(monkeypatch, D1)
    _explain(client, jid, cids[0], good=False)
    _at(monkeypatch, D1 + 3 * ONE)                                         # 이틀(D1+1, D1+2) 쉼
    assert "sunbath" not in _explain(client, jid, cids[0], good=False)["reward"]["new_badges"]
    _at(monkeypatch, D1 + 7 * ONE)                                         # 사흘(D1+4~6) 쉼
    assert "sunbath" in _explain(client, jid, cids[0], good=False)["reward"]["new_badges"]
    assert "sunbath" not in _explain(client, jid, cids[0], good=False)["reward"]["new_badges"]   # 같은 날 두 번째
    _at(monkeypatch, D1 + 12 * ONE)
    assert "sunbath" not in _explain(client, jid, cids[0], good=False)["reward"]["new_badges"]   # 한 번 받으면 끝


def test_rest_days_skip_frozen():
    from app.progress import rest_days
    A, F = "active", "frozen"
    assert rest_days({D1 - 4 * ONE: A}, D1) == 3
    assert rest_days({D1 - 4 * ONE: A, D1 - 3 * ONE: F}, D1) == 2              # 정지권으로 메운 날은 쉰 날이 아님
    assert rest_days({D1 - ONE: A}, D1) == 0 and rest_days({}, D1) == 0


def test_bundle_badges(client, monkeypatch):
    import app.progress as P
    monkeypatch.setattr(P, "BUNDLE_BADGES", (("brain_wake", 2), ("brain_walk", 3)))
    jid, cids = _job(client)
    assert "brain_wake" not in _explain(client, jid, cids[0])["reward"]["new_badges"]
    assert _explain(client, jid, cids[1])["reward"]["new_badges"] == ["brain_wake"]     # 개념 2개 해결
    assert _explain(client, jid, cids[1])["reward"]["new_badges"] == []                 # 같은 개념 다시 → 안 셈
    assert _explain(client, jid, cids[2])["reward"]["new_badges"] == ["brain_walk"]
    p = client.get("/api/progress").json()
    assert p["bundles_solved"] == 3
    assert {b["id"] for b in p["badges"] if b["earned_at"]} == {"newbie", "brain_wake", "brain_walk"}


def test_day_boundary_is_kst(client, monkeypatch):
    jid, cids = _job(client)
    _at(monkeypatch, D1, hour=23)
    _explain(client, jid, cids[0], good=False)
    _at(monkeypatch, D1 + ONE, hour=0)                                     # 한국 자정을 넘김 = 다음 날
    assert _explain(client, jid, cids[0], good=False)["reward"]["streak_days"] == 2


def _give_freezes(uid: int, n: int):
    _db(lambda conn: conn.execute(
        "INSERT INTO user_progress (user_id, freezes, updated_at) VALUES ($1, $2, 0)"
        " ON CONFLICT (user_id) DO UPDATE SET freezes = $2", uid, n))


def test_freeze_fills_gap(client, monkeypatch):
    jid, cids = _job(client)
    _at(monkeypatch, D1)
    _explain(client, jid, cids[0], good=False)
    _give_freezes(_uid(client), 1)
    _at(monkeypatch, D1 + 2 * ONE)                                         # 하루(D1+1) 빠짐
    p = client.get("/api/progress").json()
    assert p["frozen_now"] == [(D1 + ONE).isoformat()] and p["freezes"] == 0
    assert p["streak"]["current"] == 1                                     # 메운 날은 세지 않음
    assert client.get("/api/progress").json()["frozen_now"] == []          # 한 번만 씀
    assert _explain(client, jid, cids[0], good=False)["reward"]["streak_days"] == 2


def test_not_enough_freezes_breaks_streak(client, monkeypatch):
    jid, cids = _job(client)
    _at(monkeypatch, D1)
    _explain(client, jid, cids[0], good=False)
    _give_freezes(_uid(client), 1)
    _at(monkeypatch, D1 + 3 * ONE)                                         # 이틀 빠짐, 정지권 1개
    r = _explain(client, jid, cids[0], good=False)["reward"]
    assert r["streak_days"] == 1
    p = client.get("/api/progress").json()
    assert [d["status"] for d in p["days"]] == ["active", "frozen", "active"]   # D1, D1+1(메움), D1+3


# ------------------------------------------------------------------ 사용자 분리 · 동시 요청

def test_progress_is_per_user(client):
    jid, cids = _job(client)
    _explain(client, jid, cids[0])
    client.cookies.clear()
    login(client, "other")
    p = client.get("/api/progress").json()
    assert p["balance"] == 0 and p["days"] == [] and not any(b["earned_at"] for b in p["badges"])


def test_concurrent_requests_keep_once_and_cap(client, monkeypatch):
    """같은 사용자의 요청이 동시에 와도 (FOR UPDATE 잠금) 개념당 한 번 · 하루 상한이 지켜진다."""
    import app.progress as P
    from app.db import DB
    monkeypatch.setattr(P, "DAILY_BUNDLE_CAP", 2)
    uid = _uid(client)
    job, passed = {"id": "jx", "goal": "explain"}, {"passed": True, "try_no": 1}

    async def go():
        db = DB(TEST_DB)
        await db.open()
        try:
            same = await asyncio.gather(*[P.on_explain(db, uid, job, {"id": "c1", "kind": "todo"}, passed) for _ in range(5)])
            diff = await asyncio.gather(*[P.on_explain(db, uid, job, {"id": f"d{i}", "kind": "todo"}, passed) for i in range(5)])
            return same, diff
        finally:
            await db.close()
    same, diff = run_async(go())
    assert sum(r["bundle"] is not None for r in same) == 1
    assert sorted(r["bundle"]["capped"] for r in diff) == [False, True, True, True, True]
    one = same[[r["bundle"] is not None for r in same].index(True)]["bundle"]["points"]
    assert _ledger_sum(uid) == 2 * one
    assert _db(lambda conn: conn.fetchval("SELECT points FROM user_progress WHERE user_id = $1", uid)) == 2 * one
