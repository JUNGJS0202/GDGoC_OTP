/*
 * 과제 올리기 — POST /api/jobs (multipart)
 *   파일(.py / .ipynb) 또는 코드 붙여넣기(Color Scripter 같은 코드 편집기, js/codepad.js, 언제나 .py), 학습 목표(goal), 학습 범위(scope), 과제 안내문(instructions)
 *   성공하면 #/job/:id 로 가서 생성 진행을 보여 준다.
 *   고른 파일은 카드 오른쪽 위 X 로, 붙여 넣은 코드는 편집기 머리의 휴지통으로 지운다.
 *   서버가 거절하면 오류의 field(file · code · instructions)에 해당하는 칸에 빨간 테두리 + 문구.
 */
(function () {
  const { h, icon } = UI;
  const MAX_PY = 2 * 1024 * 1024;
  const MAX_IPYNB = 20 * 1024 * 1024;
  const MAX_PASTE = 300000;
  const MAX_INSTR = 20000;

  const GOALS = [
    { id: "flow", name: "흐름만 이해", desc: "큰 흐름만 잡아요", th: 50 },
    { id: "explain", name: "설명할 수 있게", desc: "남에게 설명할 수 있을 만큼", th: 70 },
    { id: "exam", name: "시험 대비", desc: "세부까지 꼼꼼하게", th: 85 },
  ];
  const SCOPES = [
    { id: "full", emoji: "📄", name: "파일 전체", desc: "코드 전체를 개념별로 공부해요" },
    { id: "solve", svg: "todo", name: "과제 해결에 필요한 것만", desc: "TODO를 푸는 데 필요한 개념만 골라요" },
  ];

  // 할 일 목록 아이콘 (코드에 고정된 SVG 문자열): 체크박스 3줄 + 줄글, 가운데 줄은 체크됨
  const TODO_SVG = `<svg viewBox="0 0 32 32" width="30" height="30" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <rect x="2.5" y="2.5" width="7" height="7" rx="1.6"/><path d="M14 4.5h15.5M14 8.5h10"/>
    <rect x="2.5" y="12.5" width="7" height="7" rx="1.6"/><path d="M4.4 15.8l2.3 2.4 5.6-7.4" stroke-width="2.6"/><path d="M14 14.5h13M14 18.5h10"/>
    <rect x="2.5" y="22.5" width="7" height="7" rx="1.6"/><path d="M14 24.5h13M14 28.5h15.5"/></svg>`;

  /** 라디오 카드 묶음 */
  function choice(name, items, value, render) {
    const wrap = h("div.choices", { role: "radiogroup" });
    for (const it of items) {
      const input = h("input", { type: "radio", name, value: it.id, checked: it.id === value, class: "sr-only" });
      wrap.append(h("label.choice", input, render(it)));
    }
    return wrap;
  }

  const fmtSize = (n) => (n < 1024 ? n + "B" : n < 1048576 ? (n / 1024).toFixed(1) + "KB" : (n / 1048576).toFixed(1) + "MB");

  window.Views.upload = function (root, _params, ctx) {
    let mode = "file";
    let file = null;
    // 홈(데스크탑)의 새 과제 올리기 카드나 화면 어디엔가 놓은 파일 · 붙여 넣은 코드 (편집기를 만들기 전에 꺼낸다)
    const ho = App.takeHandoff();

    // ── 파일 / 붙여넣기 전환 ──
    const segFile = h("button.seg-btn.is-on", { type: "button", "aria-pressed": "true" }, icon("file", 18), "파일 올리기");
    const segPaste = h("button.seg-btn", { type: "button", "aria-pressed": "false" }, icon("paste", 18), "코드 붙여넣기");
    const setMode = (m) => {
      mode = m;
      segFile.classList.toggle("is-on", m === "file");
      segPaste.classList.toggle("is-on", m === "paste");
      segFile.setAttribute("aria-pressed", String(m === "file"));
      segPaste.setAttribute("aria-pressed", String(m === "paste"));
      dropWrap.hidden = m !== "file";
      paste.hidden = m !== "paste";
      validate();
    };
    segFile.onclick = () => setMode("file");
    segPaste.onclick = () => setMode("paste");

    // ── 파일 드롭존 ──
    const input = h("input", { type: "file", accept: ".py,.ipynb", class: "sr-only", id: "fileInput" });
    const dropTitle = h("strong", "파일을 끌어다 놓거나 눌러서 고르기");
    const dropSub = h("span", ".py · .ipynb (최대 2MB / 20MB)");
    const dropIcon = h("span.drop__icon", icon("upload", 26));
    const drop = h("label.drop", { for: "fileInput" }, input, dropIcon, dropTitle, dropSub);
    // 고른 파일 지우기 (카드 오른쪽 위). label 밖에 둬서 누를 때 파일 고르기 창이 뜨지 않는다
    const clear = h("button.x-btn", { type: "button", hidden: true, "aria-label": "고른 파일 지우기", title: "파일 지우기" }, icon("x", 20));
    clear.onclick = () => { setFile(null); input.focus(); };
    const dropWrap = h("div.drop-wrap", drop, clear);
    function setFile(f) {
      file = null;
      input.value = ""; // 같은 파일을 다시 골라도 change 가 오도록
      drop.classList.remove("has-file", "is-bad");
      clear.hidden = !f;
      if (!f) {
        dropTitle.textContent = "파일을 끌어다 놓거나 눌러서 고르기";
        dropSub.textContent = ".py · .ipynb (최대 2MB / 20MB)";
        dropIcon.replaceChildren(icon("upload", 26));
        return validate();
      }
      const ext = (f.name.match(/\.[^.]+$/) || [""])[0].toLowerCase();
      let bad = "";
      if (ext !== ".py" && ext !== ".ipynb") bad = "지금은 .py, .ipynb 파일만 받아요.";
      else if (f.size > (ext === ".py" ? MAX_PY : MAX_IPYNB)) bad = `파일이 너무 커요 (${fmtSize(f.size)}).`;
      else if (!f.size) bad = "빈 파일이에요.";
      dropTitle.textContent = f.name;
      dropSub.textContent = bad || fmtSize(f.size);
      drop.classList.add(bad ? "is-bad" : "has-file");
      dropIcon.replaceChildren(icon(bad ? "warn" : "file", 26));
      if (!bad) file = f;
      validate();
      if (!bad && ext === ".ipynb") checkNotebook(f);
    }

    // .ipynb는 올리기 전에 한 번 열어 보고 셀 수를 보여 준다 (붙여넣기 칸에 노트북 내용을 붙여 넣은 경우도 여기로 온다)
    let checking = 0;
    async function checkNotebook(f) {
      const my = ++checking;
      dropSub.textContent = fmtSize(f.size) + " · 노트북 확인 중…";
      let info = null;
      try {
        const nbj = JSON.parse(await f.text());
        const cells = Array.isArray(nbj.cells) ? nbj.cells
          : Array.isArray(nbj.worksheets) && nbj.worksheets[0] && Array.isArray(nbj.worksheets[0].cells) ? nbj.worksheets[0].cells : null;
        if (cells) {
          const filled = cells.filter((c) => c && [].concat(c.source || c.input || []).join("").trim());
          info = { code: filled.filter((c) => (c.cell_type || "code") === "code").length, text: filled.filter((c) => c.cell_type && c.cell_type !== "code").length };
        }
      } catch { /* 아래에서 형식 오류로 처리 */ }
      if (my !== checking || file !== f) return; // 그 사이에 다른 파일을 골랐으면 무시
      if (!info || !(info.code + info.text)) {
        file = null;
        drop.classList.replace("has-file", "is-bad");
        dropIcon.replaceChildren(icon("warn", 26));
        dropSub.textContent = info ? "내용이 있는 셀이 없어요." : "노트북(.ipynb) 형식이 아니에요.";
        validate();
        return;
      }
      dropSub.textContent = `${fmtSize(f.size)} · 코드 셀 ${info.code}개` + (info.text ? ` · 텍스트 셀 ${info.text}개` : "") + " 확인";
    }

    /** 서버가 이 파일을 거절함 → 파일 칸을 빨갛게, 이유를 그 자리에 */
    function fileRejected(message) {
      file = null;
      drop.classList.remove("has-file");
      drop.classList.add("is-bad");
      dropIcon.replaceChildren(icon("warn", 26));
      dropSub.textContent = message;
      validate();
    }
    input.addEventListener("change", () => setFile(input.files[0]));
    ["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add("is-over"); }));
    ["dragleave", "drop"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.remove("is-over"); }));
    drop.addEventListener("drop", (e) => setFile(e.dataTransfer.files[0]));

    // ── 붙여넣기 ──
    // Color Scripter 같은 코드 편집기 (js/codepad.js). 언제나 .py 로 보낸다 (기본 이름 Untitled.py).
    // 노트북(.ipynb) 내용을 붙여 넣으면 파일로 바꿔 "파일 올리기"로 옮기고 위에서 한 번 확인한다
    const nb = CodePad.editor({
      ...((ho && ho.pad) || {}), max: MAX_PASTE, onChange: () => validate(),
      onFile: (f) => { setMode("file"); setFile(f); },
    });
    const paste = h("div.paste", { hidden: true }, nb.el);

    // ── 목표 · 범위 · 안내문 ──
    const goals = choice("goal", GOALS, "explain", (g) => h("span.choice__body",
      h("span.choice__th", g.th, h("small", "점")),
      h("span.choice__name", g.name),
      h("span.choice__desc", g.desc)));
    goals.classList.add("choices--3");
    // 학습 범위: 좌우 두 칸, 아이콘으로 한눈에 (📄 파일 전체 · 할 일 목록 = TODO만)
    const scopeIcon = (s) => {
      const el = h("span.choice__emoji" + (s.svg ? ".choice__emoji--svg" : ""), { "aria-hidden": "true" }, s.svg ? null : s.emoji);
      if (s.svg === "todo") el.innerHTML = TODO_SVG;
      return el;
    };
    const scopes = choice("scope", SCOPES, "full", (s) => h("span.choice__body.choice__body--icon",
      scopeIcon(s),
      h("span.choice__name", s.name),
      h("span.choice__desc", s.desc)));
    scopes.classList.add("choices--2");
    const instr = UI.textarea({ placeholder: "과제 안내문이나 문제 설명이 있으면 붙여 넣어 주세요 (선택)", max: MAX_INSTR, rows: 3, label: "과제 안내문" });

    const more = h("details.card.form-card.form-more",
      h("summary.form-label", "과제 안내문 추가", h("small", "선택")),
      instr.el);
    const submit = h("button.btn.btn--primary.btn--block", { type: "submit", disabled: true }, "레슨 만들기", icon("arrow", 20));
    const hint = h("p.form-hint");

    function validate() {
      const tooLong = mode === "paste" && !nb.isEmpty() && nb.value().code.length > MAX_PASTE;
      const ok = mode === "file" ? !!file : !nb.isEmpty() && !tooLong;
      submit.disabled = !ok;
      hint.classList.toggle("is-error", tooLong);
      hint.textContent = ok ? "" : mode === "file" ? "파일을 골라 주세요." : tooLong ? "코드가 너무 길어요. 파일로 올려 주세요." : "코드를 붙여 넣어 주세요.";
      UI.invalid(nb.el, tooLong);
      return ok;
    }

    const form = h("form.upload", { novalidate: true },
      h("section.card.form-card",
        h("h3.form-label", "과제"),
        h("div.seg-switch", segFile, segPaste),
        dropWrap, paste),
      // 안내문은 과제(코드)와 짝이라 과제 카드 바로 아래에 둔다
      more,
      h("section.card.form-card",
        h("h3.form-label", "학습 목표", h("small", "통과 점수")),
        goals),
      h("section.card.form-card",
        h("h3.form-label", "학습 범위"),
        scopes),
      h("div.form-submit", hint, submit));

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!validate()) return;
      const fd = new FormData(form);
      await UI.busy(submit, "올리는 중…", async () => {
        try {
          const r = await API.jobs.create({
            file: mode === "file" ? file : null,
            code: mode === "paste" ? nb.value().code : null,
            filename: mode === "paste" ? nb.value().filename : null,
            goal: fd.get("goal"),
            scope: fd.get("scope"),
            instructions: instr.ta.value.trim() || null,
          });
          UI.store.set("otp.job", r.job_id);
          App.setBell("busy");
          App.go("#/job/" + encodeURIComponent(r.job_id));
        } catch (err) {
          // 칸에 속한 오류는 그 칸에 (빨간 테두리 + 문구), 나머지(한도 · 네트워크 · 로그인)는 토스트
          if (err.field === "file" && mode === "file") fileRejected(err.message);
          else if (err.field === "code" && mode === "paste") {
            UI.invalid(nb.el);
            hint.classList.add("is-error");
            hint.textContent = err.message;
            nb.focus();
          } else if (err.field === "instructions") {
            more.open = true;
            UI.invalid(instr.ta);
            instr.ta.focus();
            UI.toast(err.message, "error");
          } else UI.showError(err);
        }
      });
    });

    UI.put(root, 
      h("section.page-head",
        h("h1", "과제 올리기"),
        h("p", ctx && ctx.pet ? `코드를 읽고 개념별 레슨을 만들어 줘요. ${Pet.line("upload.intro")}` : "코드를 읽고 개념별 레슨을 만들어 줘요.")),
      form);
    if (ho && ho.mode === "paste") setMode("paste");
    if (ho && ho.file) setFile(ho.file);
    validate();

    // 이 화면에 있는 동안은 화면 어디에 놓은 파일도 바로 이 폼에 넣는다 (app.js 전역 드롭)
    App.setDropTarget((f) => { setMode("file"); setFile(f); });
    return () => App.setDropTarget(null);
  };
})();
