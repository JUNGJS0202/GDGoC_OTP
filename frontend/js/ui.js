/*
 * 화면 공통 도구.
 *
 * LLM이 만든 글(개념 이름, 레슨, 피드백, 추가 질문, 답변)은 사용자가 올린 파일을 읽고 만든 것이라
 * 프롬프트 주입이 가능하다. 그래서 innerHTML을 쓰지 않고 h()/md()로 DOM 노드를 만들어 textContent로 넣는다.
 */
(function () {
  /** h("div.card.x", {onclick, dataset, …}, child, "text", [children]) → Element */
  function h(tag, attrs, ...children) {
    const [name, ...classes] = tag.split(".");
    const el = document.createElement(name || "div");
    if (classes.length) el.className = classes.join(" ");
    if (attrs != null && attrs !== false && (typeof attrs !== "object" || attrs instanceof Node || Array.isArray(attrs))) {
      children.unshift(attrs);
      attrs = null;
    }
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else if (k === "dataset") Object.assign(el.dataset, v);
      else if (k === "style" && typeof v === "object") {
        for (const [p, pv] of Object.entries(v)) {
          if (p.startsWith("--")) el.style.setProperty(p, pv);
          else el.style[p] = pv;
        }
      }
      else if (k === "class") el.className += (el.className ? " " : "") + v;
      else if (k in el && k !== "list" && k !== "form") el[k] = v;
      else el.setAttribute(k, v === true ? "" : v);
    }
    append(el, children);
    return el;
  }
  function append(el, children) {
    for (const c of children.flat(Infinity)) {
      if (c == null || c === false) continue;
      el.append(c instanceof Node ? c : document.createTextNode(String(c)));
    }
    return el;
  }

  /** 정적 SVG 아이콘 (코드에 고정된 문자열만 innerHTML로 넣는다) */
  const ICONS = {
    back: '<path d="M15 5l-7 7 7 7"/>',
    menu: '<path d="M5 9h14M5 15h9"/>',
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    open: '<path d="M7 17L17 7M9 7h8v8"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    x: '<path d="M6 6l12 12M18 6L6 18"/>',
    half: '<circle cx="12" cy="12" r="7"/><path d="M12 5v14" />',
    bulb: '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
    chat: '<path d="M5 18l-1 3 3.5-1.5A8 8 0 1 0 5 18z"/>',
    code: '<path d="M9 8l-4 4 4 4M15 8l4 4-4 4"/>',
    file: '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5"/>',
    paste: '<rect x="6" y="5" width="12" height="16" rx="2"/><path d="M9 5V3.5h6V5"/>',
    upload: '<path d="M12 15V4M7.5 8.5L12 4l4.5 4.5M5 15v4h14v-4"/>',
    refresh: '<path d="M20 11a8 8 0 1 0-2.3 5.7M20 5v6h-6"/>',
    trash: '<path d="M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13"/>',
    warn: '<path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17v.5"/>',
    help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5v.7M12 17v.5"/>',
    link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    target: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="1"/>',
    chart: '<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M9 15v-3M12 15V9M15 15v-5"/>',
    send: '<path d="M4 12l16-8-6 16-2.5-6.5z"/>',
    tool: '<path d="M14.5 6.5a4 4 0 0 0 5 5L12 19a2.1 2.1 0 0 1-3-3z"/>',
    flame: '<path d="M12 3c.8 3.4 5 5.3 5 10a5 5 0 0 1-10 0c0-2.3 1-3.8 2.3-4.8.2 1.7 1 2.8 2.2 3.2C11 9.2 11.2 6 12 3z"/>',
    bag: '<path d="M5 8h14l-1.2 12H6.2z"/><path d="M9 10V6.5a3 3 0 0 1 6 0V10"/>',
    snow: '<path d="M12 3v18M4.2 7.5l15.6 9M4.2 16.5l15.6-9"/>',
    lock: '<rect x="5" y="11" width="14" height="10" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    medal: '<circle cx="12" cy="15" r="6"/><path d="M8.5 10.2 6 3h4l2 4 2-4h4l-2.5 7.2"/><path d="M12 12.5v5"/>',
    sparkle: '<path d="M12 4l1.8 4.7 4.7 1.8-4.7 1.8L12 17l-1.8-4.7-4.7-1.8 4.7-1.8z"/><path d="M18.5 16v4M16.5 18h4"/>',
    image: '<rect x="4" y="5" width="16" height="14" rx="3"/><path d="M4 16l4.5-4.5 4 4 2.5-2.5L20 18"/><circle cx="15.5" cy="9.5" r="1.5"/>',
    more: '<path d="M6 12h.01M12 12h.01M18 12h.01"/>',
    left: '<path d="M15 6l-6 6 6 6"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    up: '<path d="M12 19V5M6 11l6-6 6 6"/>',
    down: '<path d="M12 5v14M6 13l6 6 6-6"/>',
    right: '<path d="M9 6l6 6-6 6"/>',
  };
  function icon(name, size = 22) {
    const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("width", size);
    s.setAttribute("height", size);
    s.setAttribute("fill", "none");
    s.setAttribute("stroke", "currentColor");
    s.setAttribute("stroke-width", "2");
    s.setAttribute("stroke-linecap", "round");
    s.setAttribute("stroke-linejoin", "round");
    s.setAttribute("aria-hidden", "true");
    s.innerHTML = ICONS[name] || "";
    return s;
  }

  // ── 아주 작은 마크다운 (문단, 목록, ``` 코드, `코드`, **굵게**, $수식$) — 모두 텍스트 노드로 ──
  function inline(text) {
    const out = [];
    const re = /(`[^`\n]+`|\*\*[^*\n]+\*\*|\$[^$\n]+\$)/g;
    let last = 0, m;
    while ((m = re.exec(text))) {
      if (m.index > last) out.push(text.slice(last, m.index));
      const t = m[0];
      if (t[0] === "`") out.push(h("code.md-code", t.slice(1, -1)));
      else if (t[0] === "$") out.push(math(t.slice(1, -1), false));
      else out.push(h("strong", t.slice(2, -2)));
      last = m.index + t.length;
    }
    if (last < text.length) out.push(text.slice(last));
    return out;
  }
  // ── 수식: KaTeX를 처음 필요할 때만 불러온다 (trust:false라 링크·HTML 명령은 막힘). 못 불러오면 원문 그대로 ──
  let katexP = null;
  function loadKatex() {
    if (window.katex) return Promise.resolve(window.katex);
    if (!katexP) {
      katexP = new Promise((ok, no) => {
        const css = document.createElement("link");
        css.rel = "stylesheet";
        css.href = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css";
        document.head.append(css);
        const s = document.createElement("script");
        s.src = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js";
        s.onload = () => ok(window.katex);
        s.onerror = no;
        document.head.append(s);
      }).catch(() => null);
    }
    return katexP;
  }
  function math(latex, block) {
    const el = h(block ? "div.md-mathblock" : "span.md-math", latex);
    loadKatex().then((k) => {
      if (!k) return;
      try {
        k.render(latex, el, { displayMode: block, throwOnError: false, trust: false, maxSize: 20, maxExpand: 200 });
        el.classList.add("is-tex");
      } catch { /* 원문 유지 */ }
    });
    return el;
  }

  function md(src) {
    const root = h("div.md");
    const lines = String(src || "").replace(/\r/g, "").split("\n");
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      if (/^\s*```/.test(line)) {
        const buf = [];
        i++;
        while (i < lines.length && !/^\s*```/.test(lines[i])) buf.push(lines[i++]);
        i++;
        root.append(h("pre.md-pre", h("code", window.Code ? Code.block(buf.join("\n")) : buf.join("\n"))));
      } else if (/^\s*\$\$/.test(line)) {
        const buf = [line.replace(/^\s*\$\$/, "")];
        i++;
        while (i < lines.length && !/\$\$\s*$/.test(buf[buf.length - 1])) buf.push(lines[i++]);
        root.append(math(buf.join("\n").replace(/\$\$\s*$/, "").trim(), true));
      } else if (/^\s*([-*•]|\d+[.)])\s+/.test(line)) {
        const ordered = /^\s*\d/.test(line);
        const list = h(ordered ? "ol" : "ul");
        while (i < lines.length && /^\s*([-*•]|\d+[.)])\s+/.test(lines[i])) {
          list.append(h("li", inline(lines[i].replace(/^\s*([-*•]|\d+[.)])\s+/, ""))));
          i++;
        }
        root.append(list);
      } else if (/^\s*#{1,6}\s/.test(line)) {
        root.append(h("p.md-h", inline(line.replace(/^\s*#+\s*/, ""))));
        i++;
      } else if (!line.trim()) {
        i++;
      } else {
        const buf = [];
        while (i < lines.length && lines[i].trim() && !/^\s*(```|\$\$|[-*•]\s|\d+[.)]\s|#{1,6}\s)/.test(lines[i])) {
          buf.push(lines[i++]);
        }
        const p = h("p");
        buf.forEach((b, k) => { if (k) p.append(h("br")); append(p, inline(b)); });
        root.append(p);
      }
    }
    return root;
  }

  // ── 토스트 ──
  let toastTimer;
  function toast(msg, kind = "") {
    let t = document.getElementById("toast");
    if (!t) {
      t = h("div.toast", { id: "toast", role: "status", "aria-live": "polite" });
      document.body.append(t);
    }
    t.textContent = msg;
    t.className = "toast is-show " + (kind ? "toast--" + kind : "");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove("is-show"), 3200);
  }
  function showError(e) {
    console.error(e);
    toast(e && e.message ? e.message : "문제가 생겼어요. 다시 시도해 주세요.", "error");
  }

  /** 점수 링 (0~100). threshold가 있으면 기준선 표시 */
  function ring(score, { size = 112, threshold, label } = {}) {
    const v = score == null ? 0 : Math.max(0, Math.min(100, score));
    const el = h("div.ring", {
      style: { width: size + "px", height: size + "px", "--v": v, "--t": threshold ?? -10 },
      role: "img",
      "aria-label": score == null ? "아직 점수 없음" : `${Math.round(v)}점`,
    },
      h("div.ring__in",
        h("strong", score == null ? "–" : Math.round(v)),
        h("span", label || (score == null ? "" : "점"))));
    if (threshold != null) el.append(h("i.ring__mark", { style: { transform: `rotate(${threshold * 3.6}deg)` } }));
    return el;
  }

  function spinner(label) {
    return h("span.spin-wrap", h("span.spin", { "aria-hidden": "true" }), label ? h("span", label) : null);
  }

  /** 버튼을 잠그고 비동기 작업 실행 */
  async function busy(btn, label, fn) {
    const prev = [...btn.childNodes];
    btn.disabled = true;
    btn.classList.add("is-busy");
    btn.replaceChildren(spinner(label));
    try {
      return await fn();
    } finally {
      btn.disabled = false;
      btn.classList.remove("is-busy");
      btn.replaceChildren(...prev);
    }
  }

  function autoGrow(ta) {
    const fit = () => { ta.style.height = "auto"; ta.style.height = Math.min(ta.scrollHeight + 2, 420) + "px"; };
    ta.addEventListener("input", fit);
    requestAnimationFrame(fit);
    return ta;
  }

  /** 글자 수 표시가 붙은 textarea */
  function textarea({ placeholder, max, rows = 4, value = "", mono = false, label }) {
    const ta = autoGrow(h("textarea.field" + (mono ? ".field--mono" : ""), {
      placeholder, rows, value, maxLength: max, spellcheck: !mono, "aria-label": label || placeholder,
    }));
    const count = h("span.field-count");
    const upd = () => { count.textContent = max ? `${ta.value.length.toLocaleString()} / ${max.toLocaleString()}` : ""; };
    ta.addEventListener("input", upd);
    upd();
    return { el: h("div.field-wrap", ta, count), ta };
  }

  function fmtDate(sec) {
    if (!sec) return "";
    const d = new Date(sec * 1000);
    const diff = (Date.now() - d) / 1000;
    if (diff < 60) return "방금";
    if (diff < 3600) return Math.floor(diff / 60) + "분 전";
    if (diff < 86400) return Math.floor(diff / 3600) + "시간 전";
    if (diff < 86400 * 7) return Math.floor(diff / 86400) + "일 전";
    return `${d.getMonth() + 1}월 ${d.getDate()}일`;
  }

  const fmtLines = (r) => (r[0] === r[1] ? `${r[0]}줄` : `${r[0]}–${r[1]}줄`);

  // ── 이름표 ──
  const LABEL = {
    stage: {
      queued: "대기", validating: "파일 확인", parsing: "코드 읽기", chunking: "나누기",
      extracting: "개념 찾기", generating: "레슨 만들기", ready: "완료", failed: "실패",
    },
    bundle: { pending: "준비 전", generating: "만드는 중", regenerating: "다듬는 중", ok: "준비됨", failed: "실패" },
    kind: { todo: "구현할 것", done: "구현됨", theory: "이론" },
    role: { task: "풀 과제", prereq: "선행 개념" },
    category: { requirement: "요구사항", io: "입출력", steps: "핵심 단계", caution: "주의점" },
    result: { met: "짚었어요", partial: "조금 부족", missing: "빠졌어요" },
    verdict: { looks_correct: "잘 구현했어요", needs_work: "고칠 곳이 있어요", incomplete: "아직 덜 됐어요" },
    goal: { flow: "흐름만 이해", explain: "설명할 수 있게", exam: "시험 대비" },
    threshold: { flow: 50, explain: 65, exam: 80 },
  };
  const PROCESSING = ["queued", "validating", "parsing", "chunking", "extracting", "generating"];
  const BUNDLE_BUSY = ["pending", "generating", "regenerating"];

  // ── 브라우저 저장: 마지막으로 본 과제, 친밀도, 출석, 힌트 … ──
  // 로그인한 사용자마다 따로 저장한다: "otp.job" → "otp.u7.job" (app.js가 로그인·로그아웃 때 store.user(id)를 부른다).
  // 같은 브라우저에서 계정을 바꿔도 친밀도 · 스트릭 · 마지막 과제가 섞이지 않는다.
  let scope = "";
  const keyOf = (k) => (scope ? k.replace(/^otp\./, `otp.u${scope}.`) : k);
  const store = {
    get(k, d) { try { const v = localStorage.getItem(keyOf(k)); return v == null ? d : JSON.parse(v); } catch { return d; } },
    set(k, v) { try { localStorage.setItem(keyOf(k), JSON.stringify(v)); } catch { /* 저장 불가 */ } },
    del(k) { try { localStorage.removeItem(keyOf(k)); } catch { /* 저장 불가 */ } },
    /** 사용자 ID (로그아웃이면 null) */
    user(id) { scope = id == null ? "" : String(id); },
  };

  /** el.append / replaceChildren 대신 — null·false를 건너뛴다 (DOM append는 null을 "null" 글자로 넣음) */
  const put = (el, ...c) => append(el, c);
  const replace = (el, ...c) => { el.replaceChildren(); return append(el, c); };

  /**
   * 입력칸 오류 표시: 빨간 테두리(.is-invalid) + aria-invalid. 다시 입력하면 저절로 풀린다.
   * el = input · textarea · 코드 편집기(.cp) 등. 안쪽 입력에서 올라오는 input 이벤트로 풀린다.
   */
  function invalid(el, on = true) {
    if (!el) return;
    el.classList.toggle("is-invalid", !!on);
    const box = el.matches("input, textarea") ? el : el.querySelector("textarea, input");
    if (box) box.setAttribute("aria-invalid", on ? "true" : "false");
    if (on) el.addEventListener("input", () => invalid(el, false), { once: true });
  }

  /** 데스크탑 레이아웃 기준 (css/desktop.css 와 같은 값). 바뀌면 app.js가 화면을 다시 그린다 */
  const desk = window.matchMedia("(min-width: 1024px)");

  window.UI = {
    h, append, put, replace, inline, math, icon, md, toast, showError, ring, spinner, busy, autoGrow, textarea, invalid,
    fmtDate, fmtLines, LABEL, PROCESSING, BUNDLE_BUSY, store, desk,
  };
})();
