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
    const nOk = job.concepts.filter((c) => c.status === "ok").length;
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
      // 단계 표시: 원을 선으로 이은 스텝퍼. 완료 = 채운 원 + 체크, 진행 중 = 테두리 원 + 가운데 점, 남은 단계 = 빈 원.
      // 지나온 구간의 선은 진하게 (각 단계 앞쪽 선 = li::before)
      h("ol.steps", { "aria-label": "생성 단계" }, stages.map((s) => h("li.step.is-" + s.state,
        { "aria-current": s.state === "active" ? "step" : null },
        h("span.step__dot", s.state === "done" ? icon("check", 14) : s.state === "failed" ? icon("x", 14) : null),
        h("span.step__name", LABEL.stage[s.id], h("span.sr-only", { done: " (완료)", active: " (진행 중)", failed: " (실패)", todo: "" }[s.state] || ""))))));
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

  function learningPath(id, concepts, { ready, next, results, nextResult }) {
    if (!ready) return null;
    const passed = results?.n_passed ?? 0;
    const failed = concepts.filter((c) => c.status === "failed").length;
    const waiting = concepts.length - ready - failed;
    const base = `#/job/${encodeURIComponent(id)}`;
    const status = [`준비 ${ready}개`, waiting ? `생성 중 ${waiting}개` : null,
      failed ? `생성 실패 ${failed}개` : null].filter(Boolean).join(" · ");
    return h("section.card.learning-path", { "aria-label": "학습 진행" },
      h("div.learning-path__head",
        h("div",
          next ? h("span.learning-path__label", "다음 개념") : null,
          h("h2", next ? next.name : passed === concepts.length ? "모든 개념을 통과했어요" : "준비된 개념을 통과했어요"),
          h("p", next ? next.summary : status)),
        h("div.learning-path__symbol", { "aria-hidden": "true" }, icon(next ? "target" : "check", 28))),
      h("div.learning-path__progress",
        h("div.learning-path__counts",
          h("strong", results ? `${passed} / ${concepts.length}개 통과` : `${ready} / ${concepts.length}개 준비`),
          next && results ? h("span", status) : null),
        h("div.learning-path__track", { "aria-hidden": "true" },
          h("span", { style: { width: `${100 * (results ? passed : ready) / concepts.length}%` } }))),
      next
        ? h("a.btn.btn--primary.learning-path__action", { href: `${base}/c/${encodeURIComponent(next.id)}` },
            nextResult?.score != null ? "학습 이어가기" : "레슨 시작하기", icon("arrow", 18))
        : h("a.btn.btn--primary.learning-path__action", { href: `${base}/results` }, "학습 결과 보기", icon("arrow", 18)));
  }

  window.Views.job = async function (root, [id], ctx) {
    UI.store.set("otp.job", id);
    const job = await API.jobs.get(id);
    const res = job.concepts.some((c) => c.status === "ok") ? await API.jobs.results(id).catch(() => null) : null;
    const byId = Object.fromEntries((res ? res.concepts : []).map((c) => [c.id, c]));
    const busy = PROCESSING.includes(job.status);
    const failed = job.status === "failed";
    const someFailed = job.concepts.some((c) => c.status === "failed");
    const concepts = [...job.concepts].sort((a, b) => a.order - b.order);
    const ready = concepts.filter((c) => c.status === "ok");
    const next = ready.find((c) => !byId[c.id]?.passed);
    if (job.status === "ready") App.markSeen(id);
    if (failed) App.markFailedSeen(id);

    const retry = async () => {
      try { await API.jobs.retry(id); App.retried(id); App.rerender(true); } catch (e) { UI.showError(e); }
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

    const head = h("section.page-head",
      h("div.chips",
        h("span.chip", job.goal_label + " · " + job.pass_threshold + "점"),
        h("span.chip", job.scope_label || "")),
      h("h1", job.title || "제목 만드는 중…"));

    const notes = [job.scope_note, ...(job.notes || [])].filter(Boolean);
    UI.put(root, 
      head,
      busy || failed ? progress(job, ctx) : null,
      failed ? errorCard(job, retry) : null,
      learningPath(id, concepts, { ready: ready.length, next, results: res, nextResult: next ? byId[next.id] : null }),
      notes.length ? h("section.notice", h("div.notice__icon", icon("bulb", 20)), h("div", notes.map((n) => h("p", n)))) : null);

    if (job.concepts.length) {
      const list = h("section.card.clist", { "aria-label": "개념 목록" },
        h("div.clist__head", h("h2", "개념"), h("span", "순서대로 공부하면 좋아요")),
        concepts.map((c) => conceptRow(job, c, byId[c.id])));
      UI.put(root, list);
    }

    const actions = h("div.row-btns",
      res && res.n_attempted && next ? h("a.btn.btn--primary", { href: `#/job/${encodeURIComponent(id)}/results` }, icon("chart", 18), "결과 보기") : null,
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
