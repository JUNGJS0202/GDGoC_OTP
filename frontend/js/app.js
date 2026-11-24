/*
 * 앱 틀 — 해시 라우터, 헤더(뒤로/메뉴), 탭바, 세션 시작.
 *
 *   #/                         home      홈 (현재 과제, 펫, 다음 설명)
 *   #/upload                   upload    과제 올리기
 *   #/jobs                     history   학습 기록 (내 과제 목록)
 *   #/job/:id                  job       생성 진행 · 개념 목록
 *   #/job/:id/c/:cid           learn     레슨 · 펫에게 설명하기 · 구현 점검
 *   #/job/:id/results          results   결과 · 복습
 *   #/me                       me        프로필 (펫, 세션, 서버 상태)
 *
 * 각 화면은 window.Views[name] = (root, params, ctx) => cleanup? 으로 등록한다 (js/views/*.js).
 * cleanup은 화면을 떠날 때 불린다 (폴링 멈추기 등).
 */
(function () {
  const { h, icon, store } = UI;
  window.Views = window.Views || {};

  const ROUTES = [
    [/^\/?$/, "home", "home"],
    [/^\/upload$/, "upload", "upload"],
    [/^\/jobs$/, "history", "history"],
    [/^\/job\/([\w-]+)$/, "job", "history"],
    [/^\/job\/([\w-]+)\/c\/([\w-]+)$/, "learn", "history"],
    [/^\/job\/([\w-]+)\/results$/, "results", "history"],
    [/^\/me$/, "me", "me"],
  ];

  const view = document.getElementById("view");
  const backBtn = document.getElementById("navBack");
  let cleanup = null;
  let ctx = null;

  function parse() {
    const path = location.hash.replace(/^#/, "").split("?")[0] || "/";
    for (const [re, name, tab] of ROUTES) {
      const m = path.match(re);
      if (m) return { name, tab, params: m.slice(1).map(decodeURIComponent), path };
    }
    return { name: "home", tab: "home", params: [], path: "/" };
  }

  /** soft=true: 같은 화면을 데이터만 새로 그림 (스크롤·등장 애니메이션 유지) */
  async function route(soft) {
    soft = soft === true;
    const r = parse();
    if (cleanup) { try { cleanup(); } catch { /* 무시 */ } cleanup = null; }
    closeMenu();

    // 탭바 · 헤더
    document.querySelectorAll(".tab").forEach((t) => {
      const on = t.dataset.tab === r.tab;
      t.classList.toggle("is-active", on);
      if (on) t.setAttribute("aria-current", "page");
      else t.removeAttribute("aria-current");
    });
    const isHome = r.name === "home";
    backBtn.replaceChildren(icon(isHome ? "menu" : "back", 22));
    backBtn.setAttribute("aria-label", isHome ? "메뉴" : "뒤로");
    document.body.dataset.view = r.name;

    const render = window.Views[r.name];
    if (!render) return;
    const target = soft ? h("div") : view;
    if (!soft) {
      view.replaceChildren();
      view.classList.remove("is-in");
      void view.offsetWidth;
      view.classList.add("is-in");
      window.scrollTo(0, 0);
    }
    try {
      cleanup = (await render(target, r.params, ctx)) || null;
      if (soft) {
        const y = window.scrollY;
        view.replaceChildren(...target.childNodes);
        window.scrollTo(0, y);
      }
    } catch (e) {
      if (soft) return; // 조용한 갱신 실패는 다음 갱신에 맡긴다
      UI.showError(e);
      view.replaceChildren(errorState(e));
    }
    if (!soft) API.event("screen_view", { payload: { screen: r.name }, job_id: r.params[0] || null, concept_id: r.params[1] || null });
  }

  function errorState(e) {
    return h("section.card.empty",
      h("div.empty__icon", icon("warn", 28)),
      h("h2", e && e.status === 404 ? "찾을 수 없어요" : "불러오지 못했어요"),
      h("p", e && e.message ? e.message : "잠시 뒤 다시 시도해 주세요."),
      h("div.row-btns",
        h("button.btn.btn--ghost", { onclick: () => route() }, icon("refresh", 18), "다시 시도"),
        h("a.btn.btn--primary", { href: "#/" }, "홈으로")));
  }

  // ── 뒤로 / 메뉴 ──
  window.addEventListener("hashchange", () => route());
  backBtn.addEventListener("click", () => {
    if (parse().name === "home") return toggleMenu();
    location.hash = upOf(parse());
  });
  // 뒤로 = 화면 계층의 한 단계 위 (학습·결과 → 과제 → 기록 → 홈). 브라우저 뒤로 가기는 그대로 동작
  function upOf(r) {
    if (r.name === "learn" || r.name === "results") return "#/job/" + encodeURIComponent(r.params[0]);
    if (r.name === "job") return "#/jobs";
    return "#/";
  }

  const menu = document.getElementById("menu");
  function toggleMenu() {
    const open = !menu.classList.contains("is-open");
    menu.classList.toggle("is-open", open);
    menu.setAttribute("aria-hidden", String(!open));
    backBtn.setAttribute("aria-expanded", String(open));
  }
  function closeMenu() {
    menu.classList.remove("is-open");
    menu.setAttribute("aria-hidden", "true");
    backBtn.setAttribute("aria-expanded", "false");
  }
  menu.addEventListener("click", (e) => { if (e.target === menu || e.target.closest("a")) closeMenu(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeMenu(); });

  // ── 알림 점: 만드는 중인 과제가 있으면 깜빡, 다 된 과제를 아직 안 봤으면 표시 ──
  const dot = document.getElementById("bellDot");
  function setBell(state) {
    dot.hidden = !state;
    dot.classList.toggle("is-pulse", state === "busy");
  }
  function markSeen(jobId) {
    const seen = new Set(store.get("otp.seen", []));
    seen.add(jobId);
    store.set("otp.seen", [...seen].slice(-100));
  }
  async function refreshBell() {
    try {
      const jobs = await API.jobs.list();
      const seen = new Set(store.get("otp.seen", []));
      if (jobs.some((j) => UI.PROCESSING.includes(j.status))) setBell("busy");
      else setBell(jobs.some((j) => j.status === "ready" && !seen.has(j.job_id)) ? "new" : false);
    } catch { /* 알림 점은 실패해도 무시 */ }
  }

  // ── 시작 ──
  async function boot() {
    if (API.MOCK) document.body.classList.add("is-mock");
    try {
      const s = await API.session();
      ctx = { session: s, pet: s.pet_enabled };
    } catch (e) {
      ctx = { session: null, pet: true };
      UI.showError(e);
    }
    document.body.classList.toggle("no-pet", !ctx.pet);
    await route();
    refreshBell();
    setInterval(refreshBell, 15000);
  }

  window.App = {
    go: (hash) => { location.hash = hash; },
    rerender: (soft) => route(soft === true),
    setBell, markSeen, refreshBell,
    ctx: () => ctx,
    /** 프로필에서 세션을 바꾼 뒤 */
    setSession(s) {
      ctx = { session: s, pet: s.pet_enabled };
      document.body.classList.toggle("no-pet", !ctx.pet);
    },
  };

  boot();
})();
