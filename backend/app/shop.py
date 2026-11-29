"""상점: 상품 목록 · 구매 · 액세서리 착용 · 프로필 이미지. 프론트 js/progress.js의 ITEMS · buy · equip · setAvatar를 서버로.

- 가격과 살 수 있는지는 서버가 정한다. 프론트는 이름 · 설명 · 그림만 갖고 GET /api/shop의 price · can_buy를 쓴다.
- 구매는 progress.py와 같이 user_progress 행을 FOR UPDATE로 잠그고 처리한다 (두 번 눌러도 이중 차감 · 음수 잔액 없음).
- 정지권 쓰기는 progress._settle, 부스터 쓰기 · 친밀도는 progress.on_explain(개념을 처음 통과할 때)에서 한다.
- 모든 변경 API는 GET /api/shop과 같은 모양을 돌려준다 (화면을 그대로 다시 그리면 됨).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from .auth import AuthError, current_user
from .db import kst_day, now
from .progress import FREEZE_MAX, SHOP_BADGES, _lock

BOOST_CHARGES = 3
# 상품 (js/progress.js ITEMS와 같은 id). mate = 그 메이트 전용 (js/mates.js id: oti=pet1 · silpi=pet2 · popo=pet3 · bokchi=pet4)
# 새 상품은 뒤에 추가만 하고, 이미 판 id의 뜻을 바꾸지 않는다
SHOP_ITEMS: dict[str, dict] = {it["id"]: it for it in [
    {"id": "freeze", "kind": "consumable", "price": 1500, "max": FREEZE_MAX},
    {"id": "booster", "kind": "consumable", "price": 1200, "charges": BOOST_CHARGES},
    {"id": "cap", "kind": "accessory", "price": 2000, "mate": "oti", "slot": "head"},
    {"id": "pixel_shades", "kind": "accessory", "price": 2500, "mate": "silpi", "slot": "face"},
    {"id": "propeller", "kind": "accessory", "price": 2500, "mate": "bokchi", "slot": "head"},
    {"id": "ribbon", "kind": "accessory", "price": 2000, "mate": "popo", "slot": "head"},
    {"id": "santa_hat", "kind": "accessory", "price": 2000, "mate": "oti", "slot": "head"},
    {"id": "winter_earmuffs", "kind": "accessory", "price": 2500, "mate": "silpi", "slot": "head"},
    {"id": "winter_scarf", "kind": "accessory", "price": 2000, "mate": "popo", "slot": "neck"},
    {"id": "reindeer_band", "kind": "accessory", "price": 2500, "mate": "bokchi", "slot": "head"},
    {"id": "sprout_beanie", "kind": "accessory", "price": 2000, "mate": "oti", "slot": "head"},
    {"id": "flower_headband", "kind": "accessory", "price": 2500, "mate": "silpi", "slot": "head"},
    {"id": "bandage", "kind": "accessory", "price": 2000, "mate": "popo", "slot": "face"},
    {"id": "fish_pin", "kind": "accessory", "price": 2500, "mate": "bokchi", "slot": "head"},
    {"id": "avatar_oti", "kind": "avatar", "price": 1000, "mate": "oti"},
    {"id": "avatar_silpi", "kind": "avatar", "price": 1000, "mate": "silpi"},
    {"id": "avatar_popo", "kind": "avatar", "price": 1000, "mate": "popo"},
    {"id": "avatar_bokchi", "kind": "avatar", "price": 1000, "mate": "bokchi"},
    # 상점 뱃지 (2026-11-27): 사면 뱃지 모음에 영구로 (user_badges). id는 progress.SHOP_BADGES
    {"id": "shop_oti", "kind": "badge", "price": 5000},
    {"id": "shop_oti_crossed", "kind": "badge", "price": 5000},
    {"id": "shop_bokchi", "kind": "badge", "price": 8000},
]}
assert {i for i, it in SHOP_ITEMS.items() if it["kind"] == "badge"} == set(SHOP_BADGES)
OWNED_ONCE = ("accessory", "avatar", "badge")   # 한 번만 사는 것 (user_items)

router = APIRouter(prefix="/api/shop")


class ItemIn(BaseModel):
    item_id: str


class EquipIn(BaseModel):
    item_id: str
    on: bool = True


class AvatarIn(BaseModel):
    item_id: str | None = None      # None = 기본 프로필


def _item(item_id: str, kind: str | None = None) -> dict:
    it = SHOP_ITEMS.get(item_id)
    if not it or (kind and it["kind"] != kind):
        raise AuthError(400, "E_BAD_ITEM", "없는 상품이에요." if not it else "이 상품은 그렇게 쓸 수 없어요.", "item_id")
    return it


def _why_not(it: dict, prog, owned: set[str]) -> tuple[str, str] | None:
    """살 수 없는 이유 (code, message). 살 수 있으면 None. 순서는 progress.js buy()와 같다."""
    if it["id"] == "freeze" and prog["freezes"] >= FREEZE_MAX:
        return "E_FREEZE_FULL", f"최대 {FREEZE_MAX}개까지 가질 수 있어요."
    if it["id"] == "booster" and prog["boosts"] > 0:
        return "E_BOOST_LEFT", f"아직 부스터가 {prog['boosts']}회 남았어요."
    if it["kind"] in OWNED_ONCE and it["id"] in owned:
        return "E_OWNED", "이미 가지고 있어요."
    if prog["points"] < it["price"]:
        return "E_NOT_ENOUGH_POINTS", f"포인트가 {it['price'] - prog['points']:,}P 모자라요."
    return None


async def _items(c, uid: int) -> dict[str, bool]:
    """가진 상품 id → 착용 중인지."""
    return {r["item_id"]: r["equipped"] for r in await c.fetch("SELECT item_id, equipped FROM user_items WHERE user_id = $1", uid)}


async def _state(c, uid: int) -> dict:
    prog = await c.fetchrow("SELECT * FROM user_progress WHERE user_id = $1", uid)
    have = await _items(c, uid)
    out = []
    for it in SHOP_ITEMS.values():
        count = (prog["freezes"] if it["id"] == "freeze" else prog["boosts"] if it["id"] == "booster"
                 else int(it["id"] in have))
        why = _why_not(it, prog, set(have))
        out.append({**it, "count": count, "equipped": bool(have.get(it["id"])),
                    "can_buy": why is None, "reason": why[1] if why else None})
    return {"balance": prog["points"], "freezes": prog["freezes"], "freeze_max": FREEZE_MAX, "boosts": prog["boosts"],
            "avatar": prog["avatar"], "items": out}


@router.get("")
async def shop(request: Request, user: dict = Depends(current_user)):
    async with request.app.state.db.transaction() as c:
        await _lock(c, user["id"], now())
        return await _state(c, user["id"])


@router.post("/buy")
async def buy(body: ItemIn, request: Request, user: dict = Depends(current_user)):
    it = _item(body.item_id)
    uid, t = user["id"], now()
    async with request.app.state.db.transaction() as c:
        prog = await _lock(c, uid, t)
        why = _why_not(it, prog, set(await _items(c, uid)))
        if why:
            raise AuthError(409, *why)
        await c.execute("UPDATE user_progress SET points = points - $2, updated_at = $3 WHERE user_id = $1", uid, it["price"], t)
        await c.execute("INSERT INTO point_ledger (user_id, type, item_id, points, day, created_at)"
                        " VALUES ($1, 'purchase', $2, $3, $4, $5)", uid, it["id"], -it["price"], kst_day(t), t)
        if it["id"] == "freeze":
            await c.execute("UPDATE user_progress SET freezes = freezes + 1 WHERE user_id = $1", uid)
        elif it["id"] == "booster":
            await c.execute("UPDATE user_progress SET boosts = boosts + $2 WHERE user_id = $1", uid, it["charges"])
        else:
            await c.execute("INSERT INTO user_items (user_id, item_id, acquired_at) VALUES ($1, $2, $3)", uid, it["id"], t)
            if it["kind"] == "badge":   # 뱃지 모음에도 (GET /api/progress badges)
                await c.execute("INSERT INTO user_badges (user_id, badge_id, earned_at) VALUES ($1, $2, $3)"
                                " ON CONFLICT DO NOTHING", uid, it["id"], t)
        return await _state(c, uid)


@router.post("/equip")
async def equip(body: EquipIn, request: Request, user: dict = Depends(current_user)):
    """액세서리 착용 · 벗기. 같은 메이트의 같은 자리에 입고 있던 것은 벗긴다 (메이트마다 따로 입고 있음)."""
    it = _item(body.item_id, "accessory")
    uid, t = user["id"], now()
    async with request.app.state.db.transaction() as c:
        await _lock(c, uid, t)
        if it["id"] not in await _items(c, uid):
            raise AuthError(409, "E_NOT_OWNED", "아직 가지고 있지 않은 상품이에요.", "item_id")
        if body.on:
            same = [x["id"] for x in SHOP_ITEMS.values()
                    if x["kind"] == "accessory" and x["mate"] == it["mate"] and x["slot"] == it["slot"]]
            await c.execute("UPDATE user_items SET equipped = FALSE WHERE user_id = $1 AND item_id = ANY($2::text[])", uid, same)
        await c.execute("UPDATE user_items SET equipped = $3 WHERE user_id = $1 AND item_id = $2", uid, it["id"], body.on)
        return await _state(c, uid)


@router.post("/avatar")
async def avatar(body: AvatarIn, request: Request, user: dict = Depends(current_user)):
    """프로필 이미지 사용 (가진 것만). item_id = null이면 기본 이미지."""
    uid, t = user["id"], now()
    if body.item_id is not None:
        _item(body.item_id, "avatar")
    async with request.app.state.db.transaction() as c:
        await _lock(c, uid, t)
        if body.item_id is not None and body.item_id not in await _items(c, uid):
            raise AuthError(409, "E_NOT_OWNED", "아직 가지고 있지 않은 프로필 이미지예요.", "item_id")
        await c.execute("UPDATE user_progress SET avatar = $2, updated_at = $3 WHERE user_id = $1", uid, body.item_id, t)
        return await _state(c, uid)
