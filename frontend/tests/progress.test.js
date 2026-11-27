// node --test frontend/tests/*.test.js   — 서버 기록 창구 (progress.js createClient): 서버 응답을 화면 값으로
const test = require("node:test");
const assert = require("node:assert/strict");
const { createClient } = require("../js/progress.js");

const T = "2026-11-27";
function snapshot(over = {}) {
  return {
    balance: 1200, freezes: 1, freeze_max: 2, boosts: 0, bond: 9, avatar: null, owned: ["cap"], equipped: ["cap"], today: T,
    streak: { current: 2, best: 5 },
    days: [{ day: "2026-11-25", status: "active", passed: 1 }, { day: "2026-11-26", status: "frozen", passed: 0 }, { day: T, status: "active", passed: 2 }],
    frozen_now: ["2026-11-26"],
    badges: [{ id: "newbie", days: 1, earned_at: 100 }, { id: "three", days: 3, earned_at: 200 }, { id: "month", days: 30, earned_at: null }],
    today_counts: { bundles: 2, bundle_cap: 30, reports: 0, report_cap: 5 }, ...over,
  };
}
function shopState(over = {}) {
  return { balance: 1200, freezes: 1, freeze_max: 2, boosts: 0, avatar: null, ...over,
    items: [
      { id: "freeze", kind: "consumable", price: 1500, count: 1, equipped: false, can_buy: false, reason: "포인트가 300P 모자라요." },
      { id: "cap", kind: "accessory", price: 1800, count: 1, equipped: true, can_buy: false, reason: "이미 가지고 있어요." },
      ...(over.items || []),
    ] };
}
function fakeApi({ buyError } = {}) {
  const calls = [];
  return {
    calls,
    progress: async () => snapshot(),
    shop: {
      get: async () => shopState(),
      buy: async (id) => { calls.push(["buy", id]); if (buyError) throw Object.assign(new Error(buyError), { code: "E_NOT_ENOUGH_POINTS" }); return shopState({ balance: 0 }); },
      equip: async (id, on) => { calls.push(["equip", id, on]); return shopState(); },
      avatar: async (id) => { calls.push(["avatar", id]); return shopState({ avatar: id }); },
    },
  };
}

test("reload: 서버 기록을 화면 값으로 (스트릭 · 정지권으로 메운 날 · 뱃지 · 가진 상품)", async () => {
  const p = createClient(fakeApi());
  assert.deepEqual(await p.reload(), ["2026-11-26"]);            // 이번에 정지권으로 메운 날 → app.js 토스트
  assert.equal(p.points, 1200);
  assert.equal(p.today(), T);
  assert.equal(p.streak(), 2);                                    // 25일 · (26일 정지권) · 27일
  assert.equal(p.best(), 5);                                      // 서버의 최장 기록 (불러온 기간 밖 포함)
  assert.deepEqual(p.dayInfo("2026-11-26"), { active: false, frozen: true, passed: 0 });
  assert.equal(p.grass(15).flat().find((c) => c.day === T).level, 2);
  assert.ok(p.badgeEarned("three") && !p.badgeEarned("month"));
  assert.deepEqual(p.inventory, { cap: true });
  assert.deepEqual(p.equipped, { cap: true });
  assert.equal(p.price("cap"), 1800);                             // 가격은 서버 값
  assert.equal(p.bond, 9);
});

test("apply: 설명 응답의 reward를 반영", async () => {
  const p = createClient(fakeApi());
  await p.reload();
  assert.equal(p.apply(null), null);                              // 서버가 보상 처리에 실패하면 화면은 그대로
  const fail = { balance: 1200, streak_days: 2, bundle: null, completion: null, job_summary: null, new_badges: [], bond: null };
  assert.equal(p.apply(fail, "j1"), null);
  const pass = { balance: 1823, streak_days: 2, bundle: { points: 623, capped: false, factors: { goal: 1.2 } },
    completion: { points: 375 }, job_summary: { bundles: 935, count: 2, completion: 375 }, new_badges: ["month"],
    bond: { from: 9, to: 15, boosted: true, boosts_left: 2 } };
  const g = p.apply(pass, "j1");
  assert.deepEqual(g, { points: 623, factors: { goal: 1.2 }, capped: false, streakDays: 2, completion: { points: 375 },
    bond: pass.bond, jobSummary: pass.job_summary });
  assert.equal(p.points, 1823);
  assert.equal(p.bond, 15);
  assert.equal(p.boosts, 2);
  assert.equal(p.dayInfo(T).passed, 3);                           // 잔디 진하기 +1
  assert.ok(p.badgeEarned("month"));
  assert.deepEqual(p.jobSummary("j1"), pass.job_summary);
});

test("상점: 서버 결과로 바뀌고, 못 사면 서버가 준 이유", async () => {
  const api = fakeApi();
  const p = createClient(api);
  await p.reload();
  assert.deepEqual(await p.buy("freeze"), { ok: true });
  assert.equal(p.points, 0);
  await p.equip("cap", false);
  await p.setAvatar(null);
  assert.deepEqual(api.calls, [["buy", "freeze"], ["equip", "cap", false], ["avatar", null]]);

  const q = createClient(fakeApi({ buyError: "포인트가 300P 모자라요." }));
  await q.reload();
  assert.deepEqual(await q.buy("freeze"), { ok: false, reason: "포인트가 300P 모자라요.", code: "E_NOT_ENOUGH_POINTS" });
  assert.equal(q.points, 1200);
});

test("로그아웃: 빈 기록", async () => {
  const p = createClient(fakeApi());
  await p.reload();
  await p.reload(false);
  assert.equal(p.points, 0);
  assert.equal(p.streak(), 0);
  assert.ok(!p.badgeEarned("newbie"));
});

test("뱃지: 번들 해결 수 · 상점 뱃지는 사면 바로 모음에", async () => {
  const api = fakeApi();
  api.progress = async () => snapshot({ bundles_solved: 9, badges: [...snapshot().badges, { id: "brain_wake", group: "bundle", need: 10, earned_at: null }] });
  const p = createClient(api);
  await p.reload();
  assert.equal(p.bundlesSolved, 9);
  p.apply({ balance: 1823, streak_days: 2, bundle: { points: 623, capped: false, factors: {} }, completion: null, job_summary: null,
    new_badges: ["brain_wake"], bond: null }, "j1");
  assert.equal(p.bundlesSolved, 10);
  assert.ok(p.badgeEarned("brain_wake"));
  assert.ok(!p.badgeEarned("shop_bokchi"));
  await p.buy("shop_bokchi");
  assert.ok(p.badgeEarned("shop_bokchi"));
});
