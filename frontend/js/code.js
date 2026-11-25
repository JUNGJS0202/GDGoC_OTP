/*
 * 파이썬 코드 색칠 (밝은 배경용) — 외부 라이브러리 없이, innerHTML 없이 span 노드로만 만든다.
 * 사용자 코드·LLM 글이 들어오므로 글자는 모두 텍스트 노드로 넣는다 (README "보안").
 *
 *   Code.tokens(text)   → [{t, s}]          t: kw | const | self | builtin | def | cls | call | str | com | num | dec | op | ""(그냥 글자)
 *   Code.rows(text)     → [[{t,s}…], …]     줄마다 토큰 (캐시용) · Code.nodes(row) → 그 줄의 노드
 *   Code.lines(text)    → [[Node…], …]      줄마다 노드 배열 (여러 줄 문자열 """…""" 도 줄 단위로 나눠 색 유지)
 *   Code.block(text)    → DocumentFragment  줄바꿈 포함 통째로 (```코드 블록, 편집기 뒤 색칠층)
 *
 * 색은 css/app.css 의 .tk-* (VS Code Light+ 계열).
 */
(function () {
  const KW = new Set(("and as assert async await break class continue def del elif else except finally for from global if " +
    "import in is lambda nonlocal not or pass raise return try while with yield match case").split(" "));
  const CONST = new Set(["True", "False", "None", "NotImplemented", "Ellipsis", "__name__", "__main__"]);
  const SELF = new Set(["self", "cls"]);
  const BUILTIN = new Set(("print len range int str float list dict set tuple bool type isinstance issubclass enumerate zip map " +
    "filter sorted reversed sum min max abs round open input super object any all iter next id hash repr format divmod pow " +
    "getattr setattr hasattr delattr callable vars dir globals locals chr ord bin hex oct bytes bytearray frozenset slice " +
    "property staticmethod classmethod Exception BaseException ValueError TypeError KeyError IndexError AttributeError " +
    "NameError ZeroDivisionError RuntimeError StopIteration NotImplementedError RecursionError AssertionError ImportError " +
    "FileNotFoundError OSError").split(" "));

  // 순서가 중요: 주석 → 문자열(접두사 r/b/f/u 포함, 세 따옴표 먼저) → 데코레이터 → 숫자 → 이름 → 공백 → 나머지
  const RE = new RegExp([
    "(#[^\\n]*)",
    "((?:[rRbBuUfF]{1,2})?(?:\"\"\"[\\s\\S]*?(?:\"\"\"|$)|'''[\\s\\S]*?(?:'''|$)|\"(?:[^\"\\\\\\n]|\\\\.)*\"?|'(?:[^'\\\\\\n]|\\\\.)*'?))",
    "(@[A-Za-z_][\\w.]*)",
    "(0[xXoObB][\\da-fA-F_]+|\\d[\\d_]*(?:\\.[\\d_]*)?(?:[eE][+-]?\\d+)?[jJ]?|\\.\\d[\\d_]*(?:[eE][+-]?\\d+)?[jJ]?)",
    "([A-Za-z_\\u00c0-\\uffff][\\w\\u00c0-\\uffff]*)",
    "(\\s+)",
    "([\\s\\S])",
  ].join("|"), "gy");
  const OP = /[=+\-*/%<>!&|^~:.,;()[\]{}]/;

  function tokens(text) {
    const out = [];
    let prevWord = "";
    RE.lastIndex = 0;
    let m;
    while (RE.lastIndex < text.length && (m = RE.exec(text))) {
      const s = m[0];
      let t = "";
      if (m[1] != null) t = "com";
      else if (m[2] != null) t = "str";
      else if (m[3] != null) t = "dec";
      else if (m[4] != null) t = "num";
      else if (m[5] != null) {
        if (prevWord === "def") t = "def";
        else if (prevWord === "class") t = "cls";
        else if (KW.has(s)) t = "kw";
        else if (CONST.has(s)) t = "const";
        else if (SELF.has(s)) t = "self";
        else if (BUILTIN.has(s)) t = "builtin";
        else if (/^\s*\(/.test(text.slice(RE.lastIndex, RE.lastIndex + 40))) t = "call";
        prevWord = s;
      } else if (m[7] != null && OP.test(s)) {
        t = "op";
      }
      if (m[6] == null && m[5] == null) prevWord = "";
      // 같은 종류가 이어지면 합친다 (노드 수 줄이기)
      const last = out[out.length - 1];
      if (last && last.t === t && (t === "" || t === "op")) last.s += s;
      else out.push({ t, s });
    }
    return out;
  }

  const span = (t, s) => {
    if (!t) return document.createTextNode(s);
    const el = document.createElement("span");
    el.className = "tk-" + t;
    el.textContent = s;
    return el;
  };

  /** 줄마다 토큰 배열 [[{t,s}…], …] — 노드가 아니라서 캐시해 두고 여러 번 그려도 된다 */
  function rows(text) {
    const out = [[]];
    for (const { t, s } of tokens(String(text || ""))) {
      s.split("\n").forEach((p, i) => {
        if (i > 0) out.push([]);
        if (p) out[out.length - 1].push({ t, s: p });
      });
    }
    return out;
  }
  const nodes = (row) => row.map(({ t, s }) => span(t, s));
  const lines = (text) => rows(text).map(nodes);

  function block(text) {
    const frag = document.createDocumentFragment();
    lines(text).forEach((row, i) => {
      if (i > 0) frag.append("\n");
      frag.append(...row);
    });
    return frag;
  }

  window.Code = { tokens, rows, nodes, lines, block };
})();
