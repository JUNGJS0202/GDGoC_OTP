"""상점 (shop.py): 목록 · 구매 규칙 · 착용 · 프로필 이미지, 친밀도 · 부스터 (progress.py)."""
from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import PASSWORD, TEST_DB, login, run_async
from test_progress import _concept, _explain, _job, _ledger_sum


def _db(fn):
    import asyncpg

    async def go():
        conn = await asyncpg.connect(TEST_DB)
        try:
            return await fn(conn)
        finally:
            await conn.close()
    return run_async(go())


def _uid(c) -> int:
    return c.get("/api/auth/me").json()["user_id"]


def _give(c, n: int) -> None:
    """포인트 n 주기 (내역도 같이 남겨 SUM(내역) = 잔액을 지킴)."""
    uid = _uid(c)

    async def f(conn):
        await conn.execute("INSERT INTO user_progress (user_id, updated_at) VALUES ($1, 0) ON CONFLICT DO NOTHING", uid)
        await conn.execute("INSERT INTO point_ledger (user_id, type, job_id, concept_id, points, day, created_at)"
                           " VALUES ($1, 'bundle', 'seed', $2, $3, '2026-11-27', 0)", uid, uuid.uuid4().hex, n)
        await conn.execute("UPDATE user_progress SET points = points + $2 WHERE user_id = $1", uid, n)
    _db(f)


def _buy(c, item_id: str):
    return c.post("/api/shop/buy", json={"item_id": item_id})


def _items(state: dict) -> dict:
    return {it["id"]: it for it in state["items"]}


def _err(r, status: int, code: str) -> None:
    assert r.status_code == status and r.json()["error"]["code"] == code, r.text


# ------------------------------------------------------------------ 목록 · 구매

def test_catalog_matches_frontend():
    """가격 · 종류가 프론트 js/progress.js ITEMS와 같은지 (프론트를 서버 값으로 바꾸기 전까지 두 곳에 있음)."""
    import json
    import re
    from conftest import REPO
    from app.shop import SHOP_ITEMS
    js = (REPO / "frontend" / "js" / "progress.js").read_text(encoding="utf-8")
    front = {m[0]: {"kind": m[1], "price": int(m[2])}
             for m in re.findall(r'id: "(\w+)", kind: "(\w+)",.*?price: (\d+)', js)}
    assert front == {k: {"kind": v["kind"], "price": v["price"]} for k, v in SHOP_ITEMS.items()}, json.dumps(front)


def test_shop_initial_state(client):
    s = client.get("/api/shop").json()
    assert s["balance"] == 0 and s["freezes"] == 0 and s["boosts"] == 0 and s["avatar"] is None
    assert len(s["items"]) == 21 and not any(it["can_buy"] for it in s["items"])
    assert _items(s)["freeze"]["reason"] == "포인트가 1,500P 모자라요."


def test_buy_consumables_and_limits(client):
    _give(client, 10000)
    s = _buy(client, "freeze").json()
    assert s["balance"] == 8500 and s["freezes"] == 1 and _items(s)["freeze"]["count"] == 1
    s = _buy(client, "freeze").json()docker
    assert s["freezes"] == 2 and _items(s)["freeze"]["can_buy"] is False
    _err(_buy(client, "freeze"), 409, "E_FREEZE_FULL")
    s = _buy(client, "booster").json()
    assert s["boosts"] == 3 and _items(s)["booster"]["reason"] == "아직 부스터가 3회 남았어요."
    _err(_buy(client, "booster"), 409, "E_BOOST_LEFT")
    assert client.get("/api/shop").json()["balance"] == 10000 - 1500 * 2 - 1200 == _ledger_sum(_uid(client))


def test_buy_owned_items_once(client):
    _give(client, 5000)
    s = _buy(client, "cap").json()
    assert _items(s)["cap"]["count"] == 1 and _items(s)["cap"]["equipped"] is False
    _err(_buy(client, "cap"), 409, "E_OWNED")
    assert client.get("/api/shop").json()["balance"] == 3000


def test_buy_badge(client):
    """상점 뱃지: 한 번만, 사면 뱃지 모음(GET /api/progress badges)에도."""
    _give(client, 13000)
    s = _buy(client, "shop_bokchi").json()
    assert s["balance"] == 5000 and _items(s)["shop_bokchi"]["count"] == 1
    _err(_buy(client, "shop_bokchi"), 409, "E_OWNED")
    _buy(client, "shop_oti_crossed")
    p = client.get("/api/progress").json()
    shop_badges = {b["id"]: b["earned_at"] for b in p["badges"] if b["group"] == "shop"}
    assert shop_badges["shop_bokchi"] and shop_badges["shop_oti_crossed"] and shop_badges["shop_oti"] is None
    _err(client.post("/api/shop/equip", json={"item_id": "shop_bokchi"}), 400, "E_BAD_ITEM")   # 입는 게 아님


def test_buy_rejections(client):
    _give(client, 999)
    r = _buy(client, "avatar_oti")
    _err(r, 409, "E_NOT_ENOUGH_POINTS")
    assert r.json()["error"]["message"] == "포인트가 1P 모자라요."
    r = _buy(client, "golden_cat")
    _err(r, 400, "E_BAD_ITEM")
    assert r.json()["error"]["field"] == "item_id"
    assert client.get("/api/shop").json()["balance"] == 999                 # 실패하면 안 빠짐


def test_double_click_buys_once(client):
    """같은 상품을 동시에 여러 번 사도 잠금 때문에 한 번만 (잔액 1500 = 정지권 1개 값)."""
    _give(client, 1500)
    with ThreadPoolExecutor(4) as ex:
        codes = sorted(r.status_code for r in ex.map(lambda _: _buy(client, "freeze"), range(4)))
    assert codes == [200, 409, 409, 409]
    s = client.get("/api/shop").json()
    assert s["balance"] == 0 and s["freezes"] == 1


# ------------------------------------------------------------------ 착용 · 프로필 이미지

def test_equip(client, monkeypatch):
    import app.shop as shop
    monkeypatch.setitem(shop.SHOP_ITEMS, "crown", {"id": "crown", "kind": "accessory", "price": 100, "mate": "oti", "slot": "head"})
    _give(client, 10000)
    _err(client.post("/api/shop/equip", json={"item_id": "cap"}), 409, "E_NOT_OWNED")
    _err(client.post("/api/shop/equip", json={"item_id": "freeze"}), 400, "E_BAD_ITEM")
    for i in ("cap", "crown", "ribbon"):
        _buy(client, i)
    eq = lambda s: {k for k, v in _items(s).items() if v["equipped"]}   # noqa: E731
    assert eq(client.post("/api/shop/equip", json={"item_id": "cap"}).json()) == {"cap"}
    assert eq(client.post("/api/shop/equip", json={"item_id": "ribbon"}).json()) == {"cap", "ribbon"}   # 다른 메이트는 따로
    assert eq(client.post("/api/shop/equip", json={"item_id": "crown"}).json()) == {"crown", "ribbon"}  # 같은 메이트 · 자리는 바꿔 입음
    assert eq(client.post("/api/shop/equip", json={"item_id": "crown", "on": False}).json()) == {"ribbon"}
    p = client.get("/api/progress").json()
    assert p["equipped"] == ["ribbon"] and set(p["owned"]) == {"cap", "crown", "ribbon"}


def test_avatar(client):
    _give(client, 3000)
    _err(client.post("/api/shop/avatar", json={"item_id": "avatar_popo"}), 409, "E_NOT_OWNED")
    _err(client.post("/api/shop/avatar", json={"item_id": "cap"}), 400, "E_BAD_ITEM")
    _buy(client, "avatar_popo")
    assert client.post("/api/shop/avatar", json={"item_id": "avatar_popo"}).json()["avatar"] == "avatar_popo"
    assert client.get("/api/progress").json()["avatar"] == "avatar_popo"
    assert client.post("/api/shop/avatar", json={"item_id": None}).json()["avatar"] is None


def test_shop_is_per_user(client):
    _give(client, 5000)
    _buy(client, "cap")
    client.cookies.clear()
    login(client, "other")
    s = client.get("/api/shop").json()
    assert s["balance"] == 0 and _items(s)["cap"]["count"] == 0
    _err(client.post("/api/shop/equip", json={"item_id": "cap"}), 409, "E_NOT_OWNED")


# ------------------------------------------------------------------ 친밀도 · 부스터 (progress.on_explain)

def test_bond_and_booster(client):
    client.patch("/api/auth/me", json={"pet_id": "pet2"})
    jid, cids = _job(client)
    assert client.get("/api/progress").json()["bond"] == 0                  # 0에서 시작
    _explain(client, jid, cids[0], good=False)
    r = _explain(client, jid, cids[0])["reward"]
    assert r["bond"] == {"from": 0, "to": 3, "boosted": False, "boosts_left": 0}
    assert _explain(client, jid, cids[0])["reward"]["bond"] is None          # 같은 개념 다시 통과 → 안 오름

    _give(client, 1200)
    _buy(client, "booster")
    r = _explain(client, jid, cids[1])["reward"]
    assert r["bond"] == {"from": 3, "to": 9, "boosted": True, "boosts_left": 2}
    p = client.get("/api/progress").json()
    assert p["bond"] == 9 and p["boosts"] == 2
    assert client.get("/api/shop").json()["items"][1]["reason"] == "아직 부스터가 2회 남았어요."


@pytest.mark.parametrize("pet", [None, "none"])
def test_no_bond_without_pet(client, pet):
    if pet:
        client.patch("/api/auth/me", json={"pet_id": pet})
    _give(client, 1200)
    _buy(client, "booster")
    jid, cids = _job(client)
    assert _explain(client, jid, cids[0])["reward"]["bond"] is None
    p = client.get("/api/progress").json()
    assert p["bond"] == 0 and p["boosts"] == 3                              # 펫 없이 쓰면 부스터도 안 씀
