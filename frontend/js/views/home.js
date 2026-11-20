/*
 * 홈 — 현재 과제(마지막으로 연 과제, 없으면 가장 최근 과제)를 보여 준다.
 *
 *   PetCard        펫 + 말풍선(남은 추가 질문 → 다음 개념 인사) + 친밀도   ※ 펫 끈 세션(A/B)에서는 숨김
 *   StatCard ×2    평균 이해도 = results.overall (이미 0~100) / 통과한 개념 = n_passed / n_total
 *   AssignmentCard 과제 제목, 개념 이름, 개념별 막대(통과/시도함/안 함)
 *   ExplainCTA     order순으로 아직 통과 못 한 첫 개념(레슨 준비된 것)의 설명 과제 rubric.task
 */
(function () {
  const { h, icon, store, LABEL, PROCESSING } = UI;
  const BOND_KEY = "otp.bond";

  // ── 친밀도: 쓰다듬기 +1, 개념 통과 +3. 10마다 레벨업 (브라우저에만 저장) ──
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

  function petCard(ctx) {
    const bubble = h("div.bubble", { "aria-live": "polite" });
    const pet = h("button.pet", { "aria-label": "펫 쓰다듬기" });
    const fill = h("div.bond__fill");
    const lv = h("span.bond__lv");
    const renderBond = (v) => {
      lv.textContent = "Lv." + (Math.floor(v / 10) + 1);
      fill.style.width = (v % 10) * 10 + "%";
    };
    renderBond(Bond.get());
    const card = h("section.card.pet-card", { "aria-label": "내 펫" },
      bubble,
      h("div.pet-stage", pet),
      h("div.pet-card__footer",
        h("span.pet-card__name", Pet.NAME),
        h("div.bond", h("span.bond__label", "친밀도"), h("div.bond__bar", fill), lv)));
    let lines = ["헤헤, 간지러워!"];
    function say(text, instant) {
      if (instant) { bubble.replaceChildren(...UI.inline(text)); return; }
      bubble.classList.add("is-changing");
      setTimeout(() => { bubble.replaceChildren(...UI.inline(text)); bubble.classList.remove("is-changing"); }, 180);
    }
    Pet.mount(pet, {
      onPet() {
        renderBond(Bond.add(1));
        say(lines[Math.floor(Math.random() * lines.length)]);
        API.event("pet_tap");
      },
    });
    return { card, say, setLines: (l) => (lines = l) };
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

  function assignment(job, res) {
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
      h("h2", pet ? "펫에게" : "직접", h("br"), "설명하기"),
      h("p.cta__prompt", task ? ["“", UI.inline(task), "”"] : next.name),
      h("span.cta__btn", icon("arrow", 22)));
  }

  window.Views.home = async function (root, _params, ctx) {
    const pet = ctx ? ctx.pet : true;
    const hero = h("section.hero",
      h("h1", "과제, ", pet ? "펫에게" : "직접", h("br"), "설명해볼까?"),
      h("span.pill.pill--solid", "학습 중"));
    const pc = pet ? petCard(ctx) : null;
    if (pc) pc.say("어떤 과제 가져왔어?", true);
    UI.put(root, hero, pc ? pc.card : null, stats(null), h("div.skeleton.skeleton--card"));

    const brief = await pickJob();
    if (!brief) {
      hero.lastChild.textContent = "시작 전";
      UI.replace(root, hero, pc ? pc.card : null, stats(null), emptyAssignment(), cta(null));
      pc && pc.say("과제를 올려주면 같이 공부하자!", true);
      pc && pc.setLines(["과제 기다리는 중~", "파이썬이면 다 좋아!", "헤헤, 간지러워!"]);
      return;
    }

    const job = await API.jobs.get(brief.job_id);
    const res = job.concepts.length ? await API.jobs.results(job.job_id) : null;
    const byId = Object.fromEntries((res ? res.concepts : []).map((c) => [c.id, c]));
    const next = [...job.concepts].sort((a, b) => a.order - b.order).find((c) => c.status === "ok" && !(byId[c.id] && byId[c.id].passed));
    let detail = null;
    if (next) detail = await API.concept.get(job.job_id, next.id).catch(() => null);

    const busy = PROCESSING.includes(job.status);
    const allDone = res && res.n_total > 0 && res.n_passed === res.n_total;
    hero.lastChild.textContent = busy ? "준비 중" : job.status === "failed" ? "확인 필요" : allDone ? "모두 통과" : "학습 중";

    UI.replace(root, hero, pc ? pc.card : null, stats(res), assignment(job, res), cta(job, next, detail && detail.task, pet));

    if (pc) {
      const la = detail && detail.last_attempt;
      const greet = la && la.followup && la.round === 1
        ? la.followup.question
        : busy ? "레슨 만드는 중이야. 조금만 기다려 줘!"
        : job.status === "failed" ? "앗, 과제를 읽다가 문제가 생겼어…"
        : next ? `오늘은 ${next.name} 같이 볼래?`
        : "다 통과했어! 최고야 🎉";
      pc.say(greet, true);
      pc.setLines(["헤헤, 간지러워!", "설명 들을 준비 됐어!", next ? `${next.name} 나한테 알려줘~` : "복습도 같이 하자!", "같이 하면 금방이야!", greet]);
      if (busy) Pet.mood(pc.card.querySelector(".pet"), "think");
    }

    // 생성 중이면 몇 초마다 확인해서, 단계나 준비된 개념 수가 바뀌었을 때만 조용히 다시 그린다
    if (busy) {
      const sig = (j) => j.status + ":" + j.concepts.filter((c) => c.status === "ok").length + ":" + j.title;
      const before = sig(job);
      let stop = false;
      const t = setInterval(async () => {
        const j = await API.jobs.get(job.job_id).catch(() => null);
        if (!stop && j && sig(j) !== before) { stop = true; App.rerender(true); }
      }, 3000);
      return () => { stop = true; clearInterval(t); };
    }
  };
})();
