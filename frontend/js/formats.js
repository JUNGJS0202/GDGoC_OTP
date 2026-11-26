/*
 * 올릴 수 있는 파일 형식과 크기 한도 — 홈 · 올리기 화면 · 미리보기(mock)가 같이 쓴다.
 * 서버(AI ingest)와 같은 값: ai/otp_ai/config.py (max_*_bytes) · ingest/source.py detect_kind · ingest/langs.py · ingest/archive.py.
 * 서버 쪽 형식이 늘면 여기 GROUPS 에 한 줄 더하면 된다. 최종 판단은 서버(POST /api/jobs 가 400 + field "file")가 한다.
 *
 *   Formats.check(file)  → { ok, ext, group, reason }   reason = 화면에 그대로 쓸 한 줄 (ok 면 "")
 *   Formats.ACCEPT       → <input type=file accept> 값
 *   Formats.SUMMARY      → 짧은 안내 ("코드 · 노트북 · PDF · 문서 · 사진 · 압축 파일")
 *   Formats.CHIPS        → 홈 끌어다 놓기 칸의 칩 글자들
 *
 * 브라우저에서는 window.Formats, node 테스트에서는 module.exports.
 */
(function (root) {
  const MB = 1024 * 1024;
  const GROUPS = [
    { id: "py", label: "Python", exts: [".py"], max: 2 * MB },
    { id: "ipynb", label: "노트북", exts: [".ipynb"], max: 20 * MB },
    { id: "code", label: "코드", max: 2 * MB,   // tree-sitter 로 읽는 언어 (ingest/langs.py)
      exts: [".java", ".c", ".h", ".cpp", ".cc", ".cxx", ".c++", ".hpp", ".hh", ".hxx",
        ".js", ".mjs", ".cjs", ".jsx", ".ts", ".mts", ".cts", ".tsx", ".go", ".rs"] },
    { id: "text", label: "글", exts: [".txt", ".md", ".tex"], max: 2 * MB },
    { id: "data", label: "데이터", exts: [".csv", ".tsv", ".xlsx"], max: 5 * MB },
    { id: "pdf", label: "PDF", exts: [".pdf"], max: 20 * MB },
    { id: "office", label: "문서", exts: [".docx", ".pptx"], max: 20 * MB },
    { id: "image", label: "사진", exts: [".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"], max: 10 * MB },
    // 압축은 서버가 워커에서 푼다 (안의 파일마다 위 한도). 한도는 서버가 요청에서 읽는 크기(max_ipynb_bytes, 20MB)에 맞춤
    { id: "archive", label: "압축 파일", exts: [".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz2", ".tar.xz", ".txz"], max: 20 * MB },
  ];
  // 이름 끝 맞추기는 긴 확장자부터 (.tar.gz 가 .gz 보다 먼저)
  const BY_EXT = GROUPS.flatMap((g) => g.exts.map((ext) => ({ ext, g }))).sort((a, b) => b.ext.length - a.ext.length);
  const NOT_YET = { ".xls": "옛 엑셀 형식(.xls)은 받지 않아요. .xlsx나 .csv로 저장해서 올려 주세요.",
    ".hwp": "한글(.hwp) 파일은 아직 받지 않아요. PDF로 저장해서 올려 주세요.",
    ".doc": "옛 워드 형식(.doc)은 받지 않아요. .docx나 PDF로 저장해서 올려 주세요.",
    ".ppt": "옛 파워포인트 형식(.ppt)은 받지 않아요. .pptx나 PDF로 저장해서 올려 주세요.",
    ".heic": "HEIC 사진은 아직 받지 않아요. JPG나 PNG로 바꿔서 올려 주세요." };

  const mb = (n) => `${Math.round(n / MB)}MB`;
  const size = (n) => (n < 1024 ? `${n}B` : n < MB ? `${(n / 1024).toFixed(1)}KB` : `${(n / MB).toFixed(1)}MB`);

  function find(name) {
    const low = String(name || "").toLowerCase();
    const hit = BY_EXT.find((x) => low.endsWith(x.ext));
    return hit ? { ext: hit.ext, group: hit.g } : { ext: (low.match(/\.[^.]+$/) || [""])[0], group: null };
  }

  function check(file) {
    const { ext, group } = find(file && file.name);
    if (!group) {
      return { ok: false, ext, group: null,
        reason: NOT_YET[ext] || `${ext ? `'${ext}' 형식은` : "확장자가 없는 파일은"} 받지 않아요. ${SUMMARY} 파일을 올려 주세요.` };
    }
    if (!file.size) return { ok: false, ext, group, reason: "빈 파일이에요." };
    if (file.size > group.max) return { ok: false, ext, group, reason: `파일이 너무 커요 (${size(file.size)} · ${group.label} 한도 ${mb(group.max)}).` };
    return { ok: true, ext, group, reason: "" };
  }

  // accept 에는 한 단계 확장자만 (.tar.gz → .gz). 걸러진 이름은 check 가 다시 본다
  const ACCEPT = [...new Set(GROUPS.flatMap((g) => g.exts.map((e) => "." + e.split(".").pop())))].join(",");
  const SUMMARY = "코드 · 노트북 · PDF · 문서 · 사진 · 압축 파일";
  const CHIPS = [".py · .ipynb", "Java · C · JS …", "PDF · Word · PPT", "사진", "zip", "최대 20MB"];
  /** 글자로 읽으면 안 되는 형식 (미리보기 mock 이 내용 대신 예시 코드를 쓸 때) */
  function isBinary(file) {
    const { ext, group } = find(file && file.name);
    return !!group && (["pdf", "office", "image", "archive"].includes(group.id) || ext === ".xlsx");
  }

  const api = { GROUPS, ACCEPT, SUMMARY, CHIPS, find, check, size, isBinary };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Formats = api;
})(typeof window !== "undefined" ? window : globalThis);
