/*
 * 결과 · 복습 — GET /api/jobs/:id/results
 *   overall(0~100, 시도한 개념 평균), n_passed / n_total, solve 요약(과제 해결 모드)
 *   개념별: 최근 시도 점수, 피드백, 빠진 포인트(missing/partial), 복습 목록(review: compressed=한 줄 / full=원문 문장)
 *   weak: 복습 추천 개념 id
 */
(function () {
  const { h, icon, LABEL, fmtLines } = UI;

  function nextStudy(concepts, weak) {
    const ready = concepts.filter((c) => c.status === "ok");
    const practice = ready.filter((c) => c.score != null && !c.passed);
    const missedCore = (c) => c.missing.filter((p) => p.core === true).length;
    const retry = practice.find((c) => missedCore(c)) || practice[0];
    if (retry) {
      const count = missedCore(retry);
      return { concept: retry, action: "개념 보완하기",
        reason: count ? `보완할 핵심 항목이 ${count}개 있어요.` : "최근 설명에서 통과 기준에 닿지 못했어요." };
    }
    const untried = ready.find((c) => c.score == null);
    if (untried) return { concept: untried, action: "다음 레슨 시작하기", reason: "아직 설명을 제출하지 않은 개념이에요." };
    const review = ready.find((c) => weak.includes(c.id));
    if (review) return { concept: review, action: "복습하기", reason: "통과했지만 아직 복습할 항목이 있어요." };
    return null;
  }

  window.Views.results = async function (root, [id], ctx) {
    const [r, src] = await Promise.all([API.jobs.results(id), API.jobs.source(id).catch(() => null)]);
    const link = (cid) => `#/job/${encodeURIComponent(id)}/c/${encodeURIComponent(cid)}`;
    const byId = Object.fromEntries(r.concepts.map((c) => [c.id, c]));
    const all = r.n_total > 0 && r.n_passed === r.n_total;
    const concepts = [...r.concepts].sort((a, b) => (a.order || 0) - (b.order || 0));
    const next = nextStudy(concepts, r.weak);

    UI.put(root, h("section.page-head",
      h("div.chips", h("span.chip", (LABEL.goal[r.goal] || r.goal) + " · " + r.threshold + "점")),
      h("h1", "학습 결과"),
      h("p", r.title || "")));

    // 요약
    let face = null;
    if (ctx.pet) {
      face = h("div.summary__pet");
      Pet.mount(face);
    }
    const summary = h("section.card.summary",
      h("div.summary__ring", UI.ring(r.overall, { size: 132, threshold: r.threshold, label: r.overall == null ? "시도 전" : "평균" }), face),
      h("div.summary__nums",
        h("div", h("strong", r.n_passed), h("span", "/ " + r.n_total), h("small", "통과")),
        h("div", h("strong", r.n_attempted), h("small", "설명한 개념")),
        h("div", h("strong", r.weak.length), h("small", "복습 추천"))),
      r.solve ? h("div.summary__solve",
        h("span", icon("target", 16), `과제 ${r.solve.n_tasks}개 중`),
        h("span", "풀이 계획 통과 ", h("b", r.solve.planned)),
        h("span", "구현 점검 OK ", h("b", r.solve.checked_ok))) : null,
      h("p.summary__msg", r.n_attempted === 0 ? "아직 설명한 개념이 없어요. 첫 개념부터 시작해 볼까요?"
        : all ? "모든 개념을 통과했어요! 🎉" : "평균은 설명을 제출한 개념만으로 계산해요."));
    UI.put(root, summary);
    if (face && all) setTimeout(() => Pet.mood(face, "happy"), 300);
    if (next) {
      UI.put(root, h("section.card.learning-path", { "aria-label": "다음 학습" },
        h("div.learning-path__head",
          h("div", h("span.learning-path__label", "다음 학습"), h("h2", next.concept.name), h("p", next.reason)),
          h("div.learning-path__symbol", { "aria-hidden": "true" }, icon("target", 28))),
        h("a.btn.btn--primary.learning-path__action", { href: link(next.concept.id) }, next.action, icon("arrow", 18))));
    } else if (!all) {
      UI.put(root, h("div.row-btns",
        h("a.btn.btn--ghost", { href: `#/job/${encodeURIComponent(id)}` }, "과제 상태 보기", icon("arrow", 18))));
    }

    // 복습 추천
    if (r.weak.length) {
      UI.put(root, h("section.rels",
        h("div.rel", h("span.rel__label", "복습 추천"),
          r.weak.map((cid) => h("a.chip.chip--link.chip--warn", { href: link(cid) }, byId[cid] ? byId[cid].name : cid)))));
    }

    // 개념별
    const list = h("section.rcards");
    for (const c of concepts) {
      const tried = c.score != null;
      const review = h("div.review", { hidden: true });
      const toggle = tried && c.review.length ? h("button.btn.btn--text", { type: "button", "aria-expanded": "false" }, "복습 노트 펼치기") : null;
      if (toggle) {
        toggle.onclick = () => {
          const open = review.hidden;
          if (open && !review.childNodes.length) {
            review.append(h("ul.review__list", [...c.review].sort((a, b) => Number(b.core === true && b.result !== "met") - Number(a.core === true && a.result !== "met")).map((p) => h("li.rv.rv--" + p.result + (p.mode === "compressed" ? ".is-compact" : ""),
              h("span.rv__mark", icon(p.result === "met" ? "check" : p.result === "partial" ? "half" : "x", 12)),
              h("div",
                h("p", p.core === true ? h("span.tag", "핵심") : null, p.text),
                p.mode === "full" && src ? h("pre.rv__code", src.lines.slice(p.lines[0] - 1, p.lines[1]).join("\n")) : null,
                h("small", fmtLines(p.lines)))))));
          }
          review.hidden = !open;
          toggle.textContent = open ? "복습 노트 접기" : "복습 노트 펼치기";
          toggle.setAttribute("aria-expanded", String(open));
        };
      }
      list.append(h("article.card.rcard" + (c.passed ? ".is-pass" : tried ? ".is-try" : ""),
        h("div.rcard__head",
          h("span.crow__no" + (c.passed ? ".is-pass" : ""), c.passed ? icon("check", 16) : c.order),
          h("div.rcard__title",
            h("h3", c.name),
            h("p", tried ? `${c.try_no}번째 시도${c.hints_used ? ` · 힌트 ${c.hints_used}개` : ""}${c.check ? " · 구현 " + (LABEL.verdict[c.check] || c.check) : ""}`
              : c.status === "ok" ? "아직 설명 전" : LABEL.bundle[c.status])),
          tried ? h("span.score-chip" + (c.passed ? ".is-pass" : ""), Math.round(c.score), h("small", "점")) : null),
        tried ? h("div.bar.bar--thin", h("div.bar__fill", { style: { width: Math.max(2, c.score) + "%" } }), h("i.bar__th", { style: { left: r.threshold + "%" } })) : null,
        c.feedback ? h("p.rcard__fb", c.feedback) : null,
        c.missing.length ? h("ul.miss", c.missing.map((m) => h("li.miss__i.pt--" + m.result, h("b", LABEL.result[m.result]), m.text))) : null,
        h("div.rcard__foot",
          toggle,
          c.status === "ok" ? h("a.btn.btn--ghost.btn--sm", { href: link(c.id) }, tried ? (c.passed ? "다시 보기" : "다시 설명하기") : "설명하기", icon("arrow", 16)) : null),
        review));
    }
    UI.put(root, list);
  };
})();
