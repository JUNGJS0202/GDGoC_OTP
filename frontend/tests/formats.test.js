// node --test frontend/tests/*.test.js   — 올릴 수 있는 형식과 크기 한도 (formats.js)
const test = require("node:test");
const assert = require("node:assert/strict");
const F = require("../js/formats.js");

const MB = 1024 * 1024;
const file = (name, size = 100) => ({ name, size });

test("서버가 받는 형식은 통과, 그룹이 맞음", () => {
  for (const [n, g] of [["a.py", "py"], ["hw.ipynb", "ipynb"], ["Main.java", "code"], ["k.c", "code"], ["s.hpp", "code"],
    ["app.tsx", "code"], ["lib.rs", "code"], ["q.md", "text"], ["r.tex", "text"], ["d.csv", "data"], ["d.xlsx", "data"],
    ["hw.pdf", "pdf"], ["r.docx", "office"], ["s.pptx", "office"], ["IMG_01.JPG", "image"], ["x.webp", "image"],
    ["proj.zip", "archive"], ["proj.tar.gz", "archive"], ["p.tgz", "archive"]]) {
    const r = F.check(file(n));
    assert.equal(r.ok, true, n);
    assert.equal(r.group.id, g, n);
  }
});

test("받지 않는 형식은 이유와 함께 막음", () => {
  assert.match(F.check(file("old.xls")).reason, /\.xlsx/);
  assert.match(F.check(file("a.hwp")).reason, /PDF/);
  assert.match(F.check(file("a.exe")).reason, /'\.exe' 형식/);
  assert.match(F.check(file("Makefile")).reason, /확장자가 없는/);
  assert.equal(F.check(file("a.gz")).ok, false);        // .tar.gz 만 압축으로 받음
});

test("크기 한도는 서버 config 와 같음", () => {
  assert.equal(F.check(file("a.py", 2 * MB)).ok, true);
  assert.equal(F.check(file("a.py", 2 * MB + 1)).ok, false);
  assert.equal(F.check(file("a.ipynb", 20 * MB)).ok, true);
  assert.equal(F.check(file("a.csv", 5 * MB + 1)).ok, false);
  assert.equal(F.check(file("a.png", 10 * MB + 1)).ok, false);
  assert.equal(F.check(file("a.pdf", 20 * MB)).ok, true);
  assert.equal(F.check(file("a.zip", 20 * MB + 1)).ok, false);
  assert.equal(F.check(file("a.py", 0)).reason, "빈 파일이에요.");
  assert.match(F.check(file("a.pdf", 25 * MB)).reason, /PDF 한도 20MB/);
});

test("accept 에 모든 끝 확장자, 바이너리 판정", () => {
  for (const e of [".py", ".ipynb", ".java", ".pdf", ".docx", ".png", ".zip", ".gz", ".tgz", ".xlsx"]) assert.ok(F.ACCEPT.split(",").includes(e), e);
  assert.equal(F.isBinary(file("a.pdf")), true);
  assert.equal(F.isBinary(file("a.xlsx")), true);
  assert.equal(F.isBinary(file("a.csv")), false);
  assert.equal(F.isBinary(file("a.py")), false);
});
