// node --test frontend_v2/tests/*.test.js   — 보상 계산(reward.js)과 진행 저장(progress.js)
const test = require("node:test");
const assert = require("node:assert/strict");
const R = require("../js/reward.js");
const { createProgress, addDays } = require("../js/progress.js");

const near = (a, b, eps = 0.005) => assert.ok(Math.abs(a - b) < eps, `${a} ≈ ${b}`);

function memStore() {
  const m = new Map();
  return { get: (k, d) => (m.has(k) ? JSON.parse(m.get(k)) : d), set: (k, v) => m.set(k, JSON.stringify(v)), del: (k) => m.delete(k) };
}
function clock(start = "2026-11-24") {
  let cur = start;
  const p = { now: () => { const [y, m, d] = cur.split("-").map(Number); return new Date(y, m - 1, d, 12); } };
  p.go = (n) => { cur = addDays(cur, n); };
  return p;
}

test("계획서의 목표값: 스트릭 14일 ≈ 1.19, 수렴 1.2 / 질문 1·2번 감점 없음, 7번 0.09", () => {
  near(R.streakCoef(14), 1.19);
  near(R.streakCoef(1000), 1.2);
  assert.equal(R.streakCoef(0), 1);
  assert.equal(R.attemptCoef(1), 1);
  assert.equal(R.attemptCoef(2), 1);
  near(1 - R.attemptCoef(7), 0.09);
  near(1 - R.attemptCoef(1000), 0.1);
  assert.ok(R.attemptCoef(3) < 1 && R.attemptCoef(4) < R.attemptCoef(3));
});

test("번들 보상 = 기본 × 목표 × 개념 × 스트릭 × 질문", () => {
  const r = R.bundleReward({ goal: "explain", concept: { kind: "todo" }, streakDays: 0, tryNo: 1 });
  assert.equal(r.points, 600);                                   // 500 × 1.2 × 1.0
  assert.equal(R.bundleReward({ goal: "flow", concept: { kind: "theory" }, streakDays: 0, tryNo: 1 }).points, 300);   // 500 × 1.0 × 0.6
  assert.equal(R.kindClass({ kind: "done", role: "task" }), "todo");
  assert.equal(R.kindClass({ kind: "question" }), "todo");
  assert.equal(R.kindClass({ kind: "done", role: "prereq" }), "prereq");
  assert.equal(R.completionBonus([600, 300, 100]), 400);
  assert.equal(R.reportBonus(600), 120);
});

test("같은 개념은 한 번만, 완주 보너스는 과제당 한 번", () => {
  const c = clock();
  const p = createProgress(memStore(), { now: c.now });
  const base = { job: "j1", goal: "explain", tryNo: 1, conceptIds: ["a", "b"] };
  const a = p.grantBundle({ ...base, cid: "a", concept: { kind: "todo" } });
  assert.ok(a.points > 600 && !a.completion);                    // 오늘 출석 → 스트릭 1일 (×1.04)
  assert.equal(p.grantBundle({ ...base, cid: "a", concept: { kind: "todo" } }), null);
  const b = p.grantBundle({ ...base, cid: "b", concept: { kind: "theory" } });
  assert.equal(b.completion.points, Math.round((a.points + b.points) * 0.4));
  assert.equal(p.points, a.points + b.points + b.completion.points);
});

test("하루 번들 상한을 넘으면 0점으로 기록", () => {
  const p = createProgress(memStore(), { now: clock().now, cfg: { ...R.CONFIG, dailyBundleCap: 2 } });
  const g = (cid) => p.grantBundle({ job: "j", cid, goal: "flow", concept: {}, tryNo: 1, conceptIds: [] });
  assert.ok(g("1").points > 0 && g("2").points > 0);
  const third = g("3");
  assert.equal(third.points, 0);
  assert.equal(third.capped, true);
});

test("스트릭과 정지권", () => {
  const c = clock("2026-11-01");
  const p = createProgress(memStore(), { now: c.now });
  for (let i = 0; i < 3; i++) { p.markActive(); c.go(1); }       // 11/1~11/3 출석
  assert.equal(p.streak(), 3);                                    // 11/4 아직 안 함 → 어제까지 3
  c.go(1);                                                        // 11/5: 11/4를 빼먹음
  assert.deepEqual(p.settle(), []);                               // 정지권 없음 → 끊김
  assert.equal(p.streak(), 0);

  const q = createProgress(memStore(), { now: c.now });
  q._replace({ points: 5000 });
  assert.equal(q.buy("freeze").ok, true);
  assert.equal(q.buy("freeze").ok, true);
  assert.equal(q.buy("freeze").ok, false);                        // 최대 2개
  q.markActive(); c.go(1); q.markActive(); c.go(2);               // 이틀 출석, 하루 빠지고 오늘
  assert.equal(q.settle().length, 1);
  assert.equal(q.freezes, 1);
  // 친밀도 부스터: 3회짜리, 남아 있으면 더 못 삼, 쓰면 1회씩 줄어듦
  q._state().points += 5000;
  assert.equal(q.buy("booster").ok, true);
  assert.equal(q.boosts, 3);
  assert.equal(q.buy("booster").ok, false);
  assert.equal(q.useBoost(), true);
  assert.equal(q.useBoost(), true);
  assert.equal(q.useBoost(), true);
  assert.equal(q.useBoost(), false);
  assert.equal(q.buy("booster").ok, true);
  assert.equal(q.streak(), 2);                                    // 메운 날은 이어 주되 세지 않음
  q.markActive();
  assert.equal(q.streak(), 3);
});

test("상점: 포인트 부족, 액세서리 중복 구매, 장착", () => {
  const p = createProgress(memStore(), { now: clock().now });
  assert.equal(p.buy("cap").ok, false);
  p._replace({ points: 2500 });
  assert.equal(p.buy("cap").ok, true);
  assert.equal(p.buy("cap").ok, false);
  assert.equal(p.points, 500);
  assert.equal(p.equip("cap"), true);
  assert.deepEqual(p.equipped, { cap: true });
  assert.equal(p.equip("nothing"), false);
  assert.equal(p.equip("ribbon"), false);                          // 안 산 것은 못 입음
  // 메이트 전용: 오티 학사모와 포포 리본은 둘 다 머리지만 메이트가 달라 함께 입고 있음
  p._replace({ points: 5000, inventory: { cap: true, ribbon: true, propeller: true }, equipped: { cap: true } });
  p.equip("ribbon");
  assert.deepEqual(p.equipped, { cap: true, ribbon: true });
  p.equip("cap", false);
  assert.deepEqual(p.equipped, { ribbon: true });
});

test("예전 착용 형식 {자리: 상품} 은 {상품: true} 로 읽음", () => {
  const st = memStore();
  st.set("otp.progress", { points: 0, inventory: { cap: true }, equipped: { head: "cap" } });
  const p = createProgress(st, { now: clock().now });
  assert.deepEqual(p.equipped, { cap: true });
});

test("잔디: 15주 × 7일, 오늘 뒤는 future", () => {
  const p = createProgress(memStore(), { now: clock("2026-11-24").now });
  p.markActive();
  const g = p.grass(15);
  assert.equal(g.length, 15);
  assert.ok(g.every((col) => col.length === 7));
  const cells = g.flat();
  assert.equal(cells.find((x) => x.day === "2026-11-24").level, 1);
  assert.ok(cells.filter((x) => x.future).every((x) => x.day > "2026-11-24"));
});

test("프로필 이미지: 사야 쓸 수 있고, null이면 기본", () => {
  const p = createProgress(memStore(), { now: clock().now });
  assert.equal(p.setAvatar("avatar_bokchi"), false);
  p._replace({ points: 1500 });
  assert.equal(p.buy("avatar_bokchi").ok, true);
  assert.equal(p.buy("avatar_bokchi").ok, false);                 // 이미 가짐
  assert.equal(p.setAvatar("avatar_bokchi"), true);
  assert.equal(p.avatar, "avatar_bokchi");
  assert.equal(p.setAvatar("freeze"), false);                     // 프로필 이미지가 아님
  p.setAvatar(null);
  assert.equal(p.avatar, null);
});
