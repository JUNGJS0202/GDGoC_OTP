/*
 * 홈 — 현재 과제(마지막으로 연 과제, 없으면 가장 최근 과제)를 보여 준다.
 * 화면에 보이는 이름은 "학습메이트"다 (코드 이름은 pet 그대로).
 *
 * 모바일
 *   PetCard        학습메이트 + 말풍선(남은 추가 질문 → 다음 개념 인사) + 친밀도   ※ 학습메이트 없이(pet_id = none) 쓰면 숨김
 *   StreakCard     윗줄: 불꽃 · "N일 연속 학습!" · 작은 응원 한마디 / 아랫줄: 이번 주 월~일 출석 (js/streak.js)
 *   새 과제 올리기   데스크탑과 같은 카드 (폴더 탭: 파일 고르기 | 코드 붙여넣기), 크기만 작게
 *   StatCard ×2    평균 이해도 = results.overall (이미 0~100) / 통과한 개념 = n_passed / n_total
 *   AssignmentCard 과제 제목, 개념 이름, 개념별 막대(통과/시도함/안 함)
 *   ExplainCTA     order순으로 아직 통과 못 한 첫 개념(레슨 준비된 것)의 설명 과제 rubric.task
 *
 * 데스크탑 (UI.desk, 레퍼런스 대시보드 구조)
 *   Hero           캐릭터 자리(그림은 아직) | 학습메이트 인사 + 제목 + 설명 과제 바(검색창 자리)
 *   새 과제 올리기   왼쪽 위 폴더 탭(파일 고르기 | 코드 붙여넣기) + 큰 끌어다 놓기 칸 / 코드 입력 → App.handoff
 *   개념 탭        전체 / 남은 개념 / 통과
 *   카드 그리드     큰 카드 = 현재 과제(+ 평균 이해도·통과 수), 작은 카드 = 개념별 점수와 바로가기
 *   오른쪽 패널(프로필·내 과제·학습 캘린더)은 js/side.js
 */
(function () {
  const { h, icon, store, LABEL, PROCESSING } = UI;
  const BOND_KEY = "otp.bond";

  // ── 친밀도: 쓰다듬기 +1, 개념 통과 +3. 10마다 레벨업 (브라우저에 사용자별로 저장, js/ui.js store) ──
  const Bond = {
    get: () => Number(store.get(BOND_KEY, 24)) || 0,
    add(n) { const v = Bond.get() + n; store.set(BOND_KEY, v); return v; },
  };
  window.Bond = Bond;

  async function pickJob() {
    const jobs = await API.jobs.list();
    const last = store.get("otp.job", null);
    return jobs.find((j) => j.job_id === last) || jobs[0] || null;
  }

  function petCard() {
    const bubble = h("div.bubble", { "aria-live": "polite" });
    const pet = h("button.pet", { "aria-label": `${Pet.NAME} 쓰다듬기` });
    const fill = h("div.bond__fill");
    const lv = h("span.bond__lv");
    const renderBond = (v) => {
      lv.textContent = "Lv." + (Math.floor(v / 10) + 1);
      fill.style.width = (v % 10) * 10 + "%";
    };
    renderBond(Bond.get());
    const card = h("section.card.pet-card", { "aria-label": "내 학습메이트" },
      bubble,
      h("div.pet-stage", pet),
      h("div.pet-card__footer",
        h("span.pet-card__name", Pet.NAME),
        h("div.bond", h("span.bond__label", "친밀도"), h("div.bond__bar", fill), lv)));
    let lines = Pet.lines("home.taps");
    function say(text, instant) {
      if (instant) { bubble.replaceChildren(...UI.inline(text)); return; }
      bubble.classList.add("is-changing");
      setTimeout(() => { bubble.replaceChildren(...UI.inline(text)); bubble.classList.remove("is-changing"); }, 180);
    }
    Pet.mount(pet, {
      onPet() {
        // 쓰다듬기는 대사 · 하트만 (친밀도는 개념을 통과해야 오른다)
        say(lines[Math.floor(Math.random() * lines.length)]);
        API.event("pet_tap");
      },
    });
    return { card, say, setLines: (l) => (lines = l) };
  }

  /** 연속 학습 (모바일 홈) — 윗줄: 불꽃 · "N일 연속 학습!" · 작은 응원 한마디 / 아랫줄: 이번 주 월~일 출석.
   *  데스크탑은 오른쪽 패널의 프로필 카드 + 학습 캘린더가 대신한다 */
  function streakCard() {
    const n = Streak.count();
    const best = Math.max(Streak.best(), n);
    return h("section.card.streak" + (n ? ".is-lit" : ""), { "aria-label": `연속 학습 ${n}일 · 최고 기록 ${best}일` },
      h("div.streak__head",
        h("div.streak__flame", Streak.flameButton(n > 0)),
        h("h2.streak__title", n ? `${n}일 연속 학습!` : "불꽃을 켜 볼까요?"),
        h("p.streak__msg", { title: Streak.cheer(n) }, Streak.cheer(n, true))),
      h("ol.streak__week",
        Streak.week(0).map((d) => {
          const wd = Streak.WEEKDAY[d.date.getDay()];
          return h("li.streak__day" + (d.on ? ".is-on" : "") + (d.frozen ? ".is-frozen" : "") + (d.today ? ".is-today" : "") + (d.future ? ".is-future" : ""), {
            "aria-label": `${wd}요일 ${d.on ? "출석" : d.frozen ? "정지권" : "미출석"}`,
          }, h("span.streak__dot", d.on ? icon("check", 14) : wd));
        })),
      Badges.nextRow());   // 다음 연속 학습 뱃지까지 (js/badges.js)
  }

  /** 출석 잔디 (최근 15주) + 포인트 · 스트릭 정지권 (js/progress.js). 진하기 = 그날 통과한 개념 수 */
  const DOW = ["일", "월", "화", "수", "목", "금", "토"];
  function grassCard() {
    const cols = Progress.grass(15);
    const months = cols.map((col, i) => {
      const first = col.find((c) => c.day.endsWith("-01") || (i === 0 && c === col[0]));
      return h("span.grass__m", first ? Number(first.day.slice(5, 7)) + "월" : "");
    });
    const cell = (c) => h("span.grass__c" + (c.future ? ".is-future" : c.frozen ? ".is-frozen" : ".l" + c.level), {
      title: c.future ? "" : `${c.day} · ${c.frozen ? "정지권으로 쉼" : c.active ? `출석 · 통과 ${c.passed}개` : "쉼"}`,
    });
    return h("section.card.grass-card", { "aria-label": "출석 잔디" },
      h("div.grass-card__head",
        h("div.grass-streak", h("p", h("strong", "출석 잔디")),
          Progress.freezes ? h("span.chip.chip--freeze", { title: "스트릭 정지권" }, "❄ " + Progress.freezes) : null),
        h("a.points", { href: "#/shop", "aria-label": "상점 가기" }, h("strong", Progress.points.toLocaleString()), h("span", "P"), icon("arrow", 16))),
      h("div.grass", { role: "img", "aria-label": "최근 15주 출석" },
        h("div.grass__dow", DOW.map((d, i) => h("span", i % 2 ? d : ""))),
        h("div.grass__body",
          h("div.grass__months", months),
          h("div.grass__cols", cols.map((col) => h("div.grass__col", col.map(cell)))))),
      h("div.grass-card__foot",
        h("span.grass__legend", "적음", [1, 2, 3, 4].map((l) => h("span.grass__c.l" + l)), "많음",
          h("span.grass__c.is-frozen", { style: { marginLeft: "10px" } }), "정지권"),
        h("span.form-hint", Progress.ATTENDANCE === "explain" ? "설명을 제출한 날이 출석이에요" : "앱을 연 날이 출석이에요")));
  }

  function stats(res) {
    return h("section.stats",
      h("article.card.stat.stat--blue",
        h("span.stat__icon.stat__icon--solid", icon("target", 22)),
        h("p.stat__value", h("strong", res && res.overall != null ? Math.round(res.overall) : "–"), h("span", "%")),
        h("p.stat__label", "평균 이해도")),
      h("article.card.stat",
        h("span.stat__icon", icon("check", 22)),
        h("p.stat__value", h("strong", res ? res.n_passed : "–"), h("span", res ? "/ " + res.n_total : "")),
        h("p.stat__label", "통과한 개념")));
  }

  function emptyAssignment() {
    return h("section.card.assignment.assignment--empty", { "aria-label": "과제 없음" },
      h("h2", "아직 과제가 없어요"),
      h("p.assignment__meta", ".py · .ipynb 파일을 올리면 개념을 나눠서 레슨을 만들어 줘요."),
      h("div.assignment__bottom",
        h("span.pill.pill--soft", "시작 전"),
        h("a.round-btn", { href: "#/upload", "aria-label": "과제 올리기" }, icon("upload", 22))));
  }

  /** opts.stats: 데스크탑 큰 카드처럼 평균 이해도·통과 수를 카드 안에 함께 보여 줌 */
  function assignment(job, res, opts = {}) {
    const concepts = [...(job.concepts || [])].sort((a, b) => a.order - b.order);
    const byId = Object.fromEntries((res ? res.concepts : []).map((c) => [c.id, c]));
    const busy = PROCESSING.includes(job.status);
    const segs = concepts.length
      ? concepts.map((c) => {
          const r = byId[c.id];
          const cls = r && r.passed ? ".is-pass" : r && r.score != null ? ".is-try" : c.status !== "ok" ? ".is-wait" : "";
          return h("span.seg" + cls, { title: c.name });
        })
      : [h("span.seg.is-wait"), h("span.seg.is-wait"), h("span.seg.is-wait")];
    const allDone = res && res.n_total > 0 && res.n_passed === res.n_total;
    const status = job.status === "failed" ? "실패" : busy ? LABEL.stage[job.status] + " 중" : allDone ? "완료" : "진행 중";
    return h("section.card.assignment", { "aria-label": "학습 중인 과제" },
      h("div.assignment__top",
        h("span.chip", job.goal_label || LABEL.goal[job.goal] || ""),
        h("span.chip", job.scope_label || "")),
      h("h2", job.title || "제목 만드는 중…"),
      h("p.assignment__meta", concepts.length ? concepts.map((c) => c.name).join(" · ") : busy ? "개념을 찾고 있어요…" : ""),
      h("div.assignment__concepts", segs),
      opts.stats ? h("div.assignment__stats",
        h("div.mini-stat",
          h("strong", res && res.overall != null ? Math.round(res.overall) : "–", h("small", "%")),
          h("span", "평균 이해도")),
        h("div.mini-stat",
          h("strong", res ? res.n_passed : "–", h("small", res ? " / " + res.n_total : "")),
          h("span", "통과한 개념"))) : null,
      h("div.assignment__bottom",
        h("span.pill.pill--soft" + (busy ? ".is-busy" : ""), busy ? UI.spinner(status) : status),
        h("a.round-btn", { href: "#/job/" + encodeURIComponent(job.job_id), "aria-label": "과제 열기" }, icon("open", 22))));
  }

  function cta(job, next, task, pet) {
    if (!job) {
      return h("a.cta", { href: "#/upload", "aria-label": "과제 올리기" },
        h("h2", "과제", h("br"), "올리기"),
        h("p.cta__prompt", "파일을 올리거나 코드를 붙여 넣으면 돼요."),
        h("span.cta__btn", icon("arrow", 22)));
    }
    if (!next) {
      return h("a.cta", { href: `#/job/${encodeURIComponent(job.job_id)}/results` },
        h("h2", "결과", h("br"), "보기"),
        h("p.cta__prompt", PROCESSING.includes(job.status) ? "레슨이 준비되면 바로 시작할 수 있어요." : "모든 개념을 통과했어요! 복습 목록을 볼까요?"),
        h("span.cta__btn", icon("arrow", 22)));
    }
    return h("a.cta", { href: `#/job/${encodeURIComponent(job.job_id)}/c/${encodeURIComponent(next.id)}` },
      h("h2", pet ? "학습메이트에게" : "직접", h("br"), "설명하기"),
      h("p.cta__prompt", task ? ["“", UI.inline(task), "”"] : next.name),
      h("span.cta__btn", icon("arrow", 22)));
  }

  // ── 데이터: 현재 과제와 결과, 다음에 설명할 개념 ──
  async function load() {
    const brief = await pickJob();
    if (!brief) return { job: null };
    const job = await API.jobs.get(brief.job_id);
    const res = job.concepts.length ? await API.jobs.results(job.job_id) : null;
    const byId = Object.fromEntries((res ? res.concepts : []).map((c) => [c.id, c]));
    const next = [...job.concepts].sort((a, b) => a.order - b.order).find((c) => c.status === "ok" && !(byId[c.id] && byId[c.id].passed));
    const detail = next ? await API.concept.get(job.job_id, next.id).catch(() => null) : null;
    const busy = PROCESSING.includes(job.status);
    const allDone = !!(res && res.n_total > 0 && res.n_passed === res.n_total);
    const la = detail && detail.last_attempt;
    const greet = la && la.followup && la.round === 1
      ? la.followup.question
      : busy ? Pet.line("home.busy")
      : job.status === "failed" ? Pet.line("home.failed")
      : next ? Pet.line("home.next", { concept: next.name })
      : Pet.line("home.allDone");
    return { job, res, byId, next, detail, busy, allDone, greet };
  }

  const heroPill = (d) => !d.job ? "시작 전" : d.busy ? "준비 중" : d.job.status === "failed" ? "확인 필요" : d.allDone ? "모두 통과" : "학습 중";

  // 생성 중이면 몇 초마다 확인해서, 단계나 준비된 개념 수가 바뀌었을 때만 조용히 다시 그린다
  function watch(job) {
    const sig = (j) => j.status + ":" + j.concepts.filter((c) => c.status === "ok").length + ":" + j.title;
    const before = sig(job);
    let stop = false;
    const t = setInterval(async () => {
      const j = await API.jobs.get(job.job_id).catch(() => null);
      if (!stop && j && sig(j) !== before) { stop = true; App.rerender(true); }
    }, 3000);
    return () => { stop = true; clearInterval(t); };
  }

  // ── 모바일 ──
  async function mobile(root, pet) {
    const hero = h("section.hero",
      pet ? h("h1", Pet.josa(Pet.NAME, "에게"), h("br"), "과제 설명해볼까?") : h("h1", "과제, 직접", h("br"), "설명해볼까?"),
      h("span.pill.pill--solid", "학습 중"));
    const pc = pet ? petCard() : null;
    if (pc) pc.say(Pet.line("home.noJob"), true);
    // 과제 올리기 카드는 데스크탑과 같은 것을 스트릭 아래에. 데이터를 받은 뒤에도 같은 요소를 다시 써서 입력 중인 코드가 유지된다
    const up = uploadCard();
    UI.put(root, hero, pc ? pc.card : null, streakCard(), grassCard(), up, stats(null), h("div.skeleton.skeleton--card"));

    const d = await load();
    hero.lastChild.textContent = heroPill(d);
    if (!d.job) {
      UI.replace(root, hero, pc ? pc.card : null, streakCard(), grassCard(), up, stats(null), emptyAssignment());
      pc && pc.say(Pet.line("home.empty"), true);
      pc && pc.setLines(Pet.lines("home.emptyTaps"));
      return;
    }
    const { job, res, next, detail, busy, greet } = d;
    UI.replace(root, hero, pc ? pc.card : null, streakCard(), grassCard(), up, stats(res), assignment(job, res), cta(job, next, detail && detail.task, pet));

    if (pc) {
      pc.say(greet, true);
      pc.setLines([...Pet.lines("home.taps"), next ? Pet.line("home.tapNext", { concept: next.name }) : Pet.line("home.tapReview"), greet]);
      if (busy) Pet.mood(pc.card.querySelector(".pet"), "think");
    }
    if (busy) return watch(job);
  }

  // ── 데스크탑 ──
  function deskHero(pet, d) {
    let href = "#/upload", prompt = "파일을 올리거나 코드를 붙여 넣으면 개념별 레슨을 만들어 줘요.", label = "과제 올리기";
    if (d && d.job) {
      const jid = encodeURIComponent(d.job.job_id);
      if (d.next) {
        href = `#/job/${jid}/c/${encodeURIComponent(d.next.id)}`;
        prompt = d.detail && d.detail.task ? ["“", UI.inline(d.detail.task), "”"] : `${d.next.name} 설명하기`;
        label = pet ? `${Pet.josa(Pet.NAME, "에게")} 설명하기` : "설명하기";
      } else {
        href = `#/job/${jid}/results`;
        prompt = d.busy ? "레슨이 준비되면 바로 시작할 수 있어요." : "모든 개념을 통과했어요! 복습 목록을 볼까요?";
        label = "결과 보기";
      }
    }
    const hi = !d ? Pet.line("home.noJob") : !d.job ? Pet.line("home.empty") : d.greet;
    // 캐릭터 자리: 지금 학습메이트 (쓰다듬기 가능)
    let slot = null;
    const hiEl = h("p.dh-hero__hi", { "aria-live": "polite" }, pet ? UI.inline(hi) : "안녕하세요,");
    if (pet) {
      const mate = h("button.pet", { type: "button", "aria-label": `${Pet.NAME} 쓰다듬기` });
      // 쓰다듬으면 제목 위 한 줄이 학습메이트의 대답으로 바뀐다 (말풍선 대신 · 큰 글씨라 잘 보임)
      const taps = Pet.lines(d && d.job ? "home.taps" : "home.emptyTaps");
      Pet.mount(mate, { onPet: () => {
        API.event("pet_tap", { payload: { where: "desk_hero" } });
        hiEl.replaceChildren(...UI.inline(taps[Math.floor(Math.random() * taps.length)]));
        hiEl.classList.remove("is-say"); void hiEl.offsetWidth; hiEl.classList.add("is-say");
      } });
      if (d && d.busy) Pet.mood(mate, "think");
      slot = h("div.char-slot.has-mate", mate);
    }
    return h("section.dh-hero",
      slot,
      h("div.dh-hero__text",
        hiEl,
        h("h1", pet ? `${Pet.josa(Pet.NAME, "에게")} 과제 설명해볼까?` : "과제, 직접 설명해볼까?"),
        h("a.dh-bar", { href, "aria-label": label },
          h("span.dh-bar__text", prompt),
          h("span.dh-bar__btn", icon("arrow", 22)))));
  }

  /**
   * "새 과제 올리기" 카드 — 데스크탑: 캐릭터와 개념 탭 사이 / 모바일: 스트릭 아래 (같은 카드, 크기만 CSS로).
   * 왼쪽 위 폴더 탭으로 [파일 고르기 | 코드 붙여넣기] 를 바꾼다.
   *   파일    → 큰 끌어다 놓기 칸. 고른 파일은 App.handoff 로 올리기 화면에 넘긴다
   *            (화면 어디에 놓아도 받는 것은 app.js 의 전역 드롭)
   *   붙여넣기 → Color Scripter 같은 코드 편집기(js/codepad.js, 이름 기본 Untitled.py, 언제나 .py). "이어서 설정하기"로 코드째 올리기 화면에 넘긴다
 *             노트북(.ipynb) JSON을 붙여 넣으면 파일로 바꿔 올리기 화면의 파일 칸으로 넘긴다
   * 생성 중 폴링으로 홈이 다시 그려져도 고른 탭과 입력한 코드는 draft 에 남는다.
   */
  const draft = { mode: "file", pad: null }; // pad: 코드 편집기 상태 {name, code}
  const MAX_PASTE = 300000;

  function uploadCard() {
    const input = h("input", { type: "file", accept: ".py,.ipynb", class: "sr-only", id: "homeFile" });
    input.addEventListener("change", () => {
      const file = input.files[0];
      if (file) { App.handoff({ file }); App.go("#/upload"); }
    });

    const drop = h("label.dh-drop", { for: "homeFile" },
      h("span.dh-drop__icon", icon("upload", 34)),
      h("strong.dh-drop__title", "새 과제 올리기"),
      h("span.dh-drop__desc", UI.desk.matches ? "파일을 끌어다 놓거나 눌러서 고르세요. 화면 어디에 놓아도 받아요." : "눌러서 .py · .ipynb 파일을 고르세요."),
      h("span.dh-drop__chips", h("span.chip", ".py"), h("span.chip", ".ipynb"), h("span.chip", "최대 20MB")));
    // 놓기 자체는 app.js 전역 드롭이 받는다. 여기서는 위에 올라왔을 때 강조만 (preventDefault 하지 않음)
    drop.addEventListener("dragenter", () => drop.classList.add("is-over"));
    ["dragleave", "drop"].forEach((t) => drop.addEventListener(t, () => drop.classList.remove("is-over")));

    // 코드 붙여넣기 = Color Scripter 같은 코드 편집기 (js/codepad.js). 다 쓰면 코드째 올리기 화면에 넘겨 목표·범위만 고른다
    // 노트북(.ipynb) 내용을 붙여 넣으면 코드로 넣지 않고 파일로 올리기 화면에 넘긴다 (거기서 한 번 확인)
    const nb = CodePad.editor({
      ...(draft.pad || {}), max: MAX_PASTE,
      onChange: (st) => { draft.pad = st; sync(); },
      onFile: (file) => { App.handoff({ file }); App.go("#/upload"); },
    });
    const next = h("button.btn.btn--primary", { type: "button" }, "이어서 설정하기", icon("arrow", 20));
    const sync = () => { next.disabled = nb.isEmpty(); };
    next.onclick = () => {
      if (nb.isEmpty()) return;
      App.handoff({ mode: "paste", pad: nb.state() });
      draft.pad = null;
      App.go("#/upload");
    };
    sync();
    const paste = h("div.dh-paste", nb.el, h("div.dh-paste__foot", h("span.dh-paste__hint", "Tab 들여쓰기 · 파일 이름은 눌러서 바꿔요"), next));

    const body = h("div.dh-upload__body");
    const tabFile = h("button.dh-ftab", { type: "button", role: "tab" }, icon("file", 16), "파일 고르기");
    const tabPaste = h("button.dh-ftab", { type: "button", role: "tab" }, icon("paste", 16), "코드 붙여넣기");
    const show = (mode) => {
      draft.mode = mode;
      tabFile.classList.toggle("is-on", mode === "file");
      tabPaste.classList.toggle("is-on", mode === "paste");
      tabFile.setAttribute("aria-selected", String(mode === "file"));
      tabPaste.setAttribute("aria-selected", String(mode === "paste"));
      body.replaceChildren(mode === "file" ? drop : paste);
    };
    tabFile.onclick = () => show("file");
    tabPaste.onclick = () => { show("paste"); nb.focus(); };
    show(draft.mode);

    return h("section.dh-upload", { "aria-label": "새 과제 올리기" },
      input,
      h("div.dh-ftabs", { role: "tablist", "aria-label": "올리는 방법" }, tabFile, tabPaste),
      body);
  }

  const FILTERS = [
    ["all", "전체"],
    ["todo", "남은 개념"],
    ["pass", "통과"],
  ];

  function conceptCard(job, c, r) {
    const ready = c.status === "ok";
    const th = job.pass_threshold || LABEL.threshold[job.goal];
    const href = ready
      ? `#/job/${encodeURIComponent(job.job_id)}/c/${encodeURIComponent(c.id)}`
      : `#/job/${encodeURIComponent(job.job_id)}`;
    const score = r && r.score != null
      ? h("span.score-chip" + (r.passed ? ".is-pass" : ""), Math.round(r.score), h("small", "점"))
      : h("span.tag", ready ? "아직 안 함" : LABEL.bundle[c.status] || "준비 중");
    const kind = c.role ? LABEL.role[c.role] : LABEL.kind[c.kind];
    return h("a.card.dh-concept", { href },
      h("span.dh-concept__no", c.order != null ? String(c.order).padStart(2, "0") : ""),
      h("h3", c.name),
      h("p.dh-concept__sub", kind || "개념", c.summary ? " · " + c.summary : ""),
      h("div.dh-concept__bottom",
        score,
        th ? h("span.dh-concept__meta", `통과 ${th}점`) : null,
        h("span.dh-concept__go", icon("arrow", 20))));
  }

  async function desktop(root, pet) {
    UI.put(root, deskHero(pet, null), uploadCard(), h("div.dh-grid", h("div.skeleton.dh-skel--big"), h("div.skeleton"), h("div.skeleton")));
    const d = await load();
    const hero = deskHero(pet, d);

    if (!d.job) {
      UI.replace(root, hero, uploadCard(),
        h("section.dh-list",
          h("div.dh-list__head", h("h2.dh-list__title", "내 과제")),
          h("div.dh-grid", emptyAssignment(), cta(null))));
      return;
    }
    const { job, res, byId, busy } = d;
    const concepts = [...job.concepts].sort((a, b) => a.order - b.order);
    let filter = "all";
    const grid = h("div.dh-grid");
    const tabs = h("div.dh-tabs", { role: "tablist", "aria-label": "개념 보기" });
    const draw = () => {
      tabs.replaceChildren(...FILTERS.map(([id, name]) => h("button.dh-tab" + (id === filter ? ".is-on" : ""), {
        type: "button", role: "tab", "aria-selected": String(id === filter),
        onclick: () => { filter = id; draw(); },
      }, name)));
      const shown = concepts.filter((c) => {
        const passed = !!(byId[c.id] && byId[c.id].passed);
        return filter === "all" || (filter === "pass" ? passed : !passed);
      });
      UI.replace(grid,
        assignment(job, res, { stats: true }),
        ...shown.map((c) => conceptCard(job, c, byId[c.id])),
        shown.length ? null : h("p.card.dh-none", busy ? "개념을 찾고 있어요…" : filter === "pass" ? "아직 통과한 개념이 없어요." : "남은 개념이 없어요. 모두 통과!"));
    };
    draw();
    UI.replace(root, hero, uploadCard(),
      h("section.dh-list",
        h("div.dh-list__head",
          tabs,
          h("a.chip.chip--link", { href: `#/job/${encodeURIComponent(job.job_id)}/results` }, "결과 · 복습")),
        grid));
    if (busy) return watch(job);
  }

  window.Views.home = async function (root, _params, ctx) {
    const pet = ctx ? ctx.pet : true;
    return UI.desk.matches ? desktop(root, pet) : mobile(root, pet);
  };
})();
