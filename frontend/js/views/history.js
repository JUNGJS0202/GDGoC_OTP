/*
 * 학습 기록 — GET /api/jobs?session_id=  (이 브라우저 세션의 과제 목록)
 */
(function () {
  const { h, icon, LABEL, PROCESSING } = UI;

  window.Views.history = async function (root, _p, ctx) {
    UI.put(root, h("section.page-head", h("h1", "학습 기록"), h("p", "이 브라우저에서 올린 과제예요.")));
    const jobs = await API.jobs.list();
    if (!jobs.length) {
      let face = null;
      if (ctx.pet) { face = h("div.empty__pet"); Pet.mount(face); }
      UI.put(root, h("section.card.empty",
        face || h("div.empty__icon", icon("file", 28)),
        h("h2", "아직 올린 과제가 없어요"),
        h("p", "첫 과제를 올리면 개념별 레슨을 만들어 줄게요."),
        h("a.btn.btn--primary", { href: "#/upload" }, icon("upload", 18), "과제 올리기")));
      return;
    }
    const seen = new Set(UI.store.get("otp.seen", []));
    const current = UI.store.get("otp.job", null);
    const busyAny = jobs.some((j) => PROCESSING.includes(j.status));
    UI.put(root, h("section.jlist", jobs.map((j) => {
      const busy = PROCESSING.includes(j.status);
      const pct = j.n_concepts ? Math.round((j.n_ok / j.n_concepts) * 100) : 0;
      const isNew = j.status === "ready" && !seen.has(j.job_id);
      return h("a.card.jcard" + (j.job_id === current ? ".is-current" : ""), { href: "#/job/" + encodeURIComponent(j.job_id) },
        h("div.jcard__top",
          h("span.chip", LABEL.goal[j.goal] || j.goal),
          isNew ? h("span.tag.tag--new", "새 레슨") : null,
          j.job_id === current ? h("span.tag", "학습 중") : null,
          h("span.jcard__date", UI.fmtDate(j.created_at))),
        h("h3", j.title || "제목 만드는 중…"),
        h("div.jcard__bottom",
          busy ? UI.spinner(LABEL.stage[j.status] + " 중")
            : j.status === "failed" ? h("span.tag.tag--bad", "실패")
            : h("span.jcard__meta", `개념 ${j.n_concepts}개`),
          h("div.bar.bar--thin", h("div.bar__fill", { style: { width: (j.status === "failed" ? 0 : pct) + "%" } }))));
    })));
    if (busyAny) {
      const t = setTimeout(() => App.rerender(true), 4000);
      return () => clearTimeout(t);
    }
  };
})();
