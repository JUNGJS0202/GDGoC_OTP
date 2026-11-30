/*
 * 학습 진행 · 보상 — 포인트, 출석(잔디 · 스트릭), 스트릭 정지권, 친밀도, 상점 구매 · 장착, 뱃지.
 *
 * 기록은 서버에 있다 (backend/app/progress.py · shop.py, 계정별). 브라우저의 window.Progress는 그 기록을 들고 있는 창구다.
 *   읽기     Progress.reload() = GET /api/progress + GET /api/shop. 화면은 points · streak() · grass() … 를 동기로 읽는다
 *            (app.js가 로그인할 때 부르고, 화면을 그리기 전에 Progress.ready()를 기다린다)
 *   보상     설명 · 추가 답변 응답의 reward를 Progress.apply(reward, jobId)로 반영한다. 출석 · 개념 보상 · 하루 상한 ·
 *            완주 보너스 · 친밀도 · 부스터 · 뱃지는 서버가 정한다 (화면은 계산하지 않음)
 *   상점     buy · equip · setAvatar는 서버 API를 부르는 async 함수 → {ok, reason}
 *   정지권   서버가 GET /api/progress · 설명 제출 때 빈 날을 메운다. 이번에 메운 날은 reload()가 돌려준다 (app.js 토스트)
 *
 * createProgress(store, opts)는 같은 규칙을 브라우저 저장으로 돌리는 엔진이다. 가짜 서버(mock.js, ?mock=1)와 node 테스트가 쓴다.
 * 계산식은 reward.js (서버 reward.py와 같은 식 · 같은 값).
 */
(function (root) {
  const R = typeof module === "object" && module.exports ? require("./reward.js") : root.Reward;

  const ATTENDANCE = "explain";   // "explain" | "open"
  const pad = (n) => String(n).padStart(2, "0");
  const dayOf = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const parseDay = (s) => { const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };
  const addDays = (s, n) => { const d = parseDay(s); d.setDate(d.getDate() + n); return dayOf(d); };

  // ── 출석 기록 계산: days = {날짜: {active, frozen, passed}}. 가짜 서버 엔진과 서버 기록(브라우저) 둘 다 쓴다.
  //    규칙은 backend/app/progress.py streak · best와 같다 ──
  /** 연속 출석 일수 (오늘 포함, 정지권으로 메운 날은 이어 주되 세지 않음) */
  function streakOf(days, at) {
    let d = days[at] && days[at].active ? at : addDays(at, -1);
    let n = 0;
    for (let i = 0; i < 3650; i++) {
      const x = days[d];
      if (x && x.active) n++;
      else if (!(x && x.frozen)) break;
      d = addDays(d, -1);
    }
    return n;
  }

  /** 잔디: 오늘을 마지막 칸으로 weeks주 (일요일 시작 열). 칸 = {day, level 0~4, active, frozen, passed, future} */
  function grassOf(days, t, weeks = 15) {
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
        const x = days[k] || {};
        const level = x.active ? Math.min(4, 1 + Math.ceil((x.passed || 0) / 2)) : 0;
        col.push({ day: k, level, active: !!x.active, frozen: !!x.frozen, passed: x.passed || 0, future: k > t });
      }
      cols.push(col);
    }
    return cols;
  }

  /** 연속 기록 중 가장 길었던 것 (정지권으로 메운 날은 이어 주되 세지 않음) */
  function bestOf(days) {
    const ks = Object.keys(days).filter((k) => days[k].active || days[k].frozen).sort();
    let max = 0, run = 0, prev = null;
    for (const k of ks) {
      run = prev && addDays(prev, 1) === k ? run : 0;
      if (days[k].active) run++;
      max = Math.max(max, run);
      prev = k;
    }
    return max;
  }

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
    // 크리스마스 액세서리
    santa_hat: { id: "santa_hat", kind: "accessory", mate: "oti", slot: "head", name: "산타 모자", price: 2000, desc: "새싹도 크리스마스를 기다리는 중!" },
    winter_earmuffs: { id: "winter_earmuffs", kind: "accessory", mate: "silpi", slot: "head", name: "겨울 귀마개", price: 2500, desc: "말랑한 실피의 포근한 겨울나기." },
    winter_scarf: { id: "winter_scarf", kind: "accessory", mate: "popo", slot: "neck", name: "겨울 목도리", price: 2000, desc: "추워서 두른 거야. 귀여우려고 한 거 아니거든." },
    reindeer_band: { id: "reindeer_band", kind: "accessory", mate: "bokchi", slot: "head", name: "루돌프 머리띠", price: 2500, desc: "루돌프도 공부할 땐 안경이 필수!" },
    // 개성 액세서리
    sprout_beanie: { id: "sprout_beanie", kind: "accessory", mate: "oti", slot: "head", name: "새싹 니트 비니", price: 2000, desc: "오늘도 쑥쑥 자라는 공부 새싹." },
    flower_headband: { id: "flower_headband", kind: "accessory", mate: "silpi", slot: "head", name: "꽃 니트 머리띠", price: 2500, desc: "말랑말랑, 오늘은 꽃까지 피었어요." },
    bandage: { id: "bandage", kind: "accessory", mate: "popo", slot: "face", name: "반창고 밴드", price: 2000, desc: "이 정도는 아무렇지도 않거든." },
    fish_pin: { id: "fish_pin", kind: "accessory", mate: "bokchi", slot: "head", name: "물고기 머리핀", price: 2500, desc: "복치가 직접 고른 물고기 장식." },
    // 프로필 이미지 (오른쪽 위 내 아바타). 그림은 img/avatars/<메이트>.svg (tests/avatars.js로 만듦)
    avatar_oti: { id: "avatar_oti", kind: "avatar", mate: "oti", name: "오티 프로필", price: 1000, img: "img/avatars/oti.svg", desc: "열정 넘치는 새싹" },
    avatar_silpi: { id: "avatar_silpi", kind: "avatar", mate: "silpi", name: "실피 프로필", price: 1000, img: "img/avatars/silpi.svg", desc: "포근한 말랑함" },
    avatar_popo: { id: "avatar_popo", kind: "avatar", mate: "popo", name: "포포 프로필", price: 1000, img: "img/avatars/popo.svg", desc: "외강내유" },
    avatar_bokchi: { id: "avatar_bokchi", kind: "avatar", mate: "bokchi", name: "복치 프로필", price: 1000, img: "img/avatars/bokchi.svg", desc: "생긴 것과 달리 친절함" },
    // 상점 뱃지 (2026-11-27): 사면 뱃지 모음에 영구로. 그림은 js/badge-art-extra.js (이름 · 설명도 거기와 같음)
    shop_oti: { id: "shop_oti", kind: "badge", name: "후원자 · 선글라스", price: 5000, desc: "포인트 부자가 됐어요. 오늘은 제가 쏠게요!" },
    shop_oti_crossed: { id: "shop_oti_crossed", kind: "badge", name: "후원자 · 팔짱", price: 5000, desc: "포인트 부자가 됐어요. 오늘은 제가 쏠게요!" },
    shop_bokchi: { id: "shop_bokchi", kind: "badge", name: "상점의 전설", price: 8000, desc: "이 뱃지가 전설적일 만한 이유를 잘 모르겠어요." },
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
    const streak = (at = today()) => streakOf(state.days, at);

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
      if ((it.kind === "accessory" || it.kind === "avatar" || it.kind === "badge") && state.inventory[id]) return { ok: false, reason: "이미 가지고 있어요." };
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

    /** 잔디: 오늘을 마지막 칸으로 weeks주 (streak 위의 grassOf) */
    const grass = (weeks = 15) => grassOf(state.days, today(), weeks);

    /** 연속 기록 중 가장 길었던 것 */
    const best = () => bestOf(state.days);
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

  /**
   * 서버 기록 창구 (브라우저의 window.Progress). api = { progress(), shop: { get, buy, equip, avatar } }.
   * 화면이 쓰는 이름(points · streak() · grass() · inventory …)은 엔진과 같게 두었다.
   */
  function createClient(api) {
    const EMPTY = { balance: 0, freezes: 0, freeze_max: 2, boosts: 0, bond: 0, avatar: null, owned: [], equipped: [],
      today: dayOf(new Date()), streak: { current: 0, best: 0 }, days: [], badges: [], bundles_solved: 0, frozen_now: [], today_counts: {} };
    let snap = EMPTY;
    let days = {};            // {날짜: {active, frozen, passed}}
    let earned = {};          // 뱃지 id → 받은 시각
    let shop = {};            // 상품 id → 서버 상태 {price, count, equipped, can_buy, reason}
    let summaries = {};       // 과제 id → {bundles, count, completion} (완주 축하 카드)
    let loading = Promise.resolve([]);

    function setProgress(p) {
      snap = { ...EMPTY, ...p };
      days = {};
      for (const d of snap.days) days[d.day] = { active: d.status === "active", frozen: d.status === "frozen", passed: d.passed || 0 };
      earned = {};
      for (const b of snap.badges) if (b.earned_at != null) earned[b.id] = b.earned_at;
    }
    function setShop(st) {
      shop = Object.fromEntries(st.items.map((it) => [it.id, it]));
      Object.assign(snap, { balance: st.balance, freezes: st.freezes, boosts: st.boosts, avatar: st.avatar,
        owned: st.items.filter((it) => it.kind !== "consumable" && it.count > 0).map((it) => it.id),
        equipped: st.items.filter((it) => it.equipped).map((it) => it.id) });
    }
    const today = () => snap.today;
    const day = (d) => (days[d] = days[d] || { active: false, frozen: false, passed: 0 });
    /** 서버 오류를 화면 결과로: {ok:false, reason} */
    async function call(fn) {
      try { setShop(await fn()); return { ok: true }; } catch (e) { return { ok: false, reason: e.message, code: e.code }; }
    }

    return {
      ITEMS, ATTENDANCE: "explain",
      /** 로그인 · 사용자가 바뀔 때. → 이번 조회에서 정지권으로 메운 날들 */
      reload(signedIn = true) {
        if (!signedIn) { setProgress(EMPTY); shop = {}; summaries = {}; loading = Promise.resolve([]); return loading; }
        loading = Promise.all([api.progress(), api.shop.get()]).then(([p, st]) => { setProgress(p); setShop(st); return snap.frozen_now; });
        return loading;
      },
      /** 화면을 그리기 전에 기다린다 (실패해도 빈 기록으로 그린다) */
      ready: () => loading.catch(() => []),
      /** 상점 화면: 살 수 있는지 · 가격을 새로 */
      loadShop: () => call(() => api.shop.get()),
      today,
      /** 서버가 출석을 기록한 뒤 화면 쪽 기록만 맞춘다 (apply가 부른다) */
      markActive() { const d = day(today()); d.active = true; d.frozen = false; },
      streak: (at = today()) => streakOf(days, at),
      best: () => Math.max(snap.streak.best, bestOf(days)),
      grass: (weeks = 15) => grassOf(days, today(), weeks),
      dayInfo: (d) => ({ active: false, frozen: false, passed: 0, ...(days[d] || {}) }),
      settle: () => [],
      /**
       * 설명 · 추가 답변 응답의 reward 반영 → 개념 보상을 받았으면 {points, factors, capped, streakDays, completion, bond, jobSummary}, 아니면 null
       * (null = 통과 못 함 · 이미 받은 개념 · 서버가 보상 처리에 실패해 reward가 null)
       */
      apply(r, jobId) {
        if (!r) return null;
        this.markActive();
        snap.balance = r.balance;
        if (r.bond) { snap.bond = r.bond.to; snap.boosts = r.bond.boosts_left; }
        for (const id of r.new_badges || []) earned[id] = Date.now() / 1000;
        if (!r.bundle) return null;
        day(today()).passed += 1;
        snap.bundles_solved += 1;
        if (jobId && r.job_summary) summaries[jobId] = r.job_summary;
        return { points: r.bundle.points, factors: r.bundle.factors, capped: r.bundle.capped, streakDays: r.streak_days,
          completion: r.completion, bond: r.bond, jobSummary: r.job_summary };
      },
      jobSummary: (jobId) => summaries[jobId] || { bundles: 0, count: 0, completion: 0 },
      badgeEarned: (id) => earned[id] != null,
      price: (id) => (shop[id] ? shop[id].price : ITEMS[id].price),
      async buy(id) {
        const r = await call(() => api.shop.buy(id));
        if (r.ok && ITEMS[id] && ITEMS[id].kind === "badge") earned[id] = Date.now() / 1000;   // 상점 뱃지는 사면 바로 모음에
        return r;
      },
      equip: (id, on = true) => call(() => api.shop.equip(id, on)),
      setAvatar: (id) => call(() => api.shop.avatar(id || null)),
      get points() { return snap.balance; },
      get freezes() { return snap.freezes; },
      get boosts() { return snap.boosts || 0; },
      get bond() { return snap.bond || 0; },
      /** 처음 통과한 개념 수 (번들 해결 뱃지 진행) */
      get bundlesSolved() { return snap.bundles_solved || 0; },
      get avatar() { return snap.avatar; },
      get inventory() { return Object.fromEntries(snap.owned.map((id) => [id, true])); },
      get equipped() { return Object.fromEntries(snap.equipped.map((id) => [id, true])); },
      activeDays: () => Object.keys(days).filter((k) => days[k].active).length,
    };
  }

  if (typeof module === "object" && module.exports) {
    module.exports = { createProgress, createClient, seedDemo, dayOf, addDays, streakOf, bestOf, grassOf, ITEMS };
  } else {
    root.ProgressEngine = { createProgress, seedDemo, addDays };   // 가짜 서버(mock.js)가 쓴다
    const p = createClient({
      progress: () => root.API.progress(),
      shop: root.API.shop,
    });
    /** 미리보기(가짜 서버) 전용: 이 사용자의 보상 · 출석 · 상점 · 친밀도 · 뱃지 기록을 지우고 처음 예시 기록으로 */
    p.resetMock = function () {
      if (!(root.API && root.API.MOCK)) return false;
      ["otp.mock.progress", "otp.mock.bond", "otp.mock.badges", "otp.notice.off", "otp.seen"].forEach((k) => root.UI.store.del(k));   // 알림 예시도 다시 보이게
      return true;
    };
    root.Progress = p;
  }
})(typeof window !== "undefined" ? window : globalThis);
