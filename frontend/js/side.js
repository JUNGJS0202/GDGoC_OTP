/*
 * 데스크탑 오른쪽 패널 — 레퍼런스(대시보드형) 구조. 모바일에서는 그리지 않는다 (css/desktop.css 에서도 숨김).
 *
 *   ProfileCard   어두운 카드: 캐릭터 자리(그림은 아직) · 이름 · 연속 학습 / 최고 기록 / 친밀도(또는 과제 수)
 *   내 과제        탭(학습 중 / 전체, 같은 너비) + 과제 목록, 오른쪽 링 = 평균 이해도(results.overall)
 *   학습 캘린더     월~일 7칸, 출석한 날 점, 오늘 강조, ‹ › 로 주 이동 (js/streak.js)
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
    return h("section.side-profile", { "aria-label": "프로필" },
      h("div.side-profile__top",
        // 캐릭터 자리: 상점에서 산 프로필 이미지, 없으면 지금 학습메이트의 프로필 이미지
        h("div.char-slot.char-slot--sm.has-avatar", { "aria-label": pet ? Pet.NAME : name },
          pet || Progress.avatar ? h("img", { src: Progress.avatar ? Progress.ITEMS[Progress.avatar].img : Pet.avatar(), alt: "" }) : name.slice(0, 1).toUpperCase()),
        h("div.side-profile__who",
          h("p.side-profile__name", pet ? Pet.NAME : name),
          h("p.side-profile__sub", pet ? `${name}의 학습메이트` : "학습메이트 없이 공부 중")),
        h("a.side-profile__more", { href: "#/me", "aria-label": "프로필 열기" }, icon("more", 22))),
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
        onclick: () => { tab = id; picked = true; draw(); },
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
    draw();
    return h("section.side-block", { "aria-label": "내 과제" }, tabs, list);
  }

  /** 학습 캘린더 = 스트릭 카드: 불꽃 + "N일 연속 학습!" + 주간 출석(‹ › 로 지난 주 보기) */
  function calendar() {
    const n = Streak.count();
    const best = Math.max(Streak.best(), n);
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
    return h("section.side-block.side-cal" + (n ? ".is-lit" : ""), { "aria-label": "연속 학습 · 학습 캘린더" },
      h("div.side-cal__top",
        h("div.side-cal__flame", Streak.flame(n > 0)),
        h("div.side-cal__text",
          h("h3", n ? `${n}일 연속 학습!` : "불꽃을 켜 볼까요?"),
          h("p", Streak.cheer(n)))),
      h("div.side-cal__head", title, h("div.side-cal__nav", prev, next)),
      days,
      h("p.side-cal__foot", icon("flame", 16), `최고 기록 ${best}일`));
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
