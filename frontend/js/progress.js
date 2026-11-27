/*
 * 학습 진행·보상 저장 — 포인트, 보상 기록, 출석(잔디·스트릭), 스트릭 정지권, 상점 구매·장착, 고른 학습 메이트.
 *
 * 지금은 브라우저(localStorage, js/ui.js store → 로그인 사용자별로 따로)에 둔다. 서버 API(포인트·구매 테이블)가 생기면
 * 이 파일의 load/save만 바꾸면 되도록 상태를 한 덩어리(state)로 다룬다. 계산식은 reward.js.
 * 로그인 사용자가 바뀌면 app.js가 Progress.reload()를 부른다.
 *
 *   출석     ATTENDANCE = "explain": 그날 설명을 한 번이라도 제출하면 출석 / "open": 앱을 연 날 (js/streak.js touch).
 *            잔디 진하기는 그날 통과한 번들 수. 스트릭(streak.js)도 이 기록을 쓴다.
 *   스트릭   오늘(출석했으면)부터 거꾸로 이어진 출석 일수. 정지권으로 메운 날은 끊기지 않지만 일수에 더하지 않는다.
 *   정지권   앱을 열 때(settle) 마지막 출석일과 어제 사이의 빈 날을 하나씩 메운다. 모자라면 스트릭이 끊긴다.
 *   보상     같은 과제·개념은 한 번만. 하루 번들 상한(CONFIG.dailyBundleCap)을 넘으면 0점으로 기록.
 *
 * 브라우저: window.Progress (가짜 서버 모드는 키를 따로 써서 실제 기록과 섞이지 않음). node 테스트: createProgress(store, opts).
 */
(function (root) {
  const R = typeof module === "object" && module.exports ? require("./reward.js") : root.Reward;

  const ATTENDANCE = "explain";   // "explain" | "open"
  const pad = (n) => String(n).padStart(2, "0");
  const dayOf = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const parseDay = (s) => { const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };
  const addDays = (s, n) => { const d = parseDay(s); d.setDate(d.getDate() + n); return dayOf(d); };

  const ITEMS = {
    // 스트릭 정지권: 하루 빠져도 스트릭이 이어진다. 최대 보유 2개
    freeze: { id: "freeze", kind: "consumable", name: "스트릭 정지권", price: 1500, max: 2, desc: "하루 쉬어도 연속 출석이 이어져요. 최대 2개." },
    // 친밀도 부스터: 사면 다음 개념 통과 3번 동안 친밀도가 2배(+3 → +6). 남은 횟수가 있으면 더 못 삼
    booster: { id: "booster", kind: "consumable", name: "친밀도 부스터", price: 1200, charges: 3, desc: "다음 개념 통과 3번 동안 친밀도가 2배로 올라요." },
    // 메이트 전용 액세서리 (2026-11-26): 그 메이트에게만 입혀진다. 그림은 pet.js ACCESSORIES
    cap: { id: "cap", kind: "accessory", mate: "oti", slot: "head", name: "학사모", price: 2000, desc: "열정 넘치는 새싹의 졸업 예약." },
    pixel_shades: { id: "pixel_shades", kind: "accessory", mate: "silpi", slot: "face", name: "8비트 선글라스", price: 2500, desc: "말랑하지만 오늘은 좀 멋있게." },
    propeller: { id: "propeller", kind: "accessory", mate: "bokchi", slot: "head", name: "프로펠러 모자", price: 2500, desc: "생각할수록 빨리 도는 너드 모자." },
    ribbon: { id: "ribbon", kind: "accessory", mate: "popo", slot: "head", name: "하트 리본 핀", price: 2000, desc: "…딱히 좋아서 하는 거 아니거든." },
    // 프로필 이미지 (오른쪽 위 내 아바타). 그림은 img/avatars/<메이트>.svg (tests/avatars.js로 만듦)
    avatar_oti: { id: "avatar_oti", kind: "avatar", mate: "oti", name: "오티 프로필", price: 1000, img: "img/avatars/oti.svg", desc: "열정 넘치는 새싹" },
    avatar_silpi: { id: "avatar_silpi", kind: "avatar", mate: "silpi", name: "실피 프로필", price: 1000, img: "img/avatars/silpi.svg", desc: "포근한 말랑함" },
    avatar_popo: { id: "avatar_popo", kind: "avatar", mate: "popo", name: "포포 프로필", price: 1000, img: "img/avatars/popo.svg", desc: "외강내유" },
    avatar_bokchi: { id: "avatar_bokchi", kind: "avatar", mate: "bokchi", name: "복치 프로필", price: 1000, img: "img/avatars/bokchi.svg", desc: "생긴 것과 달리 친절함" },
  };

  function empty() {
    return { v: 1, points: 0, ledger: [], rewarded: {}, completed: {}, days: {}, freezes: 0, boosts: 0, inventory: {}, equipped: {}, mate: null, avatar: null };
  }

  function createProgress(store, { key = "otp.progress", cfg = R.CONFIG, now = () => new Date() } = {}) {
    let state;
    function load() { state = Object.assign(empty(), store.get(key, null) || {}); }
    load();
    // 예전 형식 {자리: 상품} → {상품: true}
    if (Object.values(state.equipped).some((v) => typeof v === "string")) {
      state.equipped = Object.fromEntries(Object.values(state.equipped).filter((v) => typeof v === "string").map((v) => [v, true]));
    }
    const save = () => store.set(key, state);
    const today = () => dayOf(now());
    const day = (d) => (state.days[d] = state.days[d] || { active: false, passed: 0, frozen: false, bundles: 0, reports: 0 });
    const log = (e) => { state.ledger.push({ t: Date.now(), day: today(), ...e }); state.ledger = state.ledger.slice(-500); };

    /** 오늘 출석 (설명 제출) */
    function markActive() {
      const d = day(today());
      if (!d.active) { d.active = true; d.frozen = false; save(); }
    }

    /** 연속 출석 일수 (오늘 포함, 정지권으로 메운 날은 이어 주되 세지 않음) */
    function streak(at = today()) {
      let d = state.days[at] && state.days[at].active ? at : addDays(at, -1);
      let n = 0;
      for (let i = 0; i < 3650; i++) {
        const x = state.days[d];
        if (x && x.active) n++;
        else if (!(x && x.frozen)) break;
        d = addDays(d, -1);
      }
      return n;
    }

    /** 앱을 열 때: 마지막 출석일과 어제 사이의 빈 날을 정지권으로 메운다. → 메운 날 목록 */
    function settle() {
      const t = today();
      const actives = Object.keys(state.days).filter((k) => state.days[k].active && k < t).sort();
      if (!actives.length) return [];
      const used = [];
      for (let d = addDays(actives[actives.length - 1], 1); d < t; d = addDays(d, 1)) {
        const x = day(d);
        if (x.active || x.frozen) continue;
        if (state.freezes <= 0) break;   // 정지권이 모자라면 여기서 스트릭이 끊긴다 (이후 날은 메우지 않음)
        state.freezes--;
        x.frozen = true;
        used.push(d);
        log({ type: "freeze_used", points: 0, note: d });
      }
      if (used.length) save();
      return used;
    }

    /**
     * 개념 통과 보상.
     * @param {{job:string, cid:string, goal:string, concept:{kind,role}, tryNo:number, conceptIds:string[]}} p
     * @returns {null | {points, factors, capped, streakDays, completion:null|{points}}}  이미 받은 개념이면 null
     */
    function grantBundle(p) {
      const k = p.job + "/" + p.cid;
      if (k in state.rewarded) return null;
      markActive();
      const d = day(today());
      const streakDays = streak();
      const r = R.bundleReward({ goal: p.goal, concept: p.concept, streakDays, tryNo: p.tryNo }, cfg);
      const capped = d.bundles >= cfg.dailyBundleCap;
      const pts = capped ? 0 : r.points;
      state.rewarded[k] = pts;
      d.bundles += 1;
      d.passed += 1;
      state.points += pts;
      log({ type: "bundle", job: p.job, cid: p.cid, points: pts, factors: r.factors, capped });
      let completion = null;
      const ids = p.conceptIds || [];
      if (ids.length && !state.completed[p.job] && ids.every((c) => (p.job + "/" + c) in state.rewarded)) {
        const bonus = R.completionBonus(ids.map((c) => state.rewarded[p.job + "/" + c]), cfg);
        state.completed[p.job] = true;
        state.points += bonus;
        log({ type: "completion", job: p.job, points: bonus });
        completion = { points: bonus };
      }
      save();
      return { points: pts, factors: r.factors, capped, streakDays, completion };
    }

    /** 오류 신고 보너스 (신고가 확인됐을 때 부른다 — 지금 화면에는 신고 기능이 없어 아직 안 쓰임) */
    function grantReport({ job, cid }) {
      const d = day(today());
      if (d.reports >= cfg.dailyReportCap) return { points: 0, capped: true };
      const base = state.rewarded[job + "/" + cid] || R.bundleReward({ goal: "explain", concept: {}, streakDays: 0, tryNo: 1 }, cfg).points;
      const pts = R.reportBonus(base, cfg);
      d.reports += 1;
      state.points += pts;
      log({ type: "report", job, cid, points: pts });
      save();
      return { points: pts, capped: false };
    }

    /** 상점 구매 → {ok, reason} */
    function buy(id) {
      const it = ITEMS[id];
      if (!it) return { ok: false, reason: "없는 상품이에요." };
      if (id === "freeze" && state.freezes >= it.max) return { ok: false, reason: `최대 ${it.max}개까지 가질 수 있어요.` };
      if (id === "booster" && state.boosts > 0) return { ok: false, reason: `아직 부스터가 ${state.boosts}회 남았어요.` };
      if ((it.kind === "accessory" || it.kind === "avatar") && state.inventory[id]) return { ok: false, reason: "이미 가지고 있어요." };
      if (state.points < it.price) return { ok: false, reason: `포인트가 ${(it.price - state.points).toLocaleString()}P 모자라요.` };
      state.points -= it.price;
      if (id === "freeze") state.freezes += 1;
      else if (id === "booster") state.boosts += it.charges;
      else state.inventory[id] = true;
      log({ type: "purchase", item: id, points: -it.price });
      save();
      return { ok: true };
    }

    /** 액세서리 착용/벗기. 착용은 상품별로 기억한다(메이트 전용이라 메이트마다 따로 입고 있음).
     *  같은 메이트의 같은 자리에 다른 상품을 입으면 그것은 벗긴다 */
    function equip(id, on = true) {
      const it = ITEMS[id];
      if (!it || it.kind !== "accessory" || (on && !state.inventory[id])) return false;
      if (on) {
        for (const k of Object.keys(state.equipped)) {
          const o = ITEMS[k];
          if (o && o.slot === it.slot && o.mate === it.mate) delete state.equipped[k];
        }
        state.equipped[id] = true;
      } else delete state.equipped[id];
      save();
      return true;
    }

    /** 잔디: 오늘을 마지막 칸으로 weeks주 (일요일 시작 열). 칸 = {day, level 0~4, active, frozen, passed, future} */
    function grass(weeks = 15) {
      const t = today();
      const end = parseDay(t);
      const start = new Date(end);
      start.setDate(start.getDate() - end.getDay() - (weeks - 1) * 7);
      const cols = [];
      for (let w = 0; w < weeks; w++) {
        const col = [];
        for (let i = 0; i < 7; i++) {
          const dt = new Date(start);
          dt.setDate(start.getDate() + w * 7 + i);
          const k = dayOf(dt);
          const x = state.days[k] || {};
          const level = x.active ? Math.min(4, 1 + Math.ceil((x.passed || 0) / 2)) : 0;
          col.push({ day: k, level, active: !!x.active, frozen: !!x.frozen, passed: x.passed || 0, future: k > t });
        }
        cols.push(col);
      }
      return cols;
    }

    /** 연속 기록 중 가장 길었던 것 (정지권으로 메운 날은 이어 주되 세지 않음) */
    function best() {
      const ks = Object.keys(state.days).filter((k) => state.days[k].active || state.days[k].frozen).sort();
      let max = 0, run = 0, prev = null;
      for (const k of ks) {
        run = prev && addDays(prev, 1) === k ? run : 0;
        if (state.days[k].active) run++;
        max = Math.max(max, run);
        prev = k;
      }
      return max;
    }
    /** 과제 하나에서 얻은 것: {bundles: 번들 보상 합, count: 보상 받은 개념 수, completion: 완주 보너스(없으면 0)} — 완주 축하 카드용 */
    function jobSummary(job) {
      const es = state.ledger.filter((e) => e.job === job);
      return {
        bundles: es.filter((e) => e.type === "bundle").reduce((a, e) => a + (e.points || 0), 0),
        count: Object.keys(state.rewarded).filter((k) => k.startsWith(job + "/")).length,
        completion: es.filter((e) => e.type === "completion").reduce((a, e) => a + (e.points || 0), 0),
      };
    }
    /** 친밀도 부스터 한 번 쓰기 (개념을 처음 통과했을 때 learn.js가 부른다) → 썼으면 true */
    function useBoost() {
      if (!(state.boosts > 0)) return false;
      state.boosts -= 1;
      log({ type: "boost_used", points: 0 });
      save();
      return true;
    }
    /** 날짜 하나의 기록 {active, frozen, passed} */
    const dayInfo = (d) => ({ active: false, frozen: false, passed: 0, ...(state.days[d] || {}) });

    /** 프로필 이미지 사용 (가진 것만, null이면 기본 "나") */
    function setAvatar(id) {
      if (id && (!ITEMS[id] || ITEMS[id].kind !== "avatar" || !state.inventory[id])) return false;
      state.avatar = id || null;
      save();
      return true;
    }

    return {
      ITEMS, ATTENDANCE, today, markActive, streak, best, dayInfo, jobSummary, settle, grantBundle, grantReport, buy, equip, grass, setAvatar, useBoost,
      /** 로그인 사용자가 바뀐 뒤 (store 범위가 바뀜) 그 사용자의 기록을 다시 읽는다 */
      reload() { load(); return this; },
      get avatar() { return state.avatar; },
      get points() { return state.points; },
      get freezes() { return state.freezes; },
      get boosts() { return state.boosts || 0; },
      get inventory() { return { ...state.inventory }; },
      get equipped() { return { ...state.equipped }; },
      get ledger() { return state.ledger.slice(); },
      activeDays: () => Object.keys(state.days).filter((k) => state.days[k].active).length,
      _state: () => state,
      _replace(s) { state = Object.assign(empty(), s); save(); },
    };
  }

  /** 가짜 서버 모드의 예시 기록 (처음 한 번): 지난 두 달 남짓 드문드문 출석, 포인트, 정지권 1개 */
  function seedDemo(p) {
    const s = empty();
    const t = p.today();
    for (let i = 1; i <= 75; i++) {
      const d = addDays(t, -i);
      const on = i <= 6 || (i % 3 !== 0 && i % 7 !== 2);   // 최근 6일 연속 + 그 전은 드문드문
      if (on) s.days[d] = { active: true, passed: (i * 7) % 5, frozen: false, bundles: (i * 7) % 5, reports: 0 };
    }
    s.points = 3400;
    s.freezes = 1;
    s.ledger.push({ t: Date.now(), day: t, type: "seed", points: 3400, note: "미리보기 예시 기록" });
    p._replace(s);
  }

  if (typeof module === "object" && module.exports) {
    module.exports = { createProgress, seedDemo, dayOf, addDays };
  } else {
    // 가짜 서버 모드는 실제 기록과 다른 키에, 처음 한 번 예시 기록(포인트·출석)을 넣는다
    const mock = root.API && root.API.MOCK;
    const store = root.UI.store;
    const KEY = mock ? "otp.mock.progress" : "otp.progress";
    const p = createProgress(store, { key: KEY });
    const reload = p.reload;
    p.reload = function () { reload.call(p); if (mock && !store.get(KEY, null)) seedDemo(p); return p; };
    /** 미리보기(가짜 서버) 전용: 이 사용자의 보상 · 출석 · 상점 기록과 친밀도 · 통과 기록을 지우고 처음 예시 기록으로 */
    p.resetMock = function () {
      if (!mock) return false;
      ["otp.mock.progress", "otp.passed", "otp.bond", "otp.badges.seen"].forEach((k) => store.del(k));
      p.reload();
      return true;
    };
    root.Progress = p;
  }
})(typeof window !== "undefined" ? window : globalThis);
