/*
 * 코드 붙여넣기 편집기 — Color Scripter처럼 밝은 배경 + 줄 번호 + 파이썬 색칠 (홈 데스크탑 · 과제 올리기 화면 공통).
 * 붙여넣기는 언제나 .py 한 파일이다.
 *
 *   맨 위   파일 이름 (기본 "Untitled", 마우스를 올리면 네모 테두리 → 눌러서 바로 고침) + ".py" · 줄 수 · 글자 수 · 휴지통
 *           휴지통 = 코드 전부 지우기 (이름은 그대로). 브라우저 실행 취소에 남겨서 Ctrl+Z 로 되돌릴 수 있다
 *   본문    왼쪽 줄 번호 + 코드. 입력하는 동안에도 색칠 (js/code.js)
 *           Tab = 공백 4칸, Enter = 윗줄 들여쓰기 유지(":"로 끝나면 4칸 더)
 *   노트북  .ipynb 내용(노트북 JSON)을 붙여 넣으면 코드로 넣지 않고 .ipynb 파일로 만들어 onFile 로 넘긴다
 *           (올리기 화면의 "파일 고르기"에서 그 파일을 한 번 확인하고 올림)
 *
 *   const pad = CodePad.editor({ name, code, max, onChange, onFile })
 *   pad.el · pad.value() → {code, filename, chars} · pad.isEmpty() · pad.state() → {name, code} (화면 사이 넘기기용) · pad.focus()
 *
 * 색칠은 투명한 textarea 뒤에 같은 글자를 색칠한 pre 를 겹치는 방식이라,
 * css/app.css 의 .cp__hl / .cp__ta 는 글꼴 · 여백 · 줄바꿈 규칙이 완전히 같아야 한다.
 */
(function () {
  const { h, icon } = UI;
  const DEFAULT_NAME = "Untitled";

  /** 이름에서 확장자를 뗀 부분 (사용자가 .py / .ipynb 를 써 넣어도 .py 하나로 맞춘다) */
  const stem = (n) => String(n || "").trim().replace(/\.(py|ipynb)$/i, "").trim() || DEFAULT_NAME;

  /** 붙여 넣은 글이 노트북(.ipynb) JSON인지 */
  function isNotebookJson(text) {
    const t = String(text || "").trim();
    if (t[0] !== "{") return false;
    try {
      const o = JSON.parse(t);
      return !!o && typeof o === "object" && (Array.isArray(o.cells) || Array.isArray(o.worksheets));
    } catch { return false; }
  }

  function editor({ name = DEFAULT_NAME, code = "", max = 300000, onChange, onFile } = {}) {
    const state = { name: name || DEFAULT_NAME, code: code || "" };

    // ── 파일 이름: 평소엔 글자처럼, 마우스를 올리면 네모 테두리, 누르면 바로 수정 ──
    const nameInput = h("input.cp__name", {
      type: "text", value: state.name, maxLength: 80, spellcheck: false, size: 1,
      "aria-label": "파일 이름", title: "파일 이름 바꾸기",
    });
    const sizer = h("span.cp__sizer", { "aria-hidden": "true" }); // 입력칸 너비 = 글자 너비 (같은 칸에 겹친 안 보이는 글자)
    const ext = h("span.cp__ext");
    const meta = h("span.cp__meta");
    const clear = h("button.x-btn.x-btn--danger", { type: "button", "aria-label": "코드 지우기", title: "코드 지우기" }, icon("trash", 18));

    // ── 본문: 줄 번호 | 색칠층(pre) + 투명 입력칸(textarea) ──
    const gutter = h("div.cp__gutter", { "aria-hidden": "true" });
    const hl = h("pre.cp__hl", { "aria-hidden": "true" });
    const ta = h("textarea.cp__ta", {
      value: state.code, spellcheck: false, autocapitalize: "off", autocomplete: "off", wrap: "off",
      placeholder: "여기에 파이썬 코드를 붙여 넣으세요", "aria-label": "코드",
    });
    const body = h("div.cp__body", gutter, h("div.cp__edit", hl, ta));

    const el = h("div.cp",
      h("div.cp__head",
        h("span.cp__logo", icon("code", 18)),
        h("label.cp__file", h("span.cp__namebox", sizer, nameInput), ext),
        meta, clear),
      body);

    function paint() {
      const v = ta.value;
      hl.replaceChildren(Code.block(v), "\n"); // 마지막 빈 줄도 높이를 차지하도록
      const n = v.split("\n").length;
      if (gutter.childElementCount !== n) {
        gutter.replaceChildren(...Array.from({ length: n }, (_, i) => h("span", i + 1)));
      }
      ext.textContent = /\.py$/i.test(state.name.trim()) ? "" : ".py";
      meta.textContent = `${n.toLocaleString()}줄 · ${v.length.toLocaleString()} / ${max.toLocaleString()}자`;
      meta.classList.toggle("is-over", v.length > max);
      clear.disabled = !v;
      clear.classList.toggle("is-idle", !v);   // 지울 코드가 없으면 숨김 (눌러도 반응 없는 버튼을 보이지 않게)
    }
    const changed = () => { paint(); onChange && onChange({ ...state }); };

    nameInput.addEventListener("input", () => { state.name = nameInput.value; sizer.textContent = nameInput.value || " "; changed(); });
    nameInput.addEventListener("blur", () => {
      if (nameInput.value.trim()) return;
      nameInput.value = state.name = DEFAULT_NAME;
      sizer.textContent = DEFAULT_NAME;
      changed();
    });
    nameInput.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); ta.focus(); } });
    sizer.textContent = state.name;

    ta.addEventListener("input", () => { state.code = ta.value; changed(); });
    ta.addEventListener("keydown", (e) => {
      if (e.key === "Tab" && !e.shiftKey && !e.ctrlKey && !e.metaKey) {
        e.preventDefault();
        ta.setRangeText("    ", ta.selectionStart, ta.selectionEnd, "end");
        ta.dispatchEvent(new Event("input"));
      } else if (e.key === "Enter" && !e.shiftKey && !e.ctrlKey && !e.metaKey && !e.isComposing) {
        // 윗줄 들여쓰기 유지, ":"로 끝나면 한 단계 더
        const before = ta.value.slice(0, ta.selectionStart);
        const line = before.slice(before.lastIndexOf("\n") + 1);
        let indent = line.match(/^[ \t]*/)[0];
        if (/:\s*(#.*)?$/.test(line)) indent += "    ";
        if (!indent) return;
        e.preventDefault();
        ta.setRangeText("\n" + indent, ta.selectionStart, ta.selectionEnd, "end");
        ta.dispatchEvent(new Event("input"));
      }
    });
    clear.addEventListener("click", () => {
      if (!ta.value) return;
      ta.focus();
      ta.select();
      // execCommand 는 실행 취소 기록에 남는다 (value = "" 는 남지 않음). 안 되는 브라우저면 그냥 비운다
      let undoable = false;
      try { undoable = document.execCommand("delete"); } catch { /* 지원 안 함 */ }
      if (!undoable || ta.value) ta.value = "";
      ta.dispatchEvent(new Event("input"));
      UI.toast(undoable ? "코드를 지웠어요. Ctrl+Z로 되돌릴 수 있어요." : "코드를 지웠어요.");
    });

    // 노트북 JSON → 코드로 넣지 않고 .ipynb 파일로 받아서 파일 올리기로 넘긴다
    ta.addEventListener("paste", (e) => {
      const text = e.clipboardData && e.clipboardData.getData("text/plain");
      if (!onFile || !isNotebookJson(text)) return;
      e.preventDefault();
      onFile(new File([text], stem(state.name) + ".ipynb", { type: "application/json" }));
    });

    paint();
    return {
      el,
      value: () => ({ code: state.code.replace(/\s+$/, "") + "\n", filename: stem(state.name) + ".py", chars: state.code.length }),
      state: () => ({ ...state }),
      isEmpty: () => !state.code.trim(),
      focus: () => ta.focus(),
    };
  }

  window.CodePad = { editor, DEFAULT_NAME, isNotebookJson };
})();
