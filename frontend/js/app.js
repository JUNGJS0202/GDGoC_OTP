/*
 * 앱 틀 — 해시 라우터, 탭바(모바일 하단 · 데스크탑 헤더 내비), 세션 시작.
 *
 *   #/                         home      홈 (현재 과제, 펫, 다음 설명)
 *   #/upload                   upload    과제 올리기
 *   #/jobs                     history   학습 기록 (내 과제 목록)
 *   #/job/:id                  job       생성 진행 · 개념 목록
 *   #/job/:id/c/:cid           learn     레슨 · 펫에게 설명하기 · 구현 점검
 *   #/job/:id/results          results   결과 · 복습
 *   #/shop                     shop      상점 (준비 중)
 *   #/me                       me        프로필 (펫, 세션, 서버 상태)
 *
 * 각 화면은 window.Views[name] = (root, params, ctx) => cleanup? 으로 등록한다 (js/views/*.js).
 * cleanup은 화면을 떠날 때 불린다 (폴링 멈추기 등).
 * 데스크탑(UI.desk)에서는 오른쪽 패널(js/side.js)도 화면을 옮길 때마다 새로 그린다.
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
    [/^\/shop$/, "shop", "shop"],
    [/^\/me$/, "me", "me"],
  ];

  const view = document.getElementById("view");
  let cleanup = null;
  let ctx = null;
  let routeSeq = 0; // 화면을 그릴 때마다 +1. 늦게 끝난 이전 그리기를 알아보는 데 쓴다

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
    Streak.touch(); // 자정을 넘겨 열어 둔 경우에도 오늘 출석이 찍히도록 화면을 옮길 때마다
    if (!soft) Side.render(ctx);

    // 탭바 · 헤더
    document.querySelectorAll(".tab").forEach((t) => {
      const on = t.dataset.tab === r.tab;
      t.classList.toggle("is-active", on);
      if (on) t.setAttribute("aria-current", "page");
      else t.removeAttribute("aria-current");
    });
    document.body.dataset.view = r.name;

    const render = window.Views[r.name];
    if (!render) return;
    // 화면마다 새 칸(.view__page, display: contents)에 그린다. 데이터를 기다리던 이전 화면이 늦게 끝나도
    // 그 칸은 이미 떼어져 있어서 지금 화면을 덮어쓰지 못한다 (예: 홈 로딩 중에 올리기 화면으로 이동).
    const my = ++routeSeq;
    const page = h("div.view__page");
    if (!soft) {
      view.replaceChildren(page);
      view.classList.remove("is-in");
      void view.offsetWidth;
      view.classList.add("is-in");
      window.scrollTo(0, 0);
    }
    try {
      const done = (await render(page, r.params, ctx)) || null;
      if (my !== routeSeq) { if (done) try { done(); } catch { /* 무시 */ } return; } // 이미 다른 화면으로 넘어감
      cleanup = done;
      if (soft) {
        const y = window.scrollY;
        view.replaceChildren(page);
        window.scrollTo(0, y);
      }
    } catch (e) {
      if (soft || my !== routeSeq) return; // 조용한 갱신 실패 · 지나간 화면의 실패는 무시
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

  window.addEventListener("hashchange", () => route());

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
    // 창 너비가 모바일 ↔ 데스크탑 기준을 넘으면 홈 구조가 달라서 다시 그린다
    UI.desk.addEventListener("change", () => route());
  }

  // 화면 사이에 잠깐 넘겨줄 값 (홈에서 고른 파일 → 올리기 화면). 한 번 꺼내면 비워진다
  let pending = null;

  // ── 파일 끌어다 놓기: 화면 어디에 놓아도 과제로 받는다 ──
  // 끌고 들어오면 화면을 어둡게 하고 안내를 띄운다(#dropOverlay, 클릭은 통과).
  // 놓으면: 올리기 화면이면 그 폼에 바로(setDropTarget), 아니면 파일을 들고 올리기 화면으로.
  // 자기 칸에서 먼저 받아 preventDefault 한 드롭(올리기 화면의 드롭존)은 건드리지 않는다.
  const overlay = document.getElementById("dropOverlay");
  let dragDepth = 0;
  let dropTarget = null;
  const hasFiles = (e) => !!e.dataTransfer && [...e.dataTransfer.types].includes("Files");
  // 지금 화면에 파일 고르기 칸(홈 .dh-drop · 올리기 .drop)이 보이면 그 점선만 밝게 남기고 나머지를 어둡게 (스포트라이트).
  // 안 보이면(모바일 홈, 붙여넣기 탭, 칸이 스크롤 밖) 원래처럼 화면 전체를 덮고 가운데 안내를 띄운다
  const hole = overlay.querySelector(".drop-overlay__hole");
  let spot = null;
  const findSpot = () => [...view.querySelectorAll(".dh-drop, .drop")].find((el) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.top >= -r.height / 2 && r.bottom <= innerHeight + r.height / 2;
  }) || null;
  const placeHole = () => {
    if (!spot) return;
    const r = spot.getBoundingClientRect();
    const cs = getComputedStyle(spot);
    // 점선(outline)의 바깥 가장자리 = 칸 가장자리에서 (-outline-offset - outline 굵기) 만큼 안쪽
    const inset = Math.max(0, -(parseFloat(cs.outlineOffset) || 0) - (parseFloat(cs.outlineWidth) || 0));
    Object.assign(hole.style, {
      left: r.left + inset + "px", top: r.top + inset + "px",
      width: r.width - inset * 2 + "px", height: r.height - inset * 2 + "px",
      borderRadius: Math.max(0, (parseFloat(cs.borderTopLeftRadius) || 0) - inset) + "px",
    });
  };
  const showDrop = (on) => {
    if (on && !overlay.classList.contains("is-on")) {
      spot = findSpot();
      overlay.classList.toggle("is-spot", !!spot);
      if (spot) { spot.classList.add("is-target"); placeHole(); }
    }
    if (!on && spot) { spot.classList.remove("is-target"); spot = null; }
    overlay.classList.toggle("is-on", on);
    overlay.setAttribute("aria-hidden", String(!on));
  };
  window.addEventListener("scroll", placeHole, { passive: true });
  window.addEventListener("resize", placeHole);
  window.addEventListener("dragenter", (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    dragDepth++;
    showDrop(true);
  });
  window.addEventListener("dragover", (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault(); // 브라우저가 파일을 새 탭으로 여는 대신 여기서 받도록
    e.dataTransfer.dropEffect = "copy";
  });
  window.addEventListener("dragleave", (e) => {
    if (!hasFiles(e)) return;
    dragDepth = Math.max(0, dragDepth - 1);
    if (!dragDepth) showDrop(false);
  });
  window.addEventListener("drop", (e) => {
    dragDepth = 0;
    showDrop(false);
    if (!hasFiles(e) || e.defaultPrevented) return;
    e.preventDefault();
    const file = e.dataTransfer.files[0];
    if (!file) return;
    if (dropTarget) return dropTarget(file);
    pending = { file };
    location.hash = "#/upload";
  });

  window.App = {
    go: (hash) => { location.hash = hash; },
    handoff: (v) => { pending = v; },
    takeHandoff: () => { const v = pending; pending = null; return v; },
    /** 지금 화면이 놓은 파일을 직접 받을 때 (올리기 화면). null이면 올리기 화면으로 넘긴다 */
    setDropTarget: (fn) => { dropTarget = fn; },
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
