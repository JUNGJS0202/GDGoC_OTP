/*
 * 앱 틀 — 해시 라우터, 로그인 확인, 탭바(모바일 하단 · 데스크탑 헤더 내비).
 *
 *   #/login                    login     로그인 · 회원가입 (로그인 전에는 어느 주소든 여기로)
 *   #/mate                     mate      학습메이트 고르기 (pet_id가 아직 없으면 로그인 직후 여기로)
 *   #/                         home      홈 (현재 과제, 펫, 다음 설명)
 *   #/upload                   upload    과제 올리기
 *   #/jobs                     history   학습 기록 (내 과제 목록)
 *   #/job/:id                  job       생성 진행 · 개념 목록
 *   #/job/:id/c/:cid           learn     레슨 · 펫에게 설명하기 · 구현 점검
 *   #/job/:id/results          results   결과 · 복습
 *   #/shop                     shop      상점 (준비 중)
 *   #/me                       me        프로필 (계정, 학습메이트, 로그아웃, 서버 상태)
 *
 * ctx = { user: {user_id, username, pet_id, pet_enabled} | null, pet: 학습메이트를 보여 줄지 }.
 * 로그인 상태는 httpOnly 쿠키라 JS가 못 읽고, 시작할 때 GET /api/auth/me 로 확인한다.
 * 로그인 전 · 학습메이트 고르기 전(온보딩)에는 body.is-guest: 탭바 · 헤더 오른쪽 · 오른쪽 패널을 숨긴다.
 *
 * 각 화면은 window.Views[name] = (root, params, ctx) => cleanup? 으로 등록한다 (js/views/*.js).
 * cleanup은 화면을 떠날 때 불린다 (폴링 멈추기 등).
 * 데스크탑(UI.desk)에서는 오른쪽 패널(js/side.js)도 화면을 옮길 때마다 새로 그린다.
 */
(function () {
  const { h, icon, store } = UI;
  window.Views = window.Views || {};

  const ROUTES = [
    [/^\/login$/, "login", null],
    [/^\/mate$/, "mate", "me"],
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

  // ── 다크 모드: 오른쪽 위 스위치 (role=switch, 밀어서 켜고 끔). 처음 값은 index.html 머리(저장한 값, 없으면 기기 설정). 고르면 이 브라우저에 저장 ──
  const themeBtn = document.getElementById("themeBtn");
  const theme = () => document.documentElement.dataset.theme === "dark" ? "dark" : "light";
  function syncThemeBtn() {
    const dark = theme() === "dark";
    themeBtn.setAttribute("aria-checked", String(dark));
    themeBtn.title = dark ? "다크 모드 켜짐 · 누르면 밝게" : "다크 모드 꺼짐 · 누르면 어둡게";
  }
  themeBtn.addEventListener("click", () => {
    const next = theme() === "dark" ? "light" : "dark";
    const root = document.documentElement;
    root.classList.add("theme-fade");                 // 색만 0.3초 동안 부드럽게 넘어감
    themeBtn.setAttribute("aria-checked", String(next === "dark"));   // 손잡이부터 바로 미끄러지고
    setTimeout(() => { root.dataset.theme = next; syncThemeBtn(); }, 120);   // 화면 색은 뒤따라 바뀜
    setTimeout(() => root.classList.remove("theme-fade"), 500);
    try { localStorage.setItem("otp.theme", next); } catch { /* 저장 불가 */ }
    API.event("theme", { payload: { theme: next } });
  });
  syncThemeBtn();

  let cleanup = null;
  let ctx = null;
  let routeSeq = 0; // 화면을 그릴 때마다 +1. 늦게 끝난 이전 그리기를 알아보는 데 쓴다
  let afterLogin = null; // 로그인 화면으로 보내기 전에 가려던 주소 (로그인하면 거기로)
  const avatar = document.getElementById("avatar");

  function parse() {
    const path = location.hash.replace(/^#/, "").split("?")[0] || "/";
    for (const [re, name, tab] of ROUTES) {
      const m = path.match(re);
      if (m) return { name, tab, params: m.slice(1).map(decodeURIComponent), path };
    }
    return { name: "home", tab: "home", params: [], path: "/" };
  }

  /** soft=true: 같은 화면을 데이터만 새로 그림 (스크롤·등장 애니메이션 유지) */
  async function route(soft, refreshFailures = 0) {
    soft = soft === true;
    const r = parse();
    // ── 로그인 확인: 로그인 전 → 로그인 화면, 학습메이트를 아직 안 골랐으면 → 고르기 화면 ──
    const user = ctx && ctx.user;
    if (!user && r.name !== "login") {
      afterLogin = location.hash && location.hash !== "#/login" ? location.hash : null;
      return location.replace("#/login");
    }
    if (user && r.name === "login") return location.replace(afterLogin || "#/");
    if (user && user.pet_id == null && r.name !== "mate") return location.replace("#/mate");
    const guest = !user || user.pet_id == null;
    document.body.classList.toggle("is-guest", guest);

    const my = ++routeSeq;
    if (cleanup) { try { cleanup(); } catch { /* 무시 */ } cleanup = null; }
    if (user) await Progress.ready(); // 서버의 포인트 · 출석 · 상점 기록을 받은 뒤에 그린다 (js/progress.js)
    if (my !== routeSeq || r.path !== parse().path) return;
    if (!soft) { openBell(false); Side.render(guest ? null : ctx); }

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
      if (my !== routeSeq || r.path !== parse().path) { if (done) try { done(); } catch { /* 무시 */ } return; }
      cleanup = done;
      if (soft) {
        const y = window.scrollY;
        view.replaceChildren(page);
        window.scrollTo(0, y);
      }
    } catch (e) {
      if (my !== routeSeq || r.path !== parse().path) return;
      if (e && e.code === "E_AUTH_REQUIRED") return; // 로그인이 풀림 → onAuthRequired 가 로그인 화면으로 보낸다
      if (soft) {
        // 잠깐 끊겨도 마지막 화면을 유지하고 상태 조회를 다시 시도한다.
        if ((e?.code === "E_NETWORK" || e?.status >= 500) && refreshFailures < 3) {
          const timer = setTimeout(() => {
            if (r.path === parse().path) route(true, refreshFailures + 1);
          }, 2000 * 2 ** refreshFailures);
          cleanup = () => clearTimeout(timer);
        } else if (!view.querySelector(".refresh-error")) {
          const notice = h("section.notice.notice--error.refresh-error", { role: "status" },
            h("div.notice__icon", icon("warn", 22)),
            h("div",
              h("strong", "최신 상태를 불러오지 못했어요"),
              h("p", "화면에 마지막으로 확인한 상태를 보여 주고 있어요."),
              h("button.btn.btn--ghost", { type: "button", onclick: (event) =>
                UI.busy(event.currentTarget, "확인 중…", () => route(true)) }, "상태 다시 확인")));
          const heading = view.querySelector(".view__page > .page-head");
          if (heading) heading.after(notice);
          else view.prepend(notice);
        }
        return;
      }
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

  // ── 알림: 과제 목록(GET /api/jobs)으로 만든다 (알림용 서버 기능은 없음) ──
  //   busy = 레슨을 만드는 중 · ready = 다 됐는데 아직 안 열어 본 레슨 · failed = 만들지 못했는데 아직 안 열어 본 과제
  //   종의 점: 알림이 하나라도 있으면 보인다 (종류와 상관없이 같은 색, 움직이지 않음)
  //   종을 누르면 목록이 열리고, 알림을 누르면 학습 기록으로 간다. X로 지운 알림은 이 브라우저에 "과제:상태"로 저장하고
  //   과제 상태가 바뀌면 기록을 버린다 ("만드는 중"을 지워도 "새 레슨" 알림은 온다)
  const NOTICE_OFF = "otp.notice.off";
  const bell = document.getElementById("bell");
  const bellBtn = document.getElementById("bellBtn");
  const bellPanel = document.getElementById("bellPanel");
  const dot = document.getElementById("bellDot");
  let bellJobs = null;      // 마지막으로 받은 과제 목록 (아직 못 받았으면 null)
  let bellFailed = false;
  let bellDrawn = "";       // 그려 둔 내용. 같으면 다시 그리지 않는다 (15초마다 확인해도 포커스가 유지되게)
  const isBusy = (j) => UI.PROCESSING.includes(j.status);
  const noticeKey = (j) => j.job_id + ":" + (isBusy(j) ? "busy" : j.status);
  function notices() {
    const seen = new Set(store.get("otp.seen", []));
    const off = new Set(store.get(NOTICE_OFF, []));
    return (bellJobs || []).filter((j) => (isBusy(j) || j.status === "failed" || (j.status === "ready" && !seen.has(j.job_id))) && !off.has(noticeKey(j)));
  }
  function hideNotice(key) {
    store.set(NOTICE_OFF, [...new Set([...store.get(NOTICE_OFF, []), key])]);
    syncBell();
  }
  /** 실패한 과제를 열어 이유를 봤으면 그 알림을 지운다 (js/views/job.js) */
  const markFailedSeen = (jobId) => hideNotice(jobId + ":failed");
  /** 다시 시도하면 지운 기록을 버려, 또 실패했을 때 알림이 새로 오게 한다 (15초 확인 사이에 곧바로 실패해도) */
  function retried(jobId) {
    store.set(NOTICE_OFF, store.get(NOTICE_OFF, []).filter((k) => !k.startsWith(jobId + ":")));
    setBell(true);
    refreshBell();
  }
  function syncBell() {
    if (bellJobs) setBell(notices().length > 0);
    if (!bellPanel.hidden) drawBell();
  }
  function drawBell() {
    const list = notices();
    const now = JSON.stringify([!!bellJobs, bellFailed, list.map((j) => [j.job_id, j.status, j.title])]);
    if (now === bellDrawn) return;
    bellDrawn = now;
    const hadFocus = bellPanel.contains(document.activeElement);
    UI.replace(bellPanel,
      h("h2.bell-pop__title", "알림"),
      !bellJobs ? h("p.bell-pop__empty", bellFailed ? "알림을 불러오지 못했어요." : UI.spinner("불러오는 중…"))
        : !list.length ? h("p.bell-pop__empty", "새 알림이 없어요.")
        : h("ul.bell-list", list.map((j) => {
          const failed = j.status === "failed";
          const title = j.title || (failed ? "제목 없는 과제" : "제목 만드는 중…");
          const head = isBusy(j) ? "레슨을 만들고 있어요" : failed ? "레슨을 만들지 못했어요" : "새 레슨이 도착했어요";
          const sub = isBusy(j) ? UI.LABEL.stage[j.status] + " 중" : failed ? "과제를 열어 이유를 확인해 주세요" : null;
          return h("li.bell-item" + (failed ? ".is-failed" : ""),
            h("a.bell-item__link", { href: "#/jobs", onclick: () => openBell(false) },
              h("span.bell-item__icon", isBusy(j) ? UI.spinner() : icon(failed ? "warn" : "sparkle", 20)),
              h("span.bell-item__main",
                h("strong", head),
                h("span.bell-item__name", title),
                sub ? h("span.bell-item__sub", sub) : null)),
            h("button.x-btn.bell-item__x", { type: "button", "aria-label": `알림 지우기: ${head}, ${title}`, title: "알림 지우기", onclick: () => hideNotice(noticeKey(j)) }, icon("x", 16)));
        })));
    if (hadFocus) bellPanel.focus({ preventScroll: true });   // 지운 알림과 함께 포커스가 사라지지 않게
  }
  function openBell(on) {
    if (on === !bellPanel.hidden) return;
    bellPanel.hidden = !on;
    bellBtn.setAttribute("aria-expanded", String(on));
    if (on) { syncBell(); refreshBell(); }
  }
  bellBtn.addEventListener("click", () => openBell(bellPanel.hidden));
  // 바깥을 누르거나, Tab으로 벗어나거나, Esc를 누르면 닫는다
  document.addEventListener("pointerdown", (e) => { if (!bell.contains(e.target)) openBell(false); });
  bell.addEventListener("focusout", (e) => { if (e.relatedTarget && !bell.contains(e.relatedTarget)) openBell(false); });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || bellPanel.hidden) return;
    openBell(false);
    bellBtn.focus();
  });
  function setBell(on) {
    dot.hidden = !on;
    bellBtn.setAttribute("aria-label", on ? "알림 · 새 알림 있음" : "알림");
  }
  function markSeen(jobId) {
    const seen = new Set(store.get("otp.seen", []));
    seen.add(jobId);
    store.set("otp.seen", [...seen].slice(-100));
    syncBell();
  }
  async function refreshBell() {
    const id = ctx && ctx.user && ctx.user.user_id;
    if (!id) return setBell(false);
    const same = () => ctx && ctx.user && ctx.user.user_id === id;   // 기다리는 사이 로그아웃 · 계정 변경
    try {
      const jobs = await API.jobs.list();
      if (!same()) return;
      bellJobs = jobs;
      bellFailed = false;
      const keys = new Set(jobs.map(noticeKey));
      const off = store.get(NOTICE_OFF, []);
      if (off.some((k) => !keys.has(k))) store.set(NOTICE_OFF, off.filter((k) => keys.has(k)));
    } catch {
      if (!same()) return;
      bellFailed = true;   // 받아 둔 목록이 있으면 그대로 두고, 없을 때만 열린 목록에 알린다
    }
    syncBell();
  }

  // ── 사용자: 로그인 · 학습메이트 변경 · 로그아웃 때마다 ctx와 사용자별 저장 공간을 맞춘다 ──
  function setUser(u) {
    ctx = { user: u || null, pet: !!(u && u.pet_enabled) };
    store.user(u ? u.user_id : null); // 마지막 과제 · 알림 … 를 사용자마다 따로 (js/ui.js)
    const loaded = Progress.reload(!!u); // 포인트 · 출석 · 친밀도 · 상점 · 뱃지는 서버 기록 (js/progress.js)
    Pet.use(u && u.pet_id);
    document.body.classList.toggle("no-pet", !ctx.pet);
    refreshAvatar();
    if (u) {
      // 서버가 지난 출석일과 어제 사이의 빈 날을 스트릭 정지권으로 메웠으면 알려 줌
      loaded.then((used) => {
        refreshAvatar();
        if (used.length) setTimeout(() => UI.toast(`스트릭 정지권 ${used.length}개를 써서 연속 학습을 지켰어요 ❄`), 800);
      }).catch((e) => UI.toast(`포인트 · 출석 기록을 불러오지 못했어요. ${e.message}`, "error"));
    }
    if (!u) { bellJobs = null; bellFailed = false; openBell(false); setBell(false); }
  }
  /** 오른쪽 위 아바타: 상점에서 산 프로필 이미지를 쓰고 있으면 그 그림, 아니면 아이디 첫 글자.
   *  오른쪽 아래에 지금까지 받은 가장 높은 연속 학습 뱃지 (js/badges.js) */
  function refreshAvatar() {
    const u = ctx && ctx.user;
    const it = u && ctx.pet && Progress.avatar && Progress.ITEMS[Progress.avatar];   // 학습메이트를 골랐을 때만 프로필 이미지
    avatar.classList.toggle("avatar--img", !!it);
    if (it) avatar.replaceChildren(h("img", { src: it.img, alt: "" }));
    else avatar.textContent = u ? u.username.slice(0, 1).toUpperCase() : "나";
    const b = u && Badges.current();
    if (b) avatar.append(Badges.mini(20));
    avatar.setAttribute("aria-label", "내 프로필" + (b ? ` · ${b.name} 뱃지` : ""));
  }
  // 쓰는 도중 세션이 만료돼 401을 받으면 (js/api.js)
  API.onAuthRequired = () => {
    afterLogin = location.hash;
    setUser(null);
    UI.toast("로그인이 끝났어요. 다시 로그인해 주세요.", "error");
    location.replace("#/login");
  };

  // ── 시작 ──
  async function boot() {
    if (API.MOCK) document.body.classList.add("is-mock");
    let u = null;
    try {
      u = await API.auth.me();
    } catch (e) {
      UI.showError(e); // 서버에 닿지 못함 등. 로그인 화면에서 다시 시도할 수 있다
    }
    setUser(u);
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
  const canUpload = () => !!(ctx && ctx.user && !document.body.classList.contains("is-guest"));
  window.addEventListener("dragenter", (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    if (!canUpload()) return; // 로그인 · 온보딩 화면에서는 안내를 띄우지 않는다 (놓아도 무시)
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
    if (!canUpload()) return;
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
    setBell, markSeen, markFailedSeen, retried, refreshBell,
    ctx: () => ctx,
    /** 로그인 · 가입 성공 뒤 (js/views/login.js). 가려던 화면으로, 학습메이트를 안 골랐으면 고르기 화면으로 */
    signedIn(u, destination) {
      setUser(u);
      refreshBell();
      const to = destination || afterLogin || "#/";
      afterLogin = null;
      location.replace(to);
    },
    /** 학습메이트를 고르거나 바꾼 뒤 (js/views/mate.js) */
    setUser,
    refreshAvatar,
    async signOut() {
      await API.auth.logout();
      afterLogin = null;
      setUser(null);
      location.replace("#/login");
    },
  };

  boot();
})();
