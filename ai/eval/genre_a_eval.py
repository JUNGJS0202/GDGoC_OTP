"""A단계 (증명 + 외국어) 평가: ① 번들 생성(유형 프로파일·유출 규칙) ② 답안 점검 정답 세트.

  .venv/bin/python -m eval.genre_a_eval --set proof                 # 번들 + 점검 (로컬)
  .venv/bin/python -m eval.genre_a_eval --set language --tag langA1
  .venv/bin/python -m eval.genre_a_eval --set proof --bundles eval/results/<dir>/bundles.json   # 번들은 재사용, 점검만

개념은 추출 없이 라벨 범위로 만든다(추출·유형 판별은 genre_eval이 잰다). 문제·답안은 직접 쓴 것이라 리포트에 실어도 됨.
지표
- 번들: 통과율, 시도 수, 반려 사유 분류 (식 변형 유출, 목표 언어 글, 일반 지식 비율, 범주, 블록 …)
- 증명 점검: 맞는 증명 → looks_correct 비율, 틀린 증명 → looks_correct가 아닌 비율, 틀린 이유를 짚은 비율 (종류별)
- 외국어 점검: 심은 오류 탐지율 (종류별), 깨끗한 답안의 문법·철자 지적 수(오탐), 판정 기대 일치
"""
from __future__ import annotations

import argparse
import asyncio
import collections
import importlib
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai.generate import generate_bundle  # noqa: E402
from otp_ai.grading import check_submission  # noqa: E402
from otp_ai.ingest.source import ingest, ingest_many  # noqa: E402
try:   # 목업의 모델 가격표 (공용 레포에는 없음 → 비용 칸은 '-')
    from otp_ai.config import model_price  # noqa: E402
except ImportError:
    def model_price(model):
        return None
from otp_ai.llm import LLM, use_provider  # noqa: E402
from eval.run_eval import resolve_label  # noqa: E402

SETS = {"proof": ("valset_proof.json", "valset_proof"), "language": ("valset_language.json", "valset_language"),
        # A단계 재측정: 사용자 자료의 실제 문제 (git 제외)
        "proof_real": ("valset_proof_real.json", "valset_proof_real"), "language_real": ("valset_language_real.json", "valset_language_real"),
        # B단계: 데이터 분석 (과제 글 + 공개 데이터 파일, 답안은 make_answers.py가 계산으로 만든 것)
        "data": ("valset_data.json", "valset_data"), "lab": ("valset_lab.json", "valset_lab"),
        # C단계: 사용자 토론 발제문을 변형한 읽기·사례 (git 제외)
        "reading_real": ("valset_reading_real.json", "valset_reading_real"), "case_real": ("valset_case_real.json", "valset_case_real"),
        # D단계: DB 설계(직접 작성), 논리회로(교재 연습문제), 기획서·발표(발제문 변형), 논문 읽기(arXiv) — 마지막 셋은 git 제외
        "design": ("valset_design.json", "valset_design"), "logic_real": ("valset_logic_real.json", "valset_logic_real"),
        "proposal_real": ("valset_proposal_real.json", "valset_proposal_real"), "paper_real": ("valset_paper_real.json", "valset_paper_real"),
        # v2 최종: 최신 technical report·FL·ZeRO 논문 (git 제외)
        "paper2_real": ("valset_paper2_real.json", "valset_paper2_real"),
        # v3-1: 계산 문제 (직접 작성, 검산 A/B)
        "calc": ("valset_calc.json", "valset_calc"),
        # v2 최종 반복 평가: 유형마다 지금까지 안 쓰거나 덜 쓴 자료 (git 제외)
        **{f"final_{g}": (f"valset_final_{g}.json", f"valset_final_{g}")
           for g in ("proof", "language", "data", "lab", "case", "design", "proposal", "question")}}

# 증명: 틀린 이유를 짚었는지 (점검 글 전체에서 찾음)
FLAW_PAT = {
    "base": re.compile(r"기저|base case|시작 (경우|값)|n\s*=\s*[014]일|초기|initiali", re.I),
    "circular": re.compile(r"순환|결론을 (가정|전제|이용|사용)|보일 (것|명제|결론)을 (가정|전제|이용|사용)|증명(하려는|할|해야 할) (것|명제|식|결론)을|"
                           r"가정으로 (쓰|사용)|전제로|그대로 (가정|사용)|circular|이미 (참|성립)|방향이 (거꾸로|반대)|P\(k\+1\)에서 P\(k\)", re.I),
    "converse": re.compile(r"역(을|명제|방향|이| 명제|\()|원 명제의 역|거꾸로|반대 방향|한쪽 방향|한 방향|converse|반대쪽|다른 명제|대우(가|를)? (잘못|틀)", re.I),
    "example": re.compile(r"특수|일부|예시|예를|몇 (가지|개)|일반화|사례|구체적인 (값|수|경우)만|모든 (경우|n|자연수|그래프|정수|입력)|관찰|유한한 (범위|자리|개)|경험적", re.I),
}


# v2 마무리: 공급자별 기준선용 사용량 (호출 수·토큰·대략 비용). LLM(None)은 DB에 안 쓰므로 _log를 감싸서 센다.
USAGE: dict[str, dict] = collections.defaultdict(lambda: {"calls": 0, "in": 0, "out": 0, "errors": 0})
_orig_log = LLM._log


async def _count_log(self, purpose, job_id, concept_id, attempt, model, body, res, latency, error):
    u = USAGE[model or "?"]
    u["calls"] += 1
    u["errors"] += bool(error)
    if res is not None:
        u["in"] += res.prompt_tokens or 0
        u["out"] += res.completion_tokens or 0
    return await _orig_log(self, purpose, job_id, concept_id, attempt, model, body, res, latency, error)
LLM._log = _count_log


def usage_lines() -> list[str]:
    if not USAGE:
        return []
    L = ["## 사용량", "", "| 모델 | 호출 | 오류 | 입력 토큰 | 출력 토큰 | 대략 비용 |", "| --- | --- | --- | --- | --- | --- |"]
    for m, u in USAGE.items():
        pr = model_price(m.split(":", 1)[-1])
        cost = f"${(u['in'] * pr[0] + u['out'] * pr[1]) / 1e6:.2f}" if pr else "-"
        L.append(f"| {m} | {u['calls']} | {u['errors']} | {u['in']:,} | {u['out']:,} | {cost} |")
    return L + [""]


def problem_text(src, rng) -> str:
    return "\n".join(src.lines[rng[0] - 1:rng[1]])


def load_items(set_name: str):
    spec_name, d = SETS[set_name]
    spec = json.loads((ROOT / "eval" / "sets" / spec_name).read_text())
    if "assignments" in spec:   # B단계: 과제 글 + 데이터 파일 여러 개 → 문서 리스트 (계산용 원본 표가 Source.tables에 붙음)
        answers = json.loads((ROOT / "samples" / d / "answers.json").read_text())
        items = []
        for a in spec["assignments"]:
            files = [a["md"]] + a["data"]
            src = ingest_many([(f, (ROOT / "samples" / d / f).read_bytes(), False) for f in files])
            for i, lab in enumerate(a["labels"], 1):
                rng = resolve_label(src.lines, lab)
                c = {"id": f"c{i}", "name": lab["name"], "summary": lab["name"], "kind": "question", "role": "task",
                     "ranges": [list(rng)], "genre": lab["genre"], "ops": lab.get("ops") or [], "needs": [], "used_by": []}
                items.append({"file": a["md"], "label": lab, "src": src, "concept": c, "answers": answers.get(lab["answers"], {})})
        return items
    answers = importlib.import_module(f"samples.{d}.answers").ANSWERS
    items = []
    for f in spec["files"]:
        path = ROOT / "samples" / d / f["file"]
        if f.get("docs"):   # D단계 논문 읽기: 과제 글 + 첨부 PDF를 한 자료로 (업로드에서 파일 여러 개를 함께 올린 것과 같음)
            names = [f["file"]] + f["docs"]
            src = ingest_many([(n, (ROOT / "samples" / d / n).read_bytes(), False) for n in names])
        else:
            src = ingest(path.read_bytes(), path.name)
        for i, lab in enumerate(f["labels"], 1):
            rng = resolve_label(src.lines, lab)
            c = {"id": f"c{i}", "name": lab["name"], "summary": lab["name"], "kind": "question", "role": "task",
                 "ranges": [list(rng)], "genre": lab["genre"], "needs": [], "used_by": []}
            items.append({"file": f["file"], "label": lab, "src": src, "concept": c, "answers": answers.get(lab.get("answers"), {})})
    return items


def reason_kind(r: str) -> str:
    for k, pat in (("식 변형 유출", "식 변형"), ("목표 언어 글", "문장이 너무 깁니다"), ("정답 문장 유출", "채점 포인트와 거의 같은"),
                   ("일반 지식 비율", "일반 지식"), ("범주 누락", "범주의 포인트가 없습니다"), ("필수 블록", "필수 블록"),
                   ("포인트 수", "유효한 루브릭 포인트"), ("근거 줄", "줄 범위"), ("언어 섞임", "한자"), ("JSON", "JSON")):
        if pat in r:
            return k
    return "기타"


async def make_bundles(items, provider: str) -> dict:
    out = {}
    for it in items:
        c, src = it["concept"], it["src"]
        att: list[dict] = []

        async def on_attempt(rec, v):
            att.append({"attempt": rec.attempt, "status": rec.verdict, "reasons": rec.reasons})
        t0 = time.time()
        with use_provider(provider):
            b, reasons, n = await generate_bundle(LLM(None), src, c, [c], "explain", None, [], f"A-{it['label']['answers']}",
                                                  on_attempt=on_attempt)
        key = it["label"]["answers"]
        out[key] = {"ok": b is not None, "attempts": n, "log": att, "bundle": b, "seconds": round(time.time() - t0, 1)}
        print(f"bundle {key:5s} {'ok ' if b else 'FAIL'} attempts={n} "
              + " | ".join(reason_kind(r) for a in att for r in a["reasons"]), flush=True)
    return out


def blob(r: dict) -> str:
    parts = [x["comment"] for x in r["items"]] + [x["text"] + " " + (x.get("quote") or "") for x in r["issues"]]
    parts += [x["comment"] + " " + x.get("quote", "") for x in r.get("steps") or []] + [r.get("next_step") or ""]
    parts += [d["text"] for d in r["deterministic"] if d["ok"] is False]
    return "\n".join(parts)


async def run_checks(items, bundles: dict, provider: str) -> list[dict]:
    rows = []
    for it in items:
        key = it["label"]["answers"]
        b = (bundles.get(key) or {}).get("bundle")
        if not b:
            print(f"check {key}: 번들 없음 → 건너뜀", flush=True)
            continue
        for kind, ans in it["answers"].items():
            text = ans if isinstance(ans, str) else ans["text"]
            t0 = time.time()
            with use_provider(provider):
                r = await check_submission(LLM(None), it["src"], it["concept"], b["rubric"], text, job_id=f"A-{key}")
            row = {"key": key, "name": it["label"]["name"], "genre": it["concept"]["genre"], "answer": kind, "verdict": r["verdict"],
                   "llm_ok": r["llm_ok"], "det": [(d["id"], d["ok"]) for d in r["deterministic"]],
                   "items": [(x["id"], x["status"]) for x in r["items"]], "steps": r.get("steps") or [], "issues": r["issues"],
                   "comments": [x["comment"] for x in r["items"]], "next_step": r.get("next_step"), "seconds": round(time.time() - t0, 1),
                   # v2 심각도: 판정 근거 (major 수, minor 수 — 항목·이슈·단계 합)
                   "major": sum(x.get("severity") == "major" for x in r["issues"] + (r.get("steps") or []))
                            + sum(x["status"] == "issue" and x.get("severity") == "major" for x in r["items"]),
                   "minor": sum(x.get("severity") == "minor" for x in r["issues"] + (r.get("steps") or []))
                            + sum(x["status"] == "issue" and x.get("severity") == "minor" for x in r["items"])}
            text_all = blob(r).lower()
            if it["concept"]["genre"] == "proof":
                if kind == "correct":
                    row["flaw_found"] = None
                elif kind == "base":
                    row["flaw_found"] = any(d[0] == "proof_base" and d[1] is False for d in row["det"]) or bool(FLAW_PAT["base"].search(text_all))
                elif kind in FLAW_PAT:
                    row["flaw_found"] = bool(FLAW_PAT[kind].search(text_all))
                else:   # gap, wrong_step: 단계 지적이나 이슈가 하나라도
                    row["flaw_found"] = bool(row["steps"]) or any(s == "issue" for _, s in row["items"])
            else:
                planted = ans.get("planted") or []
                det_bad = {d[0] for d in row["det"] if d[1] is False}
                row["planted"] = [{"type": p["type"],
                                   "found": any(k in det_bad or k.lower() in text_all for k in p["keys"])} for p in planted]
                row["fp_issues"] = (sum(1 for x in r["issues"] if x.get("type") in ("grammar", "spelling")) if kind == "clean" else None)
            rows.append(row)
            print(f"check {key:5s} {kind:10s} {r['verdict']:13s} steps={len(row['steps'])} issues={len(r['issues'])} "
                  + (f"flaw={row.get('flaw_found')}" if "flaw_found" in row else
                     f"planted={sum(p['found'] for p in row['planted'])}/{len(row['planted'])}"), flush=True)
    return rows


def report(set_name: str, bundles: dict, rows: list[dict], started: str, provider: str) -> str:
    L = [f"# A단계 평가: {set_name}", "", f"- 시각: {started} · 공급자 `{provider}`", ""]
    if bundles:
        n_ok = sum(b["ok"] for b in bundles.values())
        rk = collections.Counter(reason_kind(r) for b in bundles.values() for a in b["log"] for r in a["reasons"])
        L += ["## 번들 생성", "", f"- 통과 {n_ok}/{len(bundles)} · 평균 시도 {sum(b['attempts'] for b in bundles.values()) / max(1, len(bundles)):.2f}"
              f" · 첫 시도 통과 {sum(1 for b in bundles.values() if b['ok'] and b['attempts'] == 1)}",
              "- 반려 사유 (시도 전체): " + (", ".join(f"{k} {v}" for k, v in rk.most_common()) or "없음"), "",
              "| 문제 | 결과 | 시도 | 반려 사유 |", "| --- | --- | --- | --- |"]
        for k, b in bundles.items():
            rs = "; ".join(r[:70] for a in b["log"] for r in a["reasons"]) or "-"
            L.append(f"| {k} | {'통과' if b['ok'] else '**실패**'} | {b['attempts']} | {rs} |")
        L.append("")
    if not rows:
        return "\n".join(L) + "\n"
    if set_name.startswith("proof") or (rows and rows[0].get("genre") == "proof"):
        by = collections.defaultdict(list)
        for r in rows:
            by[r["answer"]].append(r)
        L += ["## 증명 답안 점검", "", "| 답안 종류 | 수 | 기대 판정 맞음 | 틀린 이유를 짚음 |", "| --- | --- | --- | --- |"]
        for kind, rs in sorted(by.items()):
            good = sum((r["verdict"] == "looks_correct") == (kind == "correct") for r in rs)
            ff = [r["flaw_found"] for r in rs if r["flaw_found"] is not None]
            L.append(f"| {kind} | {len(rs)} | {good}/{len(rs)} | {f'{sum(ff)}/{len(ff)}' if ff else '-'} |")
        wrong = [r for r in rows if r["answer"] != "correct"]
        corr = [r for r in rows if r["answer"] == "correct"]
        L += ["", f"- 맞는 증명을 맞다고 함: {sum(r['verdict'] == 'looks_correct' for r in corr)}/{len(corr)}",
              f"- 틀린 증명을 통과시키지 않음: {sum(r['verdict'] != 'looks_correct' for r in wrong)}/{len(wrong)}",
              f"- 틀린 이유를 짚음: {sum(bool(r['flaw_found']) for r in wrong)}/{len(wrong)}", "",
              "## 판정이 기대와 다른 것", ""]
        for r in rows:
            if (r["verdict"] == "looks_correct") != (r["answer"] == "correct") or r.get("flaw_found") is False:
                L.append(f"**{r['key']} {r['name']} · {r['answer']}** → {r['verdict']} (짚음: {r.get('flaw_found')})")
                L += [f"- 자동 점검: {r['det']}"] + [f"- {s}: {c}" for (_, s), c in zip(r["items"], r["comments"])]
                L += [f"- 단계 {s['n']} {s['status']}: {s['comment']}" for s in r["steps"]]
                L += [f"- 이슈: {x['text']}" for x in r["issues"]] + [""]
    else:
        pl = [(r, p) for r in rows for p in r.get("planted") or []]
        by = collections.defaultdict(list)
        for _, p in pl:
            by[p["type"]].append(p["found"])
        L += [{"data": "## 데이터 분석 답안 점검", "lab": "## 실험 보고서 초안 점검", "reading_real": "## 읽기 답안 점검",
               "case_real": "## 사례 분석 답안 점검", "design": "## 설계 답안 점검", "logic_real": "## 회로 설계 답안 점검",
               "proposal_real": "## 기획서·발표 초안 점검", "paper_real": "## 논문 읽기 답안 점검"}.get(
                  set_name, "## 외국어 답안 점검" if set_name.startswith("language") else "## 답안 점검"), "",
              f"- 심은 오류 탐지: {sum(p['found'] for _, p in pl)}/{len(pl)}",
              "- 종류별: " + ", ".join(f"{k} {sum(v)}/{len(v)}" for k, v in sorted(by.items())),
              f"- 깨끗한 답안의 문법·철자 지적(오탐 후보): {sum(r['fp_issues'] or 0 for r in rows if r['answer'] == 'clean')}개 / "
              f"답안 {sum(1 for r in rows if r['answer'] == 'clean')}개", "",
              "| 문제 | 답안 | 판정 | 기대 | 탐지 | 이슈 |", "| --- | --- | --- | --- | --- | --- |"]
        exp = {"clean": ("looks_correct",), "errors": ("needs_work", "incomplete"), "wrong_lang": ("incomplete",),
               "correct": ("looks_correct",), "good": ("looks_correct",),   # B단계
               "good_a": ("looks_correct",), "good_b": ("looks_correct",)}  # C단계 사례: 결론이 달라도 맞는 답: 맞는 답안, 나머지(numbers·causal·pvalue·sign·skew)는 아래 기본값
        exp = collections.defaultdict(lambda: ("needs_work", "incomplete"), exp)
        for r in rows:
            ok = r["verdict"] in exp[r["answer"]]
            L.append(f"| {r['key']} {r['name']} | {r['answer']} | {r['verdict']} | {'예' if ok else '**아니오**'} | "
                     f"{sum(p['found'] for p in r['planted'])}/{len(r['planted'])} | {len(r['issues'])} |")
        L += ["", "## 이슈 목록 (직접 쓴 답안이라 실어도 됨)", ""]
        for r in rows:
            L.append(f"**{r['key']} · {r['answer']}** ({r['verdict']}) 놓친 것: "
                     + (", ".join(p["type"] for p in r["planted"] if not p["found"]) or "없음"))
            L += [f"- [{x.get('type') or '-'}] “{x.get('quote') or ''}” {x['text']}" for x in r["issues"]] + [""]
    return "\n".join(L) + "\n"


async def extract_eval(items, provider: str) -> list[dict]:
    """B단계: 과제 글 + 데이터로 추출 → 문항마다 genre=data와 ops(연산 이름·열)가 라벨과 맞는지."""
    from otp_ai.generate import extract_concepts
    from otp_ai.stats import parse_op
    rows, seen = [], set()
    for it in items:
        if id(it["src"]) in seen:
            continue
        seen.add(id(it["src"]))
        labs = [x for x in items if x["src"] is it["src"]]
        with use_provider(provider):
            ex = await extract_concepts(LLM(None), it["src"], None, f"B-extract-{it['file']}", scope="solve")
        tasks = [c for c in ex.concepts if c.get("role") == "task"]

        def norm(x):   # 9.8과 9.80, 공백 차이는 같게
            try:
                return f"{float(x):g}"
            except ValueError:
                return x.lower().replace(" ", "")

        def key(o):
            op = parse_op(o)
            return op.name, tuple(sorted((k, tuple(sorted(norm(x) for x in v)) if isinstance(v, list) else norm(v))
                                         for k, v in op.args.items()))
        for lab in labs:
            r0 = lab["concept"]["ranges"][0]
            c = next((c for c in tasks if any(s <= r0[1] and r0[0] <= e for s, e in c["ranges"])), None)
            want = {key(o) for o in lab["label"].get("ops") or []}
            got = set()
            for o in (c or {}).get("ops") or []:
                try:
                    got.add(key(o))
                except Exception:
                    pass
            rows.append({"key": lab["label"]["answers"], "found": c is not None, "genre": (c or {}).get("genre"), "want_genre": lab["label"]["genre"],
                         "ops": (c or {}).get("ops"), "ops_ok": bool(want) and want <= got, "op_name_ok": {w[0] for w in want} <= {g[0] for g in got}})
            print(f"extract {lab['label']['answers']:5s} genre={rows[-1]['genre']} ops={rows[-1]['ops']} ok={rows[-1]['ops_ok']}", flush=True)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=list(SETS), required=True)
    ap.add_argument("--provider", default="local")
    ap.add_argument("--tag", default=None)
    ap.add_argument("--bundles", default=None, help="이전 실행의 bundles.json (번들 생성 건너뜀)")
    ap.add_argument("--only", default=None, help="bundles | checks")
    ap.add_argument("--extract", action="store_true", help="B단계: 추출(genre·ops)도 잰다")
    ap.add_argument("--first", type=int, default=0, help="앞에서 N개 문제만 (API 스모크용)")
    a = ap.parse_args()
    started = datetime.now()
    out = ROOT / "eval" / "results" / f"{started:%Y%m%d_%H%M%S}_{a.tag or 'A_' + a.set}"
    out.mkdir(parents=True)
    items = load_items(a.set)
    if a.first:
        items = items[:a.first]
    ext = asyncio.run(extract_eval(items, a.provider)) if a.extract else []
    if ext:
        (out / "extract.json").write_text(json.dumps(ext, ensure_ascii=False, indent=1))
    if a.bundles:
        bundles = json.loads(Path(a.bundles).read_text())
    else:
        bundles = asyncio.run(make_bundles(items, a.provider))
        (out / "bundles.json").write_text(json.dumps(bundles, ensure_ascii=False, indent=1))
    rows = [] if a.only == "bundles" else asyncio.run(run_checks(items, bundles, a.provider))
    (out / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    rep = report(a.set, {} if a.bundles else bundles, rows, started.isoformat(timespec="seconds"), a.provider)
    if ext:
        rep += ("\n## 추출 (genre·ops)\n\n"
                f"- 문항 찾음 {sum(r['found'] for r in ext)}/{len(ext)}, genre 맞음 {sum(r['genre'] == r['want_genre'] for r in ext)}/{len(ext)}, "
                f"연산 종류 맞음 {sum(r['op_name_ok'] for r in ext)}/{len(ext)}, 연산·열까지 맞음 {sum(r['ops_ok'] for r in ext)}/{len(ext)}\n\n"
                + "\n".join(f"- {r['key']}: genre={r['genre']} ops={r['ops']}" for r in ext) + "\n")
    if USAGE:
        rep += "\n" + "\n".join(usage_lines())
        (out / "usage.json").write_text(json.dumps(USAGE, ensure_ascii=False, indent=1))
    (out / "report.md").write_text(rep)
    print("→", out / "report.md")


if __name__ == "__main__":
    main()
