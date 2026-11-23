// v3-1 참고 구현 (목업 frontend/js/app.js에서 가져옴): 학생 브라우저에서 Python 실행. 프론트 담당이 화면에 맞게 옮겨 쓰면 됨.
// 서버는 /pyodide/ 경로로 ai/sandbox/node_modules/pyodide 폴더를, /static/js/pyworker.js로 pyworker.js를 내주면 됨.

// v3-1: 학생 Python을 브라우저 Worker의 Pyodide로 실행 (5초 제한, 넘으면 Worker를 끝내고 새로 만듦)
let PY_WORKER = null;
function runPythonInBrowser(code, stdin = "", timeoutMs = 5000, bootMs = 30000) {
  return new Promise((resolve) => {
    const fresh = !PY_WORKER;
    if (!PY_WORKER) PY_WORKER = new Worker("/static/js/pyworker.js", { type: "module" });
    const w = PY_WORKER;
    const timer = setTimeout(() => { w.terminate(); PY_WORKER = null; resolve({ ok: false, out: "", error: `시간 초과 (${timeoutMs / 1000}초)` }); },
      timeoutMs + (fresh ? bootMs : 0));
    w.onmessage = (e) => { clearTimeout(timer); resolve(e.data); };
    w.onerror = (e) => { clearTimeout(timer); w.terminate(); PY_WORKER = null; resolve({ ok: false, out: "", error: e.message || "실행기를 불러오지 못했어요" }); };
    w.postMessage({ code, stdin });
  });
}

/** 과제 파일과 함께 실행: 원문 줄에서 이 개념 범위를 학생 코드로 바꾼다. 범위가 함수(def)인데 학생이 본문만 붙였으면
 *  def 줄은 남기고 본문만 바꾸고, 학생 코드의 들여쓰기를 그 자리에 맞춘다. 노트북 매직(!, %) 줄은 뺀다. */
function composeWithSource(src, ranges, studentCode) {
  const lines = src.lines.slice();
  const [s, e] = (ranges && ranges[0]) || [lines.length + 1, lines.length];
  const block = lines.slice(s - 1, e);
  const indentOf = (l) => (l.match(/^\s*/) || [""])[0];
  const first = block.find((l) => l.trim()) || "";
  const stu = studentCode.replace(/\s+$/, "").split("\n");
  const sFirst = stu.find((l) => l.trim()) || "";
  const base = indentOf(sFirst).length;
  const reindent = (ls, ind) => ls.map((l) => (l.trim() ? ind + l.slice(Math.min(base, indentOf(l).length)) : l));
  const isDef = (l) => /^\s*(async\s+)?def\s/.test(l);
  let repl;
  if (isDef(first) && !isDef(sFirst)) {
    const sigEnd = Math.max(0, block.findIndex((l) => /\)\s*(->[^:]*)?:\s*(#.*)?$/.test(l)));
    repl = [...block.slice(0, sigEnd + 1), ...reindent(stu, indentOf(first) + "    ")];
  } else {
    repl = reindent(stu, indentOf(first));
  }
  return [...lines.slice(0, s - 1), ...repl, ...lines.slice(e)].filter((l) => !/^\s*[!%]/.test(l)).join("\n");
}

export { runPythonInBrowser, composeWithSource };
