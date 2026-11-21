"""4단계 받아쓰기(OCR) 평가: 정답 글이 있는 샘플로 공급자·모델별 문자 오류율(CER)·시간·토큰을 잰다.

  python -m eval.ocr_eval --providers local gpt:gpt-6-luna claude:claude-haiku-5-5
  python -m eval.ocr_eval --providers local --real "../../실제 과제들/instructions.pdf"   # 실제 PDF 속 그림 (로컬만 권장)

샘플(samples/valset_ocr): 스캔 PDF 2개(한글·코드·표, 영문 2단), 사진 같은 코드 이미지, 텍스트 PDF 속 코드 스크린샷.
CER = 편집 거리(받아쓴 글, 정답) / 정답 글자 수. 공백·줄바꿈 위치·대시 종류·표 칸 구분자·머리줄은 빼고 잰다(서식 차이).
들여쓰기는 따로: 정답의 들여쓴 줄(코드) 중 같은 들여쓰기로 옮긴 비율.
--real 파일의 받아쓰기 원문은 저작권 때문에 결과 폴더의 real_*.txt(git 제외)에만 남기고 리포트에는 통계만 쓴다.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai.ocr import transcribe_inputs  # noqa: E402
from otp_ai.llm import LLM, use_provider  # noqa: E402

VO = ROOT / "samples" / "valset_ocr"
SAMPLES = [("scan_hw_graph.pdf", "scan_hw_graph.txt", "스캔 PDF (한글·코드·표, 0.8° 기울기·흐림)"),
           ("scan_2col.pdf", "scan_2col.txt", "스캔 PDF (영문 2단, 하이픈)"),
           ("photo_code.jpg", "photo_code.txt", "사진 같은 코드 (1.2° 기울기·흐림·JPEG)"),
           ("text_with_figure.pdf", "photo_code.txt", "텍스트 PDF 속 코드 스크린샷 (그림만 받아쓰기)")]


class CountingLLM(LLM):
    """호출 수·토큰을 세는 LLM (DB 없이)."""

    def __init__(self):
        super().__init__()
        self.calls = self.ptok = self.ctok = 0

    async def chat(self, messages, **kw):
        r = await super().chat(messages, **kw)
        self.calls += 1
        self.ptok += r.prompt_tokens
        self.ctok += r.completion_tokens
        return r


def _norm(t: str) -> str:
    """서식 차이는 오류로 세지 않는다: 머리줄, 줄바꿈 위치·공백(스캔 폭이 달라 줄이 다르게 나뉨), 대시 종류,
    표 칸 구분자(' | ', 프롬프트가 시킨 것), 줄 끝 하이픈 나눔."""
    t = re.sub(r"^\[(p\.\d+|그림 p\.\d+-\d+)\]$", "", t, flags=re.M)
    t = re.sub(r"[‐‑–—−]", "-", t)
    t = re.sub(r"(?<=[A-Za-z])-\n(?=[a-z])", "", t)
    t = t.replace(" | ", " ").replace("|", " ")
    return re.sub(r"\s+", "", t)


def cer(pred: str, truth: str) -> float:
    a, b = _norm(pred), _norm(truth)
    if not b:
        return 0.0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
        prev = cur
    return prev[-1] / len(b)


def indent_ok(pred: str, truth: str) -> tuple[int, int]:
    """정답의 들여쓴 줄(공백으로 시작) 중, 받아쓴 글에 같은 들여쓰기·같은 내용으로 있는 줄 수."""
    plines = {ln.rstrip() for ln in pred.split("\n")}
    want = [ln.rstrip() for ln in truth.split("\n") if ln.startswith((" ", "\t")) and ln.strip()]
    return sum(ln in plines for ln in want), len(want)


def _text_of(doc) -> str:
    if doc is None:
        return ""
    if doc.kind == "figures":
        return "\n".join("\n".join(fl) for pg in sorted(doc.figures) for _, fl in doc.figures[pg])
    return "\n".join("\n".join(p) for p in doc.pages)


async def run(providers: list[str], real: list[str], outdir: Path) -> dict:
    res: dict = {"samples": [], "real": []}
    for spec in providers:
        prov, _, model = spec.partition(":")
        for fname, truth_name, desc in SAMPLES:
            raw = (VO / fname).read_bytes()
            truth = (VO / "truth" / truth_name).read_text()
            llm = CountingLLM()
            t0 = time.time()
            with use_provider(prov, model or None):
                docs = await transcribe_inputs(llm, [(fname, raw, False)], figures=True)
            dt = time.time() - t0
            text = _text_of(docs.get(fname))
            (outdir / f"{prov}_{model or 'default'}_{fname}.txt".replace("/", "_")).write_text(text)
            ok, n = indent_ok(text, truth)
            res["samples"].append({"provider": spec, "file": fname, "desc": desc, "cer": round(cer(text, truth), 4),
                                   "indent": f"{ok}/{n}", "seconds": round(dt, 1), "calls": llm.calls,
                                   "prompt_tokens": llm.ptok, "completion_tokens": llm.ctok,
                                   "failed": getattr(docs.get(fname), "failed", None)})
            print(f"{spec:28s} {fname:22s} CER={res['samples'][-1]['cer']:.3f} indent={ok}/{n} {dt:.0f}s", flush=True)
        for path in real:
            p = Path(path)
            llm = CountingLLM()
            t0 = time.time()
            with use_provider(prov, model or None):
                docs = await transcribe_inputs(llm, [(p.name, p.read_bytes(), False)], figures=True)
            doc = docs.get(p.name)
            text = _text_of(doc)
            (outdir / f"real_{prov}_{p.stem}.txt").write_text(text)   # git 제외 (저작권)
            figs = sum(len(v) for v in doc.figures.values()) if doc and doc.kind == "figures" else len(doc.pages) if doc else 0
            empty = sum(1 for v in (doc.figures.values() if doc and doc.kind == "figures" else []) for _, fl in v
                        if fl in (["[판독 불가]"],) or (len(fl) == 1 and fl[0].startswith("[그림 설명]")))
            res["real"].append({"provider": spec, "file": p.name, "kind": doc.kind if doc else None, "images": figs,
                                "described_only": empty, "chars": len(text), "lines": text.count("\n") + 1 if text else 0,
                                "seconds": round(time.time() - t0, 1), "calls": llm.calls, "failed": doc.failed if doc else None})
            print(f"{spec:28s} {p.name:22s} images={figs} chars={len(text)} {time.time() - t0:.0f}s", flush=True)
    return res


def report(res: dict, started: str) -> str:
    L = ["# 받아쓰기(OCR) 평가", "", f"- 시각: {started}", "",
         "| 공급자 | 샘플 | CER | 들여쓰기 | 시간(s) | 호출 | 토큰 (입력/출력) |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in res["samples"]:
        L.append(f"| `{r['provider']}` | {r['desc']} | {r['cer']:.3f} | {r['indent']} | {r['seconds']} | {r['calls']} | "
                 f"{r['prompt_tokens']}/{r['completion_tokens']} |")
    if res["real"]:
        L += ["", "## 실제 PDF 속 그림 (받아쓴 글은 저작권 때문에 싣지 않음)", "",
              "| 공급자 | 파일 | 종류 | 그림·페이지 | 설명만 남은 그림 | 받아쓴 글자 | 시간(s) | 실패 |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for r in res["real"]:
            L.append(f"| `{r['provider']}` | {r['file']} | {r['kind']} | {r['images']} | {r['described_only']} | {r['chars']} | "
                     f"{r['seconds']} | {r['failed']} |")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--providers", nargs="+", default=["local"], help="local | gpt:모델 | claude:모델")
    ap.add_argument("--real", nargs="*", default=[], help="실제 PDF (그림 받아쓰기 통계만 리포트에)")
    ap.add_argument("--tag", default="ocr")
    ap.add_argument("--rescore", help="이미 받아쓴 결과 폴더의 CER만 다시 계산 (LLM 호출 없음)")
    a = ap.parse_args()
    if a.rescore:
        d = Path(a.rescore)
        res = json.loads((d / "results.json").read_text())
        for r in res["samples"]:
            prov, _, model = r["provider"].partition(":")
            text = (d / f"{prov}_{model or 'default'}_{r['file']}.txt").read_text()
            truth = (VO / "truth" / dict((f, t) for f, t, _ in SAMPLES)[r["file"]]).read_text()
            r["cer"] = round(cer(text, truth), 4)
        (d / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
        (d / "report.md").write_text(report(res, res.get("started") or d.name[:15]))
        print(report(res, ""))
        return
    started = datetime.now()
    outdir = ROOT / "eval" / "results" / f"{started:%Y%m%d_%H%M%S}_{a.tag}"
    outdir.mkdir(parents=True)
    res = asyncio.run(run(a.providers, a.real, outdir))
    res["started"] = started.isoformat(timespec="seconds")
    (outdir / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    (outdir / "report.md").write_text(report(res, started.isoformat(timespec="seconds")))
    print("→", outdir / "report.md")


if __name__ == "__main__":
    main()
