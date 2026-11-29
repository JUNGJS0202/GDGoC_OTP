/*
 * 학습 화면 — GET /api/jobs/:id/concepts/:cid
 *
 *   레슨        lesson.blocks (explain, pitfall, check, requirement, link, code_ref, math, io, tools, approach)
 *               code_ref의 코드는 LLM이 쓰지 않고 원문(GET /source)에서 가져온다.
 *   설명하기    task(=rubric.task) → POST explain → 점수·포인트·피드백 → 추가 질문이 있으면 POST followup (2차)
 *               루브릭 포인트는 채점 전까지 서버가 숨긴다(개수 n_points만 옴).
 *   힌트        n_hints > 0 (todo 개념)일 때. 1회당 penalty_per_hint 점 감점. 받은 힌트 글은 브라우저에 보관
 *   질문하기    POST ask (채점 안 함)
 *   구현 점검   role=task 또는 kind=todo일 때. POST check → ImplCheck (정답 코드는 주지 않음)
 */
(function () {
  const { h, icon, md, LABEL, BUNDLE_BUSY, fmtLines } = UI;
  const MAX_EXPLAIN = 2000;
  const MAX_CODE = 20000;

  // ── 원문 코드 보기 (밝은 배경 + 파이썬 색칠, ipynb는 Colab처럼 셀끼리 묶어서) ──
  // 원문은 한 번만 색칠해 둔다. ipynb(src.cells)는 셀마다 따로: 코드 셀만 파이썬 색, 텍스트 셀은 그대로,
  // "# %% [cell N: …]" 머리줄은 그리지 않고 셀 칸의 경계로 쓴다. 줄 번호는 원문 줄 번호 그대로(채점 근거와 맞춤).
  const painted = new WeakMap();
  function paint(src) {
    if (painted.has(src)) return painted.get(src);
    const rows = [];
    let cellOf = null;
    if (src.cells && src.cells.length) {
      cellOf = [];
      for (const c of src.cells) {
        for (let n = c.start; n <= c.end; n++) cellOf[n] = c;
        const body = src.lines.slice(c.start, c.end); // 머리줄(c.start) 다음 줄부터 c.end까지
        const r = c.type === "code" ? Code.rows(body.join("\n")) : body.map((s) => [{ t: "", s }]);
        r.forEach((row, k) => { rows[c.start + 1 + k] = row; });
      }
    } else {
      Code.rows(src.lines.join("\n")).forEach((row, k) => { rows[k + 1] = row; });
    }
    const p = { rows, cellOf };
    painted.set(src, p);
    return p;
  }

  function codeView(src, range, { context = 1, note } = {}) {
    if (!src || !src.lines) return h("div.code.code--empty", fmtLines(range));
    const [a, b] = range;
    const from = Math.max(1, a - context);
    const to = Math.min(src.lines.length, b + context);
    const p = paint(src);
    const line = (n) => h("span.code__ln" + (n >= a && n <= b ? ".is-hl" : ""),
      h("i", n), h("span", p.rows[n] && p.rows[n].length ? Code.nodes(p.rows[n]) : " "));

    let body;
    if (!p.cellOf) {
      const rows = [];
      for (let n = from; n <= to; n++) rows.push(line(n));
      body = h("pre", h("code", rows));
    } else {
      // 셀마다 한 칸: [n] + 그 셀의 줄들. 셀 사이 빈 줄 · 머리줄은 건너뜀
      const groups = [];
      for (let n = from; n <= to; n++) {
        const c = p.cellOf[n];
        if (!c || n === c.start) continue;
        if (!groups.length || groups[groups.length - 1].cell !== c) groups.push({ cell: c, rows: [] });
        groups[groups.length - 1].rows.push(line(n));
      }
      body = h("div.code__cells", groups.map((g) => h("div.code__cell" + (g.cell.type !== "code" ? ".is-text" : ""),
        h("span.code__cellno", g.cell.type === "code" ? `[${g.cell.index}]` : "텍스트"),
        h("pre", h("code", g.rows)))));
    }
    return h("figure.code" + (p.cellOf ? ".code--nb" : ""),
      h("figcaption", h("span", src.filename || ""), h("span", fmtLines(range))),
      body,
      note ? h("p.code__note", note) : null);
  }

  // ── 레슨 블록 ──
  const CALLOUT = {
    pitfall: ["warn", "주의할 점"],
    check: ["help", "스스로 확인"],
    requirement: ["target", "이 TODO가 요구하는 것"],
    link: ["link", "어디에 쓰이나"],
  };
  function block(b, src) {
    switch (b.type) {
      case "explain":
        return h("div.lb.lb--explain", md(b.text));
      case "pitfall": case "check": case "requirement": case "link": {
        const [ic, label] = CALLOUT[b.type];
        return h("div.lb.callout.callout--" + b.type, h("h3.callout__head", icon(ic, 20), label), md(b.text));
      }
      case "code_ref":
        return h("div.lb", codeView(src, b.lines, { note: b.note }));
      case "math":
        return h("div.lb", UI.math(b.latex, true));
      case "io": {
        const table = (title, rows) => rows && rows.length ? h("div.io",
          h("h4.io__title", title),
          h("table",
            h("thead", h("tr", h("th", "이름"), h("th", "타입"), h("th", "모양"), h("th", "설명"))),
            h("tbody", rows.map((r) => h("tr", h("td", h("code", r.name)), h("td", r.type), h("td", r.shape), h("td", r.desc)))))) : null;
        return h("div.lb.lb--io", h("h3.callout__head", icon("code", 20), "입출력"),
          table("입력", b.inputs), table("출력", b.outputs), b.note ? h("p.io__note", b.note) : null);
      }
      case "tools":
        return h("div.lb.lb--tools", h("h3.callout__head", icon("tool", 20), "쓸 수 있는 도구"),
          h("ul.tools", (b.items || []).map((t) => h("li", h("code", t.name), t.why ? h("span", t.why) : null))),
          b.text ? md(b.text) : null);
      case "approach":
        return h("div.lb.lb--approach", h("h3.callout__head", icon("bulb", 20), "풀이 방향"),
          h("ol.approach", b.steps.map((s) => h("li", s))));
      default:
        return null;
    }
  }

  // ── 펫(또는 학습메이트 없이 쓸 때의 아이콘)이 말하는 카드 ──
  function talk(ctx, label, text, { mood = "idle" } = {}) {
    let face;
    if (ctx.pet) {
      face = h("div.talk__pet");
      Pet.mount(face);
      if (mood !== "idle") Pet.mood(face, mood);
    } else {
      face = h("div.talk__icon", icon("chat", 22));
    }
    const p = h("p.talk__text", UI.inline(text));
    const bubble = h("div.talk__bubble", h("span.talk__label", label), p);
    return { el: h("div.talk", face, bubble), face, bubble, setText: (t) => p.replaceChildren(...UI.inline(t)) };
  }

  // ── 채점 결과 카드 ──
  function followupChanges(attempt) {
    if (attempt.round !== 2 || !attempt.round1_points?.length) return null;
    const before = new Map(attempt.round1_points.map((p) => [p.id, p.result]));
    const rank = { missing: 0, partial: 1, met: 2 };
    const improved = attempt.points.filter((p) => rank[p.result] > rank[before.get(p.id)]);
    return h("section.followup-changes",
      h("h3", icon(improved.length ? "check" : "target", 18),
        improved.length ? `추가 답변으로 ${improved.length}개 항목을 보완했어요` : "추가 답변을 반영했어요"),
      improved.length ? h("ul", improved.map((p) => h("li",
        h("span.followup-changes__point", p.core === true ? h("span.tag", "핵심") : null, p.text),
        h("span.followup-changes__change",
          LABEL.result[before.get(p.id)], " → ", h("strong", LABEL.result[p.result])))))
        : h("p", "채점 항목의 판정은 같아요. 아래 피드백에서 보완할 내용을 확인해 보세요."));
  }

  function resultCard(a, src, goalThreshold) {
    const icons = { met: "check", partial: "half", missing: "x" };
    const priority = (p) => p.core === true ? (p.result === "met" ? 1 : 0) : 2;
    const pts = [...a.points].sort((x, y) => priority(x) - priority(y)).map((p) => {
      const lines = h("button.lines-btn", { type: "button", "aria-expanded": "false" }, fmtLines(p.lines));
      const wrap = h("div.pt__code", { hidden: true });
      lines.onclick = () => {
        const open = wrap.hidden;
        if (open && !wrap.childNodes.length) wrap.append(codeView(src, p.lines, { context: 0 }));
        wrap.hidden = !open;
        lines.setAttribute("aria-expanded", String(open));
      };
      return h("li.pt.pt--" + p.result,
        h("span.pt__icon", icon(icons[p.result], 14)),
        h("div.pt__body",
          h("p.pt__text", p.core === true ? h("span.tag", "핵심") : null, p.category ? h("span.tag", LABEL.category[p.category]) : null, p.text),
          h("p.pt__reason", h("b", LABEL.result[p.result]), " · ", p.reason),
          lines, wrap));
    });
    const mine = h("details.mine",
      h("summary", "내 설명 보기"),
      h("p.mine__label", "설명"), h("p.mine__text", a.round1_text),
      a.round2_text ? [h("p.mine__label", "추가 답변"), h("p.mine__text", a.round2_text)] : null);
    const th = a.threshold ?? goalThreshold;
    return h("section.card.result" + (a.passed ? ".is-pass" : ""), { "aria-label": "채점 결과" },
      h("div.result__top",
        UI.ring(a.score, { threshold: th, size: 104 }),
        h("div.result__sum",
          h("span.pill" + (a.passed ? ".pill--solid" : ".pill--soft"), a.passed ? "통과" : `통과까지 ${Math.max(0, Math.ceil(th - a.score))}점`),
          h("p.result__meta", `${a.try_no}번째 시도`, a.round === 2 ? " · 추가 답변 반영" : "",
            a.hints_used ? ` · 힌트 ${a.hints_used}개 (−${a.hints_used * 10}점)` : ""),
          h("p.result__fb", a.feedback || ""))),
      followupChanges(a),
      h("ul.pts", pts),
      a.misconceptions && a.misconceptions.length
        ? h("div.callout.callout--pitfall", h("div.callout__head", icon("warn", 18), "이런 오해가 보였어요"),
            h("ul", a.misconceptions.map((m) => h("li", m))))
        : null,
      mine);
  }

  // ── 구현 점검 결과 ──
  function checkCard(r) {
    const st = { ok: ["check", "ok"], issue: ["x", "bad"], unknown: ["help", "unk"] };
    return h("div.check-res.check-res--" + r.verdict,
      h("div.check-res__head",
        h("strong", LABEL.verdict[r.verdict] || r.verdict),
        h("span.tag" + (r.syntax_ok ? ".tag--ok" : ".tag--bad"), r.syntax_ok ? "문법 OK" : "문법 오류")),
      !r.syntax_ok || r.syntax ? h("p.check-res__syntax", r.syntax) : null,
      !r.llm_ok ? h("p.check-res__warn", icon("warn", 14), " AI 점검에 실패해서 문법만 확인했어요.") : null,
      h("ul.checklist", r.items.map((it) => h("li.ci.ci--" + st[it.status][1],
        h("span.ci__icon", icon(st[it.status][0], 13)),
        h("div",
          h("p", it.category ? h("span.tag", LABEL.category[it.category]) : null, it.text),
          it.comment ? h("p.ci__comment", it.comment) : null)))),
      r.issues && r.issues.length ? h("div.issues", h("p.io__title", "그 밖에 볼 것"),
        h("ul", r.issues.map((x) => h("li", x.line ? h("code", x.line + "줄") : null, " ", x.text)))) : null,
      r.next_step ? h("p.next-step", icon("arrow", 14), " ", r.next_step) : null);
  }

  window.Views.learn = async function (root, [id, cid], ctx) {
    UI.store.set("otp.job", id);
    const [job, d, src] = await Promise.all([
      API.jobs.get(id),
      API.concept.get(id, cid),
      API.jobs.source(id).catch(() => null),
    ]);
    const c = d.concept;
    const ordered = [...job.concepts].sort((a, b) => a.order - b.order);
    const idx = ordered.findIndex((x) => x.id === cid);
    const link = (x) => `#/job/${encodeURIComponent(id)}/c/${encodeURIComponent(x.id)}`;

    // 머리: 번호 · 종류 + 개념 이름. 한 줄 요약(c.summary)은 레슨 첫 블록(요구하는 것 · 설명)과 겹쳐서
    // 레슨이 아직 없을 때만 보여 준다
    UI.put(root, h("section.page-head",
      h("div.chips",
        h("span.chip.chip--strong", `${c.order} / ${ordered.length}`),
        c.role ? h("span.chip" + (c.role === "task" ? ".chip--task" : ""), LABEL.role[c.role]) : h("span.chip", LABEL.kind[c.kind])),
      h("h1", c.name),
      d.status !== "ok" && c.summary ? h("p", c.summary) : null));

    // 아직 준비 안 된 개념
    if (d.status !== "ok") {
      const busy = BUNDLE_BUSY.includes(d.status);
      const t = talk(ctx, busy ? "레슨 만드는 중" : "만들지 못했어요",
        busy ? "이 개념 레슨을 만들고 있어. 조금만 기다려 줘!" : "이 개념은 레슨을 만들지 못했어요. 과제 화면에서 다시 시도할 수 있어요.",
        { mood: busy ? "think" : "sad" });
      UI.put(root, h("section.card.wait-card", t.el,
        d.fail_reason && d.fail_reason.length ? h("p.wait-card__why", d.fail_reason.join(" · ")) : null,
        h("a.btn.btn--ghost", { href: "#/job/" + encodeURIComponent(id) }, "과제로 돌아가기")));
      if (busy) {
        const tm = setTimeout(() => App.rerender(true), 3000);
        return () => clearTimeout(tm);
      }
      return;
    }

    // 선행/연결 개념
    const rel = [];
    if (d.needs && d.needs.length) rel.push(h("div.rel", h("span.rel__label", "먼저 알면 좋아요"), d.needs.map((x) => h("a.chip.chip--link", { href: link(x) }, x.name))));
    if (d.used_by && d.used_by.length) rel.push(h("div.rel", h("span.rel__label", "여기에 쓰여요"), d.used_by.map((x) => h("a.chip.chip--link", { href: link(x) }, x.name))));
    if (rel.length) UI.put(root, h("section.rels", rel));

    // 레슨 (레슨 제목은 위 개념 이름과 거의 같아서 화면에는 쓰지 않고 읽어 주기용 이름으로만)
    const lesson = h("section.card.lesson", { "aria-label": "레슨: " + (d.lesson.title || c.name) },
      d.lesson.blocks.map((b) => block(b, src)));
    const hasCodeRef = d.lesson.blocks.some((b) => b.type === "code_ref");
    if (!hasCodeRef && src) {
      lesson.append(h("details.src-toggle", h("summary", icon("code", 16), "원문에서 보기"),
        c.ranges.map((r) => codeView(src, r))));
    }
    UI.put(root, lesson);

    // ── 설명하기 ──
    const explainSec = h("section.explain", { id: "explain", "aria-label": "설명하기" });
    UI.put(root, explainSec);
    let hintsUsed = d.hints_used || 0;
    const hintTexts = [...(d.issued_hints || [])];

    function hintItems() {
      return hintTexts.map((text, i) => h("li.hint",
        h("span.hint__lv", d.hint_levels?.[i] || `힌트 ${i + 1}`),
        md(text)));
    }

    function hintBox() {
      if (!d.n_hints) return null;
      const list = h("ol.hints");
      const render = () => {
        list.replaceChildren(...hintItems());
      };
      const btn = h("button.btn.btn--hint", { type: "button" });
      const label = () => {
        const left = d.n_hints - hintsUsed;
        btn.replaceChildren(icon("bulb", 16), left > 0 ? `힌트 받기 · 남은 ${left}개 (−${d.penalty_per_hint}점)` : "힌트를 다 받았어요");
        btn.disabled = left <= 0;
      };
      btn.onclick = () => UI.busy(btn, "힌트 꺼내는 중…", async () => {
        try {
          const r = await API.concept.hint(id, cid);
          if (!r.hint) UI.toast(r.message || "더 줄 힌트가 없어요.");
          if (r.hint && r.hints_used === hintTexts.length + 1) {
            hintTexts.push(r.hint);
            hintsUsed = r.hints_used;
          } else if (r.hints_used !== hintTexts.length) {
            const updated = await API.concept.get(id, cid);
            hintTexts.splice(0, hintTexts.length, ...updated.issued_hints);
            hintsUsed = updated.hints_used;
          }
        } catch (e) { UI.showError(e); }
      }).then(() => { label(); render(); });
      label();
      render();
      return h("div.hint-box", list, btn);
    }

    function writeView(prefill = "", focus = false) {
      const t = talk(ctx, ctx.pet ? Pet.line("learn.taskTitle") : "설명 과제", d.task);
      const area = UI.textarea({ placeholder: ctx.pet ? Pet.line("learn.placeholder") : "내 말로 설명해 보세요", max: MAX_EXPLAIN, rows: 5, value: prefill, label: "설명" });
      const send = h("button.btn.btn--primary", { type: "button" }, ctx.pet ? Pet.line("learn.send") : "제출하기", icon("send", 18));
      const meta = h("p.explain__meta", `채점 기준 ${d.n_points}개 · ${job.pass_threshold}점 이상이면 통과`);
      send.onclick = async () => {
        const text = area.ta.value.trim();
        if (!text) { UI.invalid(area.ta); area.ta.focus(); return UI.toast("설명을 입력해 주세요."); }
        if (ctx.pet) { Pet.mood(t.face, "think"); t.setText(Pet.line("learn.listening")); }
        area.ta.disabled = true;
        await UI.busy(send, "채점 중…", async () => {
          try {
            const a = await API.concept.explain(id, cid, text);
            API.event("explain_submit", { job_id: id, concept_id: cid, payload: { score: a.score, passed: a.passed, len: text.length } });
            showAttempt(a, true);    // 출석 · 보상은 서버가 기록하고 a.reward로 알려 준다
            Badges.check(ctx, a.reward && a.reward.new_badges);   // 연속 학습 뱃지를 새로 받았으면 축하 창 (js/badges.js)
          } catch (e) {
            UI.showError(e);
            if (e.field === "text") UI.invalid(area.ta);
            if (ctx.pet) { Pet.mood(t.face, "idle"); t.setText(d.task); }
          }
        });
        area.ta.disabled = false;
      };
      area.ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) send.click(); });
      explainSec.replaceChildren(h("div.card.task-card", t.el, area.el, starters(area.ta), h("div.task-card__foot", meta, send), hintBox()));
      if (focus) {
        area.ta.focus();
        area.ta.setSelectionRange(prefill.length, prefill.length);
      }
    }

    /**
     * 문장 시작 도우미 — 무엇부터 말할지 막힐 때 누르면 설명 칸에 첫마디를 넣어 준다.
     * 정답을 주지 않고 '설명의 뼈대'(요약 → 이유 → 예시 → 반례 → 코드 연결)만 건네는 스캐폴딩.
     */
    function starters(ta) {
      const STARTERS = ["한마디로 말하면,", "왜냐하면", "예를 들어,", "만약 이게 없다면", "코드에서는"];
      const put = (s) => {
        const at = ta.selectionStart ?? ta.value.length;
        const before = ta.value.slice(0, at);
        const lead = !before || /\s$/.test(before) ? "" : /[.!?]$/.test(before) ? "\n" : " ";
        ta.focus();
        ta.setRangeText(lead + s + " ", at, ta.selectionEnd ?? at, "end");
        ta.dispatchEvent(new Event("input"));
        API.event("starter_used", { job_id: id, concept_id: cid, payload: { starter: s } });
      };
      return h("div.starters", { role: "group", "aria-label": "문장 시작 도우미" },
        h("span.starters__label", "막히면 이렇게 시작해 봐요"),
        STARTERS.map((s) => h("button.starter", { type: "button", onclick: () => put(s) }, s)));
    }

    function followupView(a, onSkip) {
      const t = talk(ctx, ctx.pet ? Pet.line("learn.followTitle") : "추가 질문", a.followup.question);
      const area = UI.textarea({ placeholder: "추가 질문에 답해 주세요", max: MAX_EXPLAIN, rows: 3, label: "추가 답변" });
      const send = h("button.btn.btn--primary", { type: "button" }, "답하기", icon("send", 18));
      const skip = h("button.btn.btn--text", { type: "button" }, "건너뛰기");
      const card = h("div.card.task-card.task-card--follow", t.el, area.el, h("div.task-card__foot", skip, send));
      skip.onclick = () => { card.remove(); onSkip(); };
      send.onclick = async () => {
        const text = area.ta.value.trim();
        if (!text) { UI.invalid(area.ta); area.ta.focus(); return UI.toast("답변을 입력해 주세요."); }
        if (ctx.pet) Pet.mood(t.face, "think");
        await UI.busy(send, "다시 채점 중…", async () => {
          try {
            const a2 = await API.concept.followup(id, cid, text);
            API.event("followup_submit", { job_id: id, concept_id: cid, payload: { score: a2.score, passed: a2.passed } });
            showAttempt(a2, true);
            Badges.check(ctx, a2.reward && a2.reward.new_badges);
          } catch (e) {
            UI.showError(e);
            if (e.field === "text") UI.invalid(area.ta);
            if (ctx.pet) Pet.mood(t.face, "idle");
          }
        });
      };
      area.ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) send.click(); });
      return { card, focus: () => area.ta.focus() };
    }

    function rewardCard(g) {
      if (!g.completion) setTimeout(() => UI.toast(g.capped ? "오늘 받을 수 있는 보상을 다 받았어요 (개념 30개)" : `+${g.points.toLocaleString()}P`), ctx.pet ? 1600 : 0);
      return h("div.card.reward",
        h("div.reward__head", h("span.reward__coin", { "aria-hidden": "true" }, "P"),
          h("p", h("strong", g.capped ? "0" : "+" + g.points.toLocaleString()), "P 받았어요"),
          g.completion ? h("span.chip.chip--strong", `완주 +${g.completion.points.toLocaleString()}P`) : null),
        h("p.reward__why", g.capped ? "오늘 받을 수 있는 보상 30개를 다 받았어요. 내일 또 만나요!" : Reward.describe(g.factors)),
        h("p.reward__total", `보유 ${Progress.points.toLocaleString()}P · 연속 ${g.streakDays}일`, h("a", { href: "#/shop" }, "상점 가기")));
    }

    function showAttempt(a, fresh) {
      const nodes = [];
      // 서버가 준 보상 반영 (출석 · 포인트 · 친밀도 · 뱃지). g = 이 개념을 처음 통과해 받은 보상, 아니면 null (js/progress.js)
      const g = fresh ? Progress.apply(a.reward, id) : null;
      if (ctx.pet && fresh) {
        const t = talk(ctx, Pet.NAME, Pet.line(a.passed ? "learn.passed" : a.followup && a.round === 1 ? "learn.almost" : "learn.confused"),
          { mood: a.passed ? "happy" : "sad" });
        nodes.push(h("div.react", t.el));
        // 처음 통과: 친밀도 +3 (상점 부스터가 남아 있으면 서버가 1회 써서 +6)
        if (g && g.bond) UI.toast(g.bond.boosted ? `💗 부스터 ×2 · 친밀도 +${g.bond.to - g.bond.from} (남은 ${g.bond.boosts_left}회)` : Pet.line("learn.bond"));
      }
      // 보상: 통과한 개념마다 한 번 (학습메이트 없이 쓰는 사용자도 받음). 계산 · 기록은 서버 (backend/app/progress.py)
      if (g) {
        nodes.push(rewardCard(g));
        // 과제 완주(모든 개념 첫 통과): 축하 카드 (js/celebrate.js)
        if (g.completion) setTimeout(() => Celebrate.show(Celebrate.data(job, g, ctx)), ctx.pet ? 1200 : 400);
      }
      nodes.push(resultCard(a, src, job.pass_threshold));
      if (hintTexts.length) {
        nodes.push(h("details.card.fold",
          h("summary", icon("bulb", 16), `받은 힌트 보기 (${hintTexts.length}개)`),
          h("div.fold__body", h("ol.hints", hintItems()))));
      }
      const pending = a.followup && a.round === 1;
      const missingCore = a.points.some((p) => p.core === true && p.result !== "met");
      const again = h(a.passed || pending ? "button.btn.btn--ghost" : "button.btn.btn--primary", { type: "button" },
        icon("refresh", 18), missingCore && !pending ? "핵심 보완해서 다시 설명하기" : "다시 설명하기");
      again.onclick = () => writeView(a.round1_text, true);
      if (pending) {
        const go = h("button.btn.btn--primary", { type: "button" }, "추가 질문에 답하기");
        const followup = followupView(a, () => {
          go.parentElement.remove();
          if (missingCore) again.replaceChildren(icon("refresh", 18), "핵심 보완해서 다시 설명하기");   // 아이콘은 남기고 글자만
          if (!a.passed) again.classList.replace("btn--ghost", "btn--primary");
          again.focus();
        });
        go.onclick = followup.focus;
        nodes.push(h("div.row-btns", go), followup.card);
      }
      const next = ordered.slice(idx + 1).find((x) => x.status === "ok");
      nodes.push(h("div.row-btns", again,
        a.passed && next ? h("a.btn.btn--primary", { href: link(next) }, "다음 개념", icon("arrow", 18)) : null,
        a.passed && !next ? h("a.btn.btn--primary", { href: `#/job/${encodeURIComponent(id)}/results` }, "결과 보기", icon("arrow", 18)) : null));
      explainSec.replaceChildren(...nodes);
      if (fresh) explainSec.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    if (d.last_attempt) showAttempt(d.last_attempt, false);
    else writeView();

    // ── 질문하기 ──
    const chat = h("div.chat");
    const q = h("input.field.field--line", { type: "text", placeholder: "레슨에서 궁금한 점을 물어보세요", maxLength: 2000, "aria-label": "질문" });
    const ask = h("button.icon-btn.icon-btn--primary", { type: "submit", "aria-label": "질문 보내기" }, icon("send", 20));
    const askForm = h("form.ask-form", q, ask);
    askForm.onsubmit = async (e) => {
      e.preventDefault();
      const text = q.value.trim();
      if (!text) return;
      chat.append(h("div.msg.msg--me", text));
      q.value = "";
      const wait = h("div.msg.msg--ai", UI.spinner("답 찾는 중…"));
      chat.append(wait);
      await UI.busy(ask, "", async () => {
        try {
          const r = await API.concept.ask(id, cid, text);
          wait.replaceChildren(md(r.answer));
        } catch (err) {
          wait.replaceChildren(h("span.msg__err", err.message));
          if (!q.value) q.value = text; // 실패하면 질문을 칸에 되돌려 다시 보낼 수 있게
          if (err.field === "text") UI.invalid(q);
        }
      });
    };
    UI.put(root, h("details.card.fold",
      h("summary", icon("chat", 18), "궁금한 점 물어보기", h("small", "채점에는 안 들어가요")),
      h("div.fold__body", chat, askForm)));

    // ── 구현 점검 (TODO) ──
    if (c.role === "task" || c.kind === "todo") {
      const codeArea = UI.textarea({ placeholder: "내가 구현한 코드를 붙여 넣어 주세요", max: MAX_CODE, rows: 8, mono: true, label: "구현 코드" });
      const out = h("div", d.last_check ? checkCard(d.last_check) : null);
      const load = h("button.btn.btn--text", { type: "button" }, icon("code", 16), "원문 TODO 불러오기");
      load.onclick = () => {
        if (!src) return UI.toast("원문을 불러오지 못했어요.");
        codeArea.ta.value = c.ranges.map(([a, b]) => src.lines.slice(a - 1, b).join("\n")).join("\n\n");
        codeArea.ta.dispatchEvent(new Event("input"));
      };
      const run = h("button.btn.btn--primary", { type: "button" }, "점검하기");
      run.onclick = () => UI.busy(run, "점검 중…", async () => {
        if (!codeArea.ta.value.trim()) { UI.invalid(codeArea.ta); return UI.toast("코드를 붙여 넣어 주세요."); }
        try {
          const r = await API.concept.check(id, cid, codeArea.ta.value);
          out.replaceChildren(checkCard(r));
          API.event("impl_check", { job_id: id, concept_id: cid, payload: { verdict: r.verdict } });
        } catch (e) { UI.showError(e); if (e.field === "text") UI.invalid(codeArea.ta); }
      });
      UI.put(root, h("details.card.fold", { open: !!d.last_check },
        h("summary", icon("tool", 18), "구현 점검", h("small", "정답 코드는 알려주지 않아요")),
        h("div.fold__body", codeArea.el, h("div.task-card__foot", load, run), out)));
    }

    // ── 이전 / 다음 ──
    const prev = ordered.slice(0, idx).reverse().find((x) => x.status === "ok");
    const next = ordered.slice(idx + 1).find((x) => x.status === "ok");
    UI.put(root, h("nav.pager", { "aria-label": "개념 이동" },
      prev ? h("a.pager__a", { href: link(prev) }, h("small", "이전"), h("span", prev.name)) : h("span"),
      next ? h("a.pager__a.pager__a--next", { href: link(next) }, h("small", "다음"), h("span", next.name)) : h("span")));
  };
})();
