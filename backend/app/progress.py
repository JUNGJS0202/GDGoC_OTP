"""학습 진행 · 보상 — 프론트 js/progress.js · js/badges.js의 규칙을 서버로 옮긴 것. 점수 공식은 reward.py.

- 출석: 설명(explain) · 추가 답변(followup)을 제출하면 그날(한국 시간)이 active. 통과 여부와 무관 (프론트 ATTENDANCE = "explain").
- 스트릭: 오늘(출석했으면, 아니면 어제)부터 거꾸로 이어진 active 일수. frozen(정지권으로 메운 날)은 이어 주되 세지 않는다.
- 정지권: 출석 · 조회 때 마지막 출석일 다음 날 ~ 어제 사이의 빈 날을 하나씩 메운다. 모자라면 거기서 스트릭이 끊긴다.
- 보상: 통과한 개념마다 한 번 (uq_ledger_bundle). 하루 번들 상한을 넘으면 0점으로 기록.
       과제의 모든 개념(실패한 번들 제외)을 통과하면 완주 보너스 한 번 (uq_ledger_completion).
- 뱃지 (user_badges, 한 번 받으면 영구. 이름 · 그림은 프론트 js/badges.js · badge-art-extra.js):
    연속 학습  max(최장, 현재) 연속이 단계 일수에 닿으면. 스트릭이 끊겨도 뺏지 않는다
    번들 해결  처음 통과한 개념(보상 내역의 bundle, 하루 상한으로 0점이었던 것 포함) 수가 단계에 닿으면
    복귀      마지막 출석 뒤 RETURN_REST_DAYS일 이상 쉬었다가(정지권으로 메운 날은 쉰 날이 아님) 그날 처음 제출하면
    상점      shop.py에서 산다 (SHOP_BADGES)
- 친밀도: 학습 메이트를 켠 사용자(pet_id가 pet1~4)가 개념을 처음 통과하면 +3. 부스터(상점)가 남아 있으면 1회 쓰고 +6.
  0에서 시작한다. 펫 없이 쓰는 사용자(none · 아직 안 고름)는 오르지도 부스터를 쓰지도 않는다.
- 한 사용자의 기록은 user_progress 행을 FOR UPDATE로 잠근 트랜잭션 안에서만 바꾼다
  → 같은 사용자의 요청이 동시에 와도 하루 상한 · 중복 지급 · 잔액이 지켜진다.
"""
from __future__ import annotations

from datetime import date, timedelta

import asyncpg

from . import reward as R
from .auth import PET_IDS
from .db import DB, kst_day, now

DAILY_BUNDLE_CAP = 30        # 하루에 보상받는 개념 수 (넘으면 0점으로 기록)
DAILY_REPORT_CAP = 5         # 하루 오류 신고 보너스 수 (신고 기능이 생기면 씀)
FREEZE_MAX = 2
BOND_PASS, BOND_BOOSTED = 3, 6   # 처음 통과할 때 친밀도 (부스터를 쓰면 2배)
# 연속 학습 뱃지: (id, 일수). js/badges.js TIERS와 같은 값. 이름 · 그림은 프론트에 둔다
BADGES = (("newbie", 1), ("three", 3), ("month", 30), ("d100", 100), ("half", 183), ("year", 365))
# 번들 해결 뱃지: (id, 처음 통과한 개념 수)
BUNDLE_BADGES = (("brain_wake", 10), ("brain_walk", 50), ("brain_run", 100), ("brain_spark", 250), ("brain_fresh", 500),
                 ("brain_goat", 1000))
RETURN_BADGE, RETURN_REST_DAYS = "sunbath", 3      # 복귀 뱃지 "일광욕": 3일 이상 쉬고 돌아오면
SHOP_BADGES = ("shop_oti", "shop_oti_crossed", "shop_bokchi")   # 상점에서 파는 뱃지 (가격은 shop.py SHOP_ITEMS)
# GET /api/progress의 badges 순서 · 모양
ALL_BADGES = ([{"id": b, "group": "streak", "days": n} for b, n in BADGES]
              + [{"id": b, "group": "bundle", "need": n} for b, n in BUNDLE_BADGES]
              + [{"id": RETURN_BADGE, "group": "return", "rest_days": RETURN_REST_DAYS}]
              + [{"id": b, "group": "shop"} for b in SHOP_BADGES])
ONE = timedelta(days=1)


# ------------------------------------------------------------------ 계산 (DB 없이)

def streak(days: dict[date, str], today: date) -> int:
    """연속 출석 일수. 오늘 아직 출석 전이면 어제까지로 센다 (오늘 안 했다고 바로 0이 되지 않게)."""
    d = today if days.get(today) == "active" else today - ONE
    n = 0
    while d in days:
        if days[d] == "active":
            n += 1
        d -= ONE
    return n


def best(days: dict[date, str]) -> int:
    """가장 길었던 연속 출석 일수."""
    top = run = 0
    prev = None
    for d in sorted(days):
        run = run if prev is not None and prev + ONE == d else 0
        if days[d] == "active":
            run += 1
        top = max(top, run)
        prev = d
    return top


def rest_days(days: dict[date, str], today: date) -> int:
    """마지막 출석(오늘 전) 뒤로 쉰 날 수 (정지권으로 메운 날은 빼고). 출석한 적이 없으면 0."""
    past = [d for d, s in days.items() if s == "active" and d < today]
    if not past:
        return 0
    last = max(past)
    return sum(1 for k in range(1, (today - last).days) if last + k * ONE not in days)


def badges_reached(days: dict[date, str], today: date) -> list[str]:
    reach = max(best(days), streak(days, today))
    return [bid for bid, n in BADGES if reach >= n]


# ------------------------------------------------------------------ DB (트랜잭션 안에서 부르는 조각)

async def _lock(c: asyncpg.Connection, uid: int, t: float) -> asyncpg.Record:
    await c.execute("INSERT INTO user_progress (user_id, updated_at) VALUES ($1, $2) ON CONFLICT DO NOTHING", uid, t)
    return await c.fetchrow("SELECT * FROM user_progress WHERE user_id = $1 FOR UPDATE", uid)


async def _days(c: asyncpg.Connection, uid: int) -> dict[date, str]:
    return {r["day"]: r["status"] for r in await c.fetch("SELECT day, status FROM attendance WHERE user_id = $1", uid)}


async def _add_points(c: asyncpg.Connection, uid: int, pts: int, t: float) -> None:
    await c.execute("UPDATE user_progress SET points = points + $2, updated_at = $3 WHERE user_id = $1", uid, pts, t)


async def _settle(c, uid: int, freezes: int, days: dict[date, str], today: date, t: float) -> list[date]:
    """마지막 출석일 다음 날 ~ 어제의 빈 날을 정지권으로 메운다 → 메운 날들. days를 그 자리에서 고친다."""
    past = [d for d, s in days.items() if s == "active" and d < today]
    if not past or freezes <= 0:
        return []
    used = []
    d = max(past) + ONE
    while d < today and freezes > 0:
        if d not in days:
            freezes -= 1
            days[d] = "frozen"
            used.append(d)
            await c.execute("INSERT INTO attendance (user_id, day, status) VALUES ($1, $2, 'frozen')", uid, d)
            await c.execute("INSERT INTO point_ledger (user_id, type, points, factors, day, created_at)"
                            " VALUES ($1, 'freeze_used', 0, $2, $3, $4)", uid, {"filled": d.isoformat()}, today, t)
        d += ONE
    if used:
        await c.execute("UPDATE user_progress SET freezes = freezes - $2, updated_at = $3 WHERE user_id = $1",
                        uid, len(used), t)
    return used


async def _award(c, uid: int, ids: list[str], t: float) -> list[str]:
    """뱃지 주기 → 이번에 새로 받은 것만."""
    new = []
    for bid in ids:
        if await c.fetchval("INSERT INTO user_badges (user_id, badge_id, earned_at) VALUES ($1, $2, $3)"
                            " ON CONFLICT DO NOTHING RETURNING badge_id", uid, bid, t):
            new.append(bid)
    return new


async def _grant_bundle(c, uid: int, job: dict, concept: dict, try_no: int, streak_days: int,
                        today: date, t: float) -> dict | None:
    """개념 통과 보상. 이미 받은 개념이면 None."""
    r = R.bundle_reward(job["goal"], concept, streak_days, try_no)
    n_today = await c.fetchval("SELECT count(*) FROM point_ledger WHERE user_id = $1 AND day = $2 AND type = 'bundle'",
                               uid, today)
    capped = n_today >= DAILY_BUNDLE_CAP
    pts = 0 if capped else r["points"]
    lid = await c.fetchval(
        "INSERT INTO point_ledger (user_id, type, job_id, concept_id, points, capped, factors, day, created_at)"
        " VALUES ($1, 'bundle', $2, $3, $4, $5, $6, $7, $8) ON CONFLICT DO NOTHING RETURNING id",
        uid, job["id"], concept["id"], pts, capped, {**r["factors"], "streak_days": streak_days, "try_no": try_no}, today, t)
    if lid is None:
        return None
    if pts:
        await _add_points(c, uid, pts, t)
    return {"points": pts, "capped": capped, "factors": r["factors"]}


async def _job_summary(c, uid: int, job_id: str) -> dict:
    """과제 하나에서 받은 것 (완주 축하 카드용, progress.js jobSummary와 같은 모양)."""
    r = await c.fetchrow(
        "SELECT COALESCE(SUM(points) FILTER (WHERE type = 'bundle'), 0) AS bundles,"
        " COUNT(*) FILTER (WHERE type = 'bundle') AS count,"
        " COALESCE(SUM(points) FILTER (WHERE type = 'completion'), 0) AS completion"
        " FROM point_ledger WHERE user_id = $1 AND job_id = $2", uid, job_id)
    return dict(r)


async def _grant_completion(c, uid: int, job_id: str, today: date, t: float) -> dict | None:
    """과제의 모든 개념(번들이 실패하지 않은 것)을 통과했으면 완주 보너스. 아니면 · 이미 받았으면 None."""
    ids = [r["id"] for r in await c.fetch(
        "SELECT c.id FROM concepts c JOIN bundles b ON b.job_id = c.job_id AND b.concept_id = c.id"
        " WHERE c.job_id = $1 AND b.status <> 'failed'", job_id)]
    got = {r["concept_id"]: r["points"] for r in await c.fetch(
        "SELECT concept_id, points FROM point_ledger WHERE user_id = $1 AND job_id = $2 AND type = 'bundle'", uid, job_id)}
    if not ids or any(i not in got for i in ids):
        return None
    bonus = R.completion_bonus([got[i] for i in ids])
    lid = await c.fetchval(
        "INSERT INTO point_ledger (user_id, type, job_id, points, day, created_at)"
        " VALUES ($1, 'completion', $2, $3, $4, $5) ON CONFLICT DO NOTHING RETURNING id", uid, job_id, bonus, today, t)
    if lid is None:
        return None
    if bonus:
        await _add_points(c, uid, bonus, t)
    return {"points": bonus}


async def _bundles_solved(c, uid: int) -> int:
    return await c.fetchval("SELECT count(*) FROM point_ledger WHERE user_id = $1 AND type = 'bundle'", uid)


async def _bond(c, uid: int, t: float) -> dict | None:
    """개념을 처음 통과했을 때 친밀도. 펫 없이 쓰면 None."""
    if await c.fetchval("SELECT pet_id FROM users WHERE id = $1", uid) not in PET_IDS:
        return None
    prog = await c.fetchrow("SELECT bond, boosts FROM user_progress WHERE user_id = $1", uid)
    boosted = prog["boosts"] > 0
    add = BOND_BOOSTED if boosted else BOND_PASS
    await c.execute("UPDATE user_progress SET bond = bond + $2, boosts = boosts - $3, updated_at = $4 WHERE user_id = $1",
                    uid, add, int(boosted), t)
    if boosted:
        await c.execute("INSERT INTO point_ledger (user_id, type, points, day, created_at) VALUES ($1, 'boost_used', 0, $2, $3)",
                        uid, kst_day(t), t)
    return {"from": prog["bond"], "to": prog["bond"] + add, "boosted": boosted,
            "boosts_left": prog["boosts"] - int(boosted)}


# ------------------------------------------------------------------ API에서 부르는 것

async def on_explain(db: DB, uid: int, job: dict, concept: dict, attempt: dict) -> dict:
    """설명 · 추가 답변을 채점해 저장한 뒤 부른다: 출석 → 뱃지 → (통과면) 개념 보상 → 완주 보너스.

    → {"balance", "streak_days", "bundle": {points, capped, factors} | None, "completion": {points} | None,
       "job_summary": {bundles, count, completion} | None, "new_badges": [id] (연속 · 복귀 · 번들 해결),
       "bond": {from, to, boosted, boosts_left} | None}
       bundle이 None = 통과하지 못했거나 이미 보상받은 개념. bond는 처음 통과 + 펫을 켠 사용자일 때만
    """
    t = now()
    today = kst_day(t)
    async with db.transaction() as c:
        prog = await _lock(c, uid, t)
        days = await _days(c, uid)
        await _settle(c, uid, prog["freezes"], days, today, t)
        returned = False
        if days.get(today) != "active":                 # 오늘 첫 제출
            returned = rest_days(days, today) >= RETURN_REST_DAYS
            await c.execute("INSERT INTO attendance (user_id, day, status) VALUES ($1, $2, 'active')"
                            " ON CONFLICT (user_id, day) DO UPDATE SET status = 'active'", uid, today)
            days[today] = "active"
        sd = streak(days, today)
        out = {"streak_days": sd, "bundle": None, "completion": None, "job_summary": None, "bond": None,
               "new_badges": await _award(c, uid, badges_reached(days, today) + ([RETURN_BADGE] if returned else []), t)}
        if attempt["passed"]:
            out["bundle"] = await _grant_bundle(c, uid, job, concept, attempt["try_no"], sd, today, t)
            if out["bundle"]:                       # 이 개념을 처음 통과 (하루 상한으로 0점이어도)
                out["bond"] = await _bond(c, uid, t)
                out["completion"] = await _grant_completion(c, uid, job["id"], today, t)
                if out["completion"]:
                    out["job_summary"] = await _job_summary(c, uid, job["id"])
                solved = await _bundles_solved(c, uid)
                out["new_badges"] += await _award(c, uid, [b for b, n in BUNDLE_BADGES if solved >= n], t)
        out["balance"] = await c.fetchval("SELECT points FROM user_progress WHERE user_id = $1", uid)
    return out


async def snapshot(db: DB, uid: int, n_days: int = 105) -> dict:
    """GET /api/progress: 잔액 · 소지품 · 스트릭 · 최근 n_days일 잔디 · 뱃지 · 오늘 받은 수.
    프론트가 앱을 열 때 settle()하던 것처럼, 조회할 때 정지권으로 빈 날을 메운다 (그래서 쓰기가 있는 GET)."""
    t = now()
    today = kst_day(t)
    start = today - timedelta(days=n_days - 1)
    async with db.transaction() as c:
        prog = await _lock(c, uid, t)
        days = await _days(c, uid)
        filled = await _settle(c, uid, prog["freezes"], days, today, t)
        prog = await c.fetchrow("SELECT points, freezes, boosts, bond, avatar FROM user_progress WHERE user_id = $1", uid)
        items = await c.fetch("SELECT item_id, equipped FROM user_items WHERE user_id = $1 ORDER BY acquired_at", uid)
        passed = {r["day"]: r["n"] for r in await c.fetch(
            "SELECT day, count(*) AS n FROM point_ledger WHERE user_id = $1 AND type = 'bundle' AND day >= $2 GROUP BY day",
            uid, start)}
        reports = await c.fetchval("SELECT count(*) FROM point_ledger WHERE user_id = $1 AND type = 'report' AND day = $2",
                                   uid, today)
        earned = {r["badge_id"]: r["earned_at"] for r in await c.fetch(
            "SELECT badge_id, earned_at FROM user_badges WHERE user_id = $1", uid)}
        solved = await _bundles_solved(c, uid)
    return {
        "balance": prog["points"], "freezes": prog["freezes"], "freeze_max": FREEZE_MAX, "boosts": prog["boosts"],
        "bond": prog["bond"], "avatar": prog["avatar"],
        "owned": [r["item_id"] for r in items], "equipped": [r["item_id"] for r in items if r["equipped"]],
        "today": today.isoformat(),
        "streak": {"current": streak(days, today), "best": best(days)},
        "days": [{"day": d.isoformat(), "status": days.get(d), "passed": passed.get(d, 0)}
                 for d in sorted(set(passed) | {x for x in days if x >= start})],
        "frozen_now": [d.isoformat() for d in filled],
        "badges": [{**b, "earned_at": earned.get(b["id"])} for b in ALL_BADGES],
        "bundles_solved": solved,                      # 처음 통과한 개념 수 (번들 해결 뱃지 진행)
        "today_counts": {"bundles": passed.get(today, 0), "bundle_cap": DAILY_BUNDLE_CAP,
                         "reports": reports, "report_cap": DAILY_REPORT_CAP},
    }
