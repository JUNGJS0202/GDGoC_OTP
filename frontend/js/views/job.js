/*
 * 과제 화면 — GET /api/jobs/:id (+ 개념이 있으면 /results 로 점수)
 *   생성 중: 단계 진행(progress.stages), 대기 순번, 펫 "생각 중"
 *   개념 목록: 준비되는 대로 열림 (status: pending/generating/regenerating/ok/failed)
 *   실패: error.message + 다시 시도 (POST /retry), 삭제 (DELETE)
 *   생성 중이거나 개념이 아직 만들어지는 중이면 2.5초마다 조용히 다시 그린다.
 */
(function () {
  const { h, icon, LABEL, PROCESSING, BUNDLE_BUSY } = UI;
  const SHOWN = ["queued", "validating", "parsing", "chunking", "extracting", "generating"];

  function progress(job, ctx) {
    const stages = job.progress.stages.filter((s) => SHOWN.includes(s.id));
    const failed = job.status === "failed";
    const doneN = stages.filter((s) => s.state === "done").length;
    const nOk = job.concepts.filter((c) => c.status === "ok").length;
    const pct = failed ? 100 : job.status === "generating" && job.concepts.length
      ? Math.round(((5 + nOk / job.concepts.length) / 6) * 100)
      : Math.round((doneN / stages.length) * 100);
    const petEl = ctx.pet ? h("div.progress__pet") : null;
    if (petEl) { Pet.mount(petEl); Pet.mood(petEl, failed ? "sad" : "think"); }
    const msg = failed ? "만들다가 멈췄어요"
      : job.queue_position ? `앞에 ${job.queue_position - 1 > 0 ? job.queue_position - 1 + "개 과제가 있어요" : "곧 시작해요"}`
      : job.status === "generating" ? `레슨 만드는 중 · ${nOk}/${job.concepts.length}`
      : LABEL.stage[job.status] + " 중…";
    return h("section.card.progress" + (failed ? ".is-failed" : ""), { "aria-label": "생성 진행" },
      h("div.progress__head",
        petEl,
        h("div",
          h("p.progress__msg", msg),
          h("p.progress__sub", failed ? "" : "다 만들어진 개념부터 바로 공부할 수 있어요."))),
      h("div.bar", { role: "progressbar", "aria-valuenow": pct, "aria-valuemin": 0, "aria-valuemax": 100 },
        h("div.bar__fill", { style: { width: pct + "%" } })),
      h("ol.steps", stages.map((s) => h("li.step.is-" + s.state,
        h("span.step__dot", s.state === "done" ? icon("check", 12) : s.state === "failed" ? icon("x", 12) : null),
        h("span.step__name", LABEL.stage[s.id])))));
  }

  function errorCard(job, onRetry) {
    const retry = h("button.btn.btn--primary", { type: "button" }, icon("refresh", 18), "다시 시도");
    retry.onclick = () => UI.busy(retry, "요청 중…", onRetry);
    return h("section.card.notice.notice--error",
      h("div.notice__icon", icon("warn", 22)),
      h("div",
        h("strong", "과제를 처리하지 못했어요"),
        h("p", job.error ? job.error.message : "알 수 없는 오류예요."),
        job.error && ["E_UNSUPPORTED_TYPE", "E_EMPTY", "E_BINARY", "E_DECODE", "E_IPYNB_INVALID", "E_TOO_LARGE"].includes(job.error.code)
          ? h("a.btn.btn--ghost", { href: "#/upload" }, "다른 파일 올리기")
          : retry));
  }

  function conceptRow(job, c, r) {
    const ready = c.status === "ok";
    const busy = BUNDLE_BUSY.includes(c.status);
    const right = ready
      ? r && r.score != null
        ? h("span.score-chip" + (r.passed ? ".is-pass" : ""), Math.round(r.score), h("small", "점"))
        : h("span.go", icon("arrow", 18))
      : busy ? UI.spinner() : h("span.tag.tag--bad", "실패");
    const tags = [
      c.role ? h("span.tag" + (c.role === "task" ? ".tag--task" : ""), LABEL.role[c.role]) : null,
      !c.role && c.kind === "todo" ? h("span.tag.tag--task", LABEL.kind.todo) : null,
      r && r.check === "looks_correct" ? h("span.tag.tag--ok", "구현 OK") : null,
    ];
    const body = [
      h("span.crow__no" + (r && r.passed ? ".is-pass" : ""), r && r.passed ? icon("check", 16) : c.order),
      h("span.crow__main",
        h("span.crow__name", c.name),
        h("span.crow__sum", busy ? LABEL.bundle[c.status] + "…" : c.summary),
        h("span.crow__tags", tags)),
      h("span.crow__right", right),
    ];
    return ready
      ? h("a.crow", { href: `#/job/${encodeURIComponent(job.job_id)}/c/${encodeURIComponent(c.id)}` }, body)
      : h("div.crow.is-disabled", { "aria-disabled": "true" }, body);
  }

  window.Views.job = async function (root, [id], ctx) {
    UI.store.set("otp.job", id);
    const job = await API.jobs.get(id);
    const res = job.concepts.some((c) => c.status === "ok") ? await API.jobs.results(id).catch(() => null) : null;
    const byId = Object.fromEntries((res ? res.concepts : []).map((c) => [c.id, c]));
    const busy = PROCESSING.includes(job.status);
    const failed = job.status === "failed";
    const someFailed = job.concepts.some((c) => c.status === "failed");
    if (job.status === "ready") App.markSeen(id);

    const retry = async () => {
      try { await API.jobs.retry(id); App.setBell("busy"); App.rerender(true); } catch (e) { UI.showError(e); }
    };
    const del = h("button.btn.btn--text.btn--danger", { type: "button" }, icon("trash", 16), "과제 삭제");
    del.onclick = async () => {
      if (!confirm("이 과제와 학습 기록을 모두 지울까요? 되돌릴 수 없어요.")) return;
      await UI.busy(del, "지우는 중…", async () => {
        try {
          await API.jobs.remove(id);
          if (UI.store.get("otp.job") === id) UI.store.del("otp.job");
          UI.toast("과제를 지웠어요.");
          App.go("#/jobs");
        } catch (e) { UI.showError(e); }
      });
    };

    const nPass = res ? res.n_passed : 0;
    const head = h("section.page-head",
      h("div.chips",
        h("span.chip", job.goal_label + " · " + job.pass_threshold + "점"),
        h("span.chip", job.scope_label || "")),
      h("h1", job.title || "제목 만드는 중…"),
      job.concepts.length ? h("p", `개념 ${job.concepts.length}개 · 통과 ${nPass}개`) : null);

    const notes = [job.scope_note, ...(job.notes || [])].filter(Boolean);
    UI.put(root, 
      head,
      busy || failed ? progress(job, ctx) : null,
      failed ? errorCard(job, retry) : null,
      notes.length ? h("section.notice", h("div.notice__icon", icon("bulb", 20)), h("div", notes.map((n) => h("p", n)))) : null);

    if (job.concepts.length) {
      const list = h("section.card.clist", { "aria-label": "개념 목록" },
        h("div.clist__head", h("h2", "개념"), h("span", "순서대로 공부하면 좋아요")),
        [...job.concepts].sort((a, b) => a.order - b.order).map((c) => conceptRow(job, c, byId[c.id])));
      UI.put(root, list);
    }

    const actions = h("div.row-btns",
      res && res.n_attempted ? h("a.btn.btn--primary", { href: `#/job/${encodeURIComponent(id)}/results` }, icon("chart", 18), "결과 보기") : null,
      !busy && !failed && someFailed ? h("button.btn.btn--ghost", { type: "button", onclick: (e) => UI.busy(e.currentTarget, "요청 중…", retry) }, icon("refresh", 18), "실패한 개념 다시 만들기") : null);
    if (actions.childNodes.length) UI.put(root, actions);
    UI.put(root, h("div.danger-zone", h("span", "업로드 " + UI.fmtDate(job.created_at)), del));

    const pending = busy || job.concepts.some((c) => BUNDLE_BUSY.includes(c.status));
    if (pending) {
      const t = setTimeout(() => App.rerender(true), 2500);
      return () => clearTimeout(t);
    }
  };
})();
