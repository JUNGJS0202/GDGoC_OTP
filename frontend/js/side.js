/*
 * 데스크탑 오른쪽 패널 — 레퍼런스(대시보드형) 구조. 모바일에서는 그리지 않는다 (css/desktop.css 에서도 숨김).
 *
 *   ProfileCard   어두운 카드: 캐릭터 자리(그림은 아직) · 이름 · 연속 학습 / 최고 기록 / 친밀도(또는 과제 수). 카드 전체를 누르면 프로필로
 *   내 과제        탭(학습 중 / 전체, 같은 너비) + 과제 목록, 오른쪽 링 = 평균 이해도(results.overall)
 *                  스크롤바 없음. 넘치는 과제는 스트릭 카드 뒤로 가려지고 맞닿는 곳이 흐려진다 (휠로 넘겨 봄)
 *   학습 캘린더     월~일 7칸, 출석한 날 점, 오늘 강조, ‹ › 로 주 이동 (js/streak.js)
 *                  아래에서 올라온 시트처럼: 위 손잡이를 끌어내리거나 누르면 한 줄(불꽃 · N일 연속 · 한마디)로 접힌다.
 *                  탭(학습 중 / 전체)을 고르거나, 마우스를 '탭 + 과제 목록' 위에 두고 아래로 스크롤하면 저절로 접히고,
 *                  그 자리에서 맨 위로 올리면 다시 펼친다 (메인 화면 스크롤과는 상관없음).
 *                  사용자가 직접 펼쳐 둔 동안은 저절로 접지 않는다.
 *
 * 화면을 옮길 때마다 app.js가 Side.render(ctx)를 부른다. 늦게 끝난 이전 요청은 버린다.
 */
(function () {
  const { h, icon, LABEL, PROCESSING, store } = UI;
  const el = document.getElementById("side");
  const MAX_RESULTS = 8; // 완료 여부·점수를 확인할 과제 수 (최근 것부터)
  let token = 0;
  let tab = "learning";
  let picked = false; // 사용자가 탭을 직접 고르면 자동으로 옮기지 않는다
  let weekOffset = 0;

  // ── 스트릭 시트: 접힘 상태 (화면을 옮겨 패널을 다시 그려도 유지) ──
  //   pinned = 사용자가 직접 펼침 → 저절로 접지 않음 · auto = 저절로 접힘 → 맨 위로 오면 저절로 펼침
  const sheet = { collapsed: false, pinned: false, auto: false, el: null };
  function setSheet(collapsed, how) {
    if (how === "auto") {
      if (collapsed && (sheet.pinned || sheet.collapsed)) return;
      if (!collapsed && !sheet.auto) return;
      sheet.auto = collapsed;
    } else {
      sheet.pinned = !collapsed;
      sheet.auto = false;
    }
    sheet.collapsed = collapsed;
    if (!sheet.el) return;
    sheet.el.classList.toggle("is-collapsed", collapsed);
    const grip = sheet.el.querySelector(".side-cal__grip");
    if (grip) grip.setAttribute("aria-expanded", String(!collapsed));
  }

  // 학습 중 = 레슨이 준비됐고 아직 모든 개념을 통과하지 않은 과제. 만드는 중 · 실패 · 다 끝난 과제는 "전체"에서만 보인다
  const TABS = [
    ["learning", "학습 중"],
    ["all", "전체"],
  ];

  function profile(ctx, jobs) {
    const pet = ctx.pet;
    const name = ctx.user.username;
    const streak = Streak.count();
    const bond = window.Bond ? Bond.get() : 0;
    const stat = (label, value, unit) => h("div.side-stat", h("span", label), h("strong", value, unit ? h("small", unit) : null));
    // 카드 전체를 누르면 프로필 탭으로 (안에는 다른 링크 · 버튼을 넣지 않는다)
    return h("a.side-profile", { href: "#/me", title: "프로필 보기" },
      h("div.side-profile__top",
        // 프로필 자리: 상점에서 산 프로필 이미지를 쓸 때만 그 그림, 아니면 아이디 첫 글자 (헤더 아바타와 같음).
        // 오른쪽 아래에 지금까지 받은 가장 높은 연속 학습 뱃지 (js/badges.js)
        h("div.side-profile__face",
          h("div.char-slot.char-slot--sm" + (pet && Progress.avatar ? ".has-avatar" : ".is-initial"),
            pet && Progress.avatar ? h("img", { src: Progress.ITEMS[Progress.avatar].img, alt: "" }) : name.slice(0, 1).toUpperCase()),
          Badges.mini(24)),
        h("div.side-profile__who",
          h("p.side-profile__name", pet ? Pet.NAME : name),
          h("p.side-profile__sub", pet ? `${name}의 학습메이트` : "학습메이트 없이 공부 중"))),
      h("div.side-stats",
        stat("연속 학습", streak, "일"),
        stat("최고 기록", Math.max(Streak.best(), streak), "일"),
        pet ? stat("친밀도", "Lv." + (Math.floor(bond / 10) + 1)) : stat("올린 과제", jobs ? jobs.length : "–", "개")));
  }

  function isLearning(j, res) {
    if (PROCESSING.includes(j.status) || j.status === "failed") return false;
    return !(res && res.n_total > 0 && res.n_passed === res.n_total);
  }
  const inTab = (id, j, res) => id === "all" || isLearning(j, res);

  function jobList(jobs, resById) {
    // 홈과 같은 기준: 마지막으로 연 과제, 없으면 가장 최근 과제
    const last = store.get("otp.job", null);
    const current = jobs && (jobs.find((j) => j.job_id === last) || jobs[0] || {}).job_id;
    const list = h("div.side-jobs", { role: "tabpanel" });
    const tabs = h("div.side-tabs", { role: "tablist" });
    const draw = () => {
      tabs.replaceChildren(...TABS.map(([id, name]) => h("button.side-tab" + (id === tab ? ".is-on" : ""), {
        type: "button", role: "tab", "aria-selected": String(id === tab),
        onclick: () => { tab = id; picked = true; draw(); markMore(); setSheet(true, "auto"); },   // 목록을 보려는 것 → 시트를 접어 자리를 내줌
      }, name)));
      const rows = (jobs || []).filter((j) => inTab(tab, j, resById[j.job_id]));
      if (!jobs) { list.replaceChildren(h("p.side-empty", UI.spinner("불러오는 중…"))); return; }
      if (!rows.length) {
        list.replaceChildren(h("p.side-empty", tab === "all" ? "아직 올린 과제가 없어요." : "학습 중인 과제가 없어요."));
        return;
      }
      list.replaceChildren(...rows.map((j) => {
        const res = resById[j.job_id];
        const busy = PROCESSING.includes(j.status);
        const sub = busy ? LABEL.stage[j.status] + " 중"
          : j.status === "failed" ? "실패 · 다시 시도해 주세요"
          : `${LABEL.goal[j.goal] || ""} · 개념 ${j.n_concepts}개`;
        return h("a.side-job" + (j.job_id === current ? ".is-current" : ""), { href: "#/job/" + encodeURIComponent(j.job_id) },
          h("span.side-job__icon", icon(j.status === "failed" ? "warn" : "file", 20)),
          h("span.side-job__main",
            h("span.side-job__name", j.title || "제목 만드는 중…"),
            h("span.side-job__sub", sub)),
          busy ? h("span.side-job__spin", UI.spinner()) : UI.ring(res ? res.overall : null, { size: 44 }));
      }));
    };
    const block = h("section.side-block.side-block--jobs", { "aria-label": "내 과제" }, tabs, list);
    // 스트릭 카드에 가려진 과제가 더 있으면 맞닿는 곳을 흐리게 (css/desktop.css .has-more). 끝까지 내리면 선명하게
    const hidden = () => list.scrollHeight - list.clientHeight;
    const markMore = () => block.classList.toggle("has-more", hidden() - list.scrollTop > 10);
    new ResizeObserver(markMore).observe(list);
    draw();
    list.addEventListener("scroll", () => {
      markMore();
      if (list.scrollTop > 6) setSheet(true, "auto");
      // 시트가 접히며 목록이 길어져 저절로 맨 위가 된 것(넘칠 게 없음)은 빼고, 직접 맨 위로 올렸을 때만 펼친다
      else if (hidden() > 6) setSheet(false, "auto");
    }, { passive: true });
    // 마우스가 '학습 중 · 전체' 탭과 과제 목록 위에 있을 때만: 휠을 내리면 접고, 목록 맨 위에서 올리면 (저절로 접혔던 것만) 펼친다
    block.addEventListener("wheel", (e) => {
      if (e.deltaY > 4) setSheet(true, "auto");
      else if (e.deltaY < -4 && list.scrollTop === 0) setSheet(false, "auto");
    }, { passive: true });
    return block;
  }

  /** 학습 캘린더 = 스트릭 카드: 불꽃 + "N일 연속 학습!" + 주간 출석(‹ › 로 지난 주 보기) */
  function calendar() {
    const n = Streak.count();
    const days = h("ol.cal-days");
    const title = h("span.side-cal__month");
    const draw = () => {
      const week = Streak.week(weekOffset);
      const first = week[0].date, last = week[6].date;
      title.textContent = weekOffset === 0 ? "이번 주" : `${first.getMonth() + 1}.${first.getDate()} – ${last.getMonth() + 1}.${last.getDate()}`;
      days.replaceChildren(...week.map((d) => h("li.cal-day" + (d.today ? ".is-today" : "") + (d.on ? ".is-on" : "") + (d.frozen ? ".is-frozen" : "") + (d.future ? ".is-future" : ""), {
        "aria-label": `${d.date.getMonth() + 1}월 ${d.date.getDate()}일 ${d.on ? "출석" : d.frozen ? "정지권" : "미출석"}`,
      },
        h("span.cal-day__wd", Streak.WEEKDAY[d.date.getDay()]),
        h("span.cal-day__dot", d.on ? icon("check", 16) : d.date.getDate()))));
      next.disabled = weekOffset >= 0;
    };
    const prev = h("button.cal-nav", { type: "button", "aria-label": "이전 주", onclick: () => { weekOffset--; draw(); } }, icon("left", 18));
    const next = h("button.cal-nav", { type: "button", "aria-label": "다음 주", onclick: () => { weekOffset = Math.min(0, weekOffset + 1); draw(); } }, icon("right", 18));
    draw();

    // 손잡이: 누르면 접기/펼치기, 끌어내리면 접고 끌어올리면 펼친다 (키보드 Enter · Space 도 같음)
    const grip = h("button.side-cal__grip", { type: "button", "aria-expanded": String(!sheet.collapsed), "aria-controls": "sideCalMore",
      "aria-label": "스트릭 카드 접기 · 펼치기", title: "끌어내리면 접히고, 끌어올리면 펼쳐져요" }, h("span"));
    const text = h("div.side-cal__text",
      h("h3", n ? `${n}일 연속 학습!` : "불꽃을 켜 볼까요?"),
      h("p.side-cal__msg", Streak.cheer(n)),
      h("p.side-cal__short", Streak.cheer(n, true)));
    const card = h("section.side-block.side-cal" + (n ? ".is-lit" : "") + (sheet.collapsed ? ".is-collapsed" : ""), { "aria-label": "연속 학습 · 학습 캘린더" },
      grip,
      h("div.side-cal__top", h("div.side-cal__flame", Streak.flameButton(n > 0)), text),
      h("div.side-cal__more", { id: "sideCalMore" },
        h("div.side-cal__inner",
          h("div.side-cal__head", title, h("div.side-cal__nav", prev, next)),
          days,
          Badges.nextRow())));   // 다음 연속 학습 뱃지까지 (js/badges.js). 최고 기록은 위 프로필 카드에 있어 여기선 뺌
    text.addEventListener("click", () => { if (sheet.collapsed) setSheet(false, "manual"); });   // 접힌 줄을 누르면 펼침
    let y0 = null, dy = 0;
    grip.addEventListener("pointerdown", (e) => { y0 = e.clientY; dy = 0; grip.setPointerCapture(e.pointerId); card.classList.add("is-dragging"); });
    grip.addEventListener("pointermove", (e) => {
      if (y0 == null) return;
      dy = e.clientY - y0;
      const [lo, hi] = sheet.collapsed ? [-70, 10] : [-10, 90];   // 갈 수 있는 쪽으로만 따라오고 반대쪽은 살짝만
      card.style.transform = `translateY(${Math.max(lo, Math.min(hi, dy * 0.6)).toFixed(1)}px)`;
    });
    const release = () => {
      if (y0 == null) return;
      y0 = null;
      card.classList.remove("is-dragging");
      card.style.transform = "";
      if (Math.abs(dy) < 6) setSheet(!sheet.collapsed, "manual");
      else if (dy > 28) setSheet(true, "manual");
      else if (dy < -28) setSheet(false, "manual");
    };
    grip.addEventListener("pointerup", release);
    grip.addEventListener("pointercancel", release);
    grip.addEventListener("click", (e) => { if (e.detail === 0) setSheet(!sheet.collapsed, "manual"); });   // 키보드로 누름
    sheet.el = card;
    return card;
  }

  async function render(ctx) {
    if (!UI.desk.matches || !ctx || !ctx.user) { token++; el.replaceChildren(); return; } // 모바일 · 로그인 전에는 비움
    const my = ++token;
    weekOffset = 0;
    // 먼저 틀을 그리고(스트릭은 바로 보임), 과제 목록은 받아 온 뒤 채운다
    UI.replace(el, profile(ctx, null), jobList(null, {}), calendar());
    let jobs = [];
    const resById = {};
    try {
      jobs = await API.jobs.list();
      const ready = jobs.filter((j) => j.status === "ready" && j.n_concepts > 0).slice(0, MAX_RESULTS);
      const results = await Promise.all(ready.map((j) => API.jobs.results(j.job_id).catch(() => null)));
      ready.forEach((j, i) => { if (results[i]) resById[j.job_id] = results[i]; });
    } catch { /* 패널은 실패해도 조용히 빈 목록 */ }
    if (my !== token) return;
    // 고른 적이 없고 지금 탭이 비어 있으면 내용이 있는 탭으로
    if (!picked && !jobs.some((j) => inTab(tab, j, resById[j.job_id]))) tab = "all";
    UI.replace(el, profile(ctx, jobs), jobList(jobs, resById), calendar());
  }

  window.Side = { render };
})();
