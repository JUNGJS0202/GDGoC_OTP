/*
 * 학습 기록 — GET /api/jobs  (로그인한 사용자의 과제 목록)
 *   머리 한 줄은 과제 상태에 맞춰 다음 행동을 권한다 (새 레슨 도착 › 만드는 중 › 이어서 설명하기)
 */
(function () {
  const { h, icon, LABEL, PROCESSING } = UI;

  window.Views.history = async function (root, _p, ctx) {
    const to = ctx.pet ? `${Pet.NAME}에게 ` : "";
    const lead = h("p", `과제를 골라 남은 개념을 ${to}이어서 설명해 보세요.`);
    UI.put(root, h("section.page-head", h("h1", "학습 기록"), lead));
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
    const nNew = jobs.filter((j) => j.status === "ready" && !seen.has(j.job_id)).length;
    if (nNew) lead.textContent = `새 레슨 ${nNew}개가 도착했어요! 열어서 ${to}첫 설명을 들려주세요.`;
    else if (busyAny) lead.textContent = `레슨을 만드는 동안, 준비된 과제부터 ${to}설명해 볼까요?`;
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
