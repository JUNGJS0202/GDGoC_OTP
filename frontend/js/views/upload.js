/*
 * 과제 올리기 — POST /api/jobs (multipart)
 *   파일(.py / .ipynb) 또는 코드 붙여넣기, 학습 목표(goal), 학습 범위(scope), 과제 안내문(instructions)
 *   성공하면 #/job/:id 로 가서 생성 진행을 보여 준다.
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
    { id: "full", name: "파일 전체", desc: "코드 전체를 개념별로 공부해요" },
    { id: "solve", name: "과제 해결에 필요한 것만", desc: "TODO를 푸는 데 필요한 개념만 골라요" },
  ];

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

    // ── 파일 / 붙여넣기 전환 ──
    const segFile = h("button.seg-btn.is-on", { type: "button", "aria-pressed": "true" }, icon("file", 18), "파일 올리기");
    const segPaste = h("button.seg-btn", { type: "button", "aria-pressed": "false" }, icon("paste", 18), "코드 붙여넣기");
    const setMode = (m) => {
      mode = m;
      segFile.classList.toggle("is-on", m === "file");
      segPaste.classList.toggle("is-on", m === "paste");
      segFile.setAttribute("aria-pressed", String(m === "file"));
      segPaste.setAttribute("aria-pressed", String(m === "paste"));
      drop.hidden = m !== "file";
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
    function setFile(f) {
      file = null;
      drop.classList.remove("has-file", "is-bad");
      if (!f) { dropTitle.textContent = "파일을 끌어다 놓거나 눌러서 고르기"; dropSub.textContent = ".py · .ipynb (최대 2MB / 20MB)"; return validate(); }
      const ext = (f.name.match(/\.[^.]+$/) || [""])[0].toLowerCase();
      let bad = "";
      if (ext !== ".py" && ext !== ".ipynb") bad = "지금은 .py, .ipynb 파일만 받아요.";
      else if (f.size > (ext === ".py" ? MAX_PY : MAX_IPYNB)) bad = `파일이 너무 커요 (${fmtSize(f.size)}).`;
      else if (!f.size) bad = "빈 파일이에요.";
      dropTitle.textContent = f.name;
      dropSub.textContent = bad || fmtSize(f.size) + " · 다른 파일을 고르려면 다시 누르기";
      drop.classList.add(bad ? "is-bad" : "has-file");
      dropIcon.replaceChildren(icon(bad ? "warn" : "file", 26));
      if (!bad) file = f;
      validate();
    }
    input.addEventListener("change", () => setFile(input.files[0]));
    ["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add("is-over"); }));
    ["dragleave", "drop"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.remove("is-over"); }));
    drop.addEventListener("drop", (e) => setFile(e.dataTransfer.files[0]));

    // ── 붙여넣기 ──
    const code = UI.textarea({ placeholder: "여기에 파이썬 코드를 붙여 넣어 주세요", max: MAX_PASTE, rows: 8, mono: true, label: "코드" });
    const fname = h("input.field.field--line", { type: "text", placeholder: "파일 이름 (선택, 예: hw2.py)", maxLength: 120, "aria-label": "파일 이름" });
    const paste = h("div.paste", { hidden: true }, code.el, fname);
    code.ta.addEventListener("input", validate);

    // ── 목표 · 범위 · 안내문 ──
    const goals = choice("goal", GOALS, "explain", (g) => h("span.choice__body",
      h("span.choice__th", g.th, h("small", "점")),
      h("span.choice__name", g.name),
      h("span.choice__desc", g.desc)));
    goals.classList.add("choices--3");
    const scopes = choice("scope", SCOPES, "full", (s) => h("span.choice__body",
      h("span.choice__name", s.name),
      h("span.choice__desc", s.desc)));
    const instr = UI.textarea({ placeholder: "과제 안내문이나 문제 설명이 있으면 붙여 넣어 주세요 (선택)", max: MAX_INSTR, rows: 3, label: "과제 안내문" });

    const submit = h("button.btn.btn--primary.btn--block", { type: "submit", disabled: true }, "레슨 만들기", icon("arrow", 20));
    const hint = h("p.form-hint");

    function validate() {
      const ok = mode === "file" ? !!file : code.ta.value.trim().length > 0;
      submit.disabled = !ok;
      hint.textContent = ok ? "" : mode === "file" ? "파일을 골라 주세요." : "코드를 붙여 넣어 주세요.";
      return ok;
    }

    const form = h("form.upload", { novalidate: true },
      h("section.card.form-card",
        h("h3.form-label", "과제"),
        h("div.seg-switch", segFile, segPaste),
        drop, paste),
      h("section.card.form-card",
        h("h3.form-label", "학습 목표", h("small", "통과 점수")),
        goals),
      h("section.card.form-card",
        h("h3.form-label", "학습 범위"),
        scopes),
      h("details.card.form-card.form-more",
        h("summary.form-label", "과제 안내문 추가", h("small", "선택")),
        instr.el),
      h("div.form-submit", hint, submit));

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!validate()) return;
      const fd = new FormData(form);
      await UI.busy(submit, "올리는 중…", async () => {
        try {
          const r = await API.jobs.create({
            file: mode === "file" ? file : null,
            code: mode === "paste" ? code.ta.value : null,
            filename: mode === "paste" ? fname.value.trim() || null : null,
            goal: fd.get("goal"),
            scope: fd.get("scope"),
            instructions: instr.ta.value.trim() || null,
          });
          UI.store.set("otp.job", r.job_id);
          App.setBell("busy");
          App.go("#/job/" + encodeURIComponent(r.job_id));
        } catch (err) {
          UI.showError(err);
        }
      });
    });

    UI.put(root, 
      h("section.page-head",
        h("h1", "과제 올리기"),
        h("p", ctx && ctx.pet ? `${Pet.NAME}가 코드를 읽고 개념별 레슨을 만들어 줄게요.` : "코드를 읽고 개념별 레슨을 만들어 줘요.")),
      form);
    validate();
  };
})();
