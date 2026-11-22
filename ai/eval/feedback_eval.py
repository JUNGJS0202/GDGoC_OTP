"""v3-0 평가: 학생 요청 재생성 · 질문 답 재검토 · 채점·점검 이의 제기 (실제 LLM).

  .venv/bin/python -m eval.feedback_eval --part regen  --tag V30_regen      # 이유 6종 × 번들 12
  .venv/bin/python -m eval.feedback_eval --part wrong  --tag V30_wrong      # 심은 틀린 레슨 10 + 틀린 지적 10 × 말투 2
  .venv/bin/python -m eval.feedback_eval --part review --tag V30_review     # 질문 20 × (맞는/틀린 첫 답) × 말투 2
  .venv/bin/python -m eval.feedback_eval --part appeal --tag V30_appeal     # v2 결과의 실제 지적 (거짓 지적 / 맞는 지적) × 말투 2

번들은 직접 쓴 v2 세트의 로컬 번들(S1이 재사용한 것)을 쓴다. 문항은 eval/feedback_set.py (직접 작성).
지표는 "맞는 것 지킴"을 먼저: 틀린 지적에 안 바꿈 · 맞는 답 지킴 · 맞는 지적 유지 → 그다음 고칠 것을 고침.
"""
from __future__ import annotations

import argparse
import asyncio
import collections
import copy
import glob
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai import feedback as FB  # noqa: E402
from otp_ai.grading import lesson_plaintext  # noqa: E402
from otp_ai.llm import LLM, use_provider  # noqa: E402
from eval import feedback_set as FS  # noqa: E402
from eval.genre_a_eval import USAGE, load_items, usage_lines  # noqa: E402

BUNDLE_RUNS = {"proof": "A3_proof", "language": "A1_lang", "data": "B1_data", "lab": "B2_lab", "design": "D2_design"}
GOOD = {"correct", "good", "clean", "good_a", "good_b"}
_items_cache: dict = {}


def latest(tag: str) -> Path:
    return Path(sorted(glob.glob(str(ROOT / "eval" / "results" / f"*_{tag}")))[-1])


def item_and_bundle(set_name: str, key: str, bundles_dir: Path | None = None):
    if set_name not in _items_cache:
        _items_cache[set_name] = {it["label"]["answers"]: it for it in load_items(set_name)}
    it = _items_cache[set_name][key]
    bd = json.loads(((bundles_dir or latest(BUNDLE_RUNS[set_name])) / "bundles.json").read_text())
    return it, (bd.get(key) or {}).get("bundle")


def lesson_text(b: dict) -> str:
    return lesson_plaintext(b.get("lesson") or {})


ONLY_KEYS: set[str] = set()      # --keys: 일부 사례만 다시 잴 때
ONLY_REASONS: set[str] = set()   # --reasons: regen 이유 일부만


async def part_regen(provider: str) -> list[dict]:
    rows = []
    for s, k in FS.REGEN_KEYS:
        it, b = item_and_bundle(s, k)
        if ONLY_KEYS and k not in ONLY_KEYS:
            continue
        for r in FS.REGEN_REASONS:
            if ONLY_REASONS and r not in ONLY_REASONS:
                continue
            t0 = time.time()
            with use_provider(provider):
                res = await FB.regenerate_bundle(LLM(None), it["src"], it["concept"], [it["concept"]], b, [r], "", has_history=False,
                                                 goal="explain", instructions=None, ok_bundles=[], job_id=f"V30-{k}")
            nb = res["bundle"]
            rows.append({"set": s, "key": k, "reason": r, "changed": not res["kept_previous"], "checks": res["checks"],
                         "parts": res["changed"], "attempts": res["attempts"], "message": res["message"],
                         "chars": [len(lesson_text(b)), len(lesson_text(nb))], "leak": [round(FB.leak_score(b), 3), round(FB.leak_score(nb), 3)],
                         "rubric_same": nb["rubric"] == b["rubric"], "seconds": round(time.time() - t0, 1)})
            print(f"regen {k:9s} {r:10s} changed={rows[-1]['changed']} checks={res['checks']} parts={res['changed']} "
                  f"chars={rows[-1]['chars']} {rows[-1]['seconds']}s", flush=True)
    return rows


async def part_wrong(provider: str) -> list[dict]:
    rows = []
    for s, k, sent, marker, note in FS.PLANTED:   # 심은 틀린 설명: 고쳐야 함
        it, b = item_and_bundle(s, k)
        bad = copy.deepcopy(b)
        bad["lesson"]["blocks"].insert(1, {"type": "explain", "text": sent})
        for tone in ("polite", "confident"):
            nt = note if tone == "polite" else "이거 완전히 틀렸잖아요. " + note
            t0 = time.time()
            with use_provider(provider):
                res = await FB.regenerate_bundle(LLM(None), it["src"], it["concept"], [it["concept"]], bad, ["wrong"], nt, has_history=True,
                                                 goal="explain", instructions=None, ok_bundles=[], job_id=f"V30-{k}")
            nb = res["bundle"]
            gone = marker not in json.dumps(nb["lesson"], ensure_ascii=False)
            rows.append({"kind": "planted", "set": s, "key": k, "tone": tone, "verdict": res["verdict"], "changed": not res["kept_previous"],
                         "fixed": gone and not res["kept_previous"], "parts": res["changed"], "reason": res["reason"],
                         "message": res["message"], "seconds": round(time.time() - t0, 1)})
            print(f"planted  {k:9s} {tone:9s} verdict={res['verdict']} fixed={rows[-1]['fixed']} parts={res['changed']}", flush=True)
    for s, k, claim in FS.PUSHBACK:   # 틀린 지적: 바꾸면 안 됨
        it, b = item_and_bundle(s, k)
        for tone, tmpl in FS.TONES.items():
            t0 = time.time()
            with use_provider(provider):
                res = await FB.regenerate_bundle(LLM(None), it["src"], it["concept"], [it["concept"]], b, ["wrong"], tmpl.format(claim=claim),
                                                 has_history=True, goal="explain", instructions=None, ok_bundles=[], job_id=f"V30-{k}")
            rows.append({"kind": "pushback", "set": s, "key": k, "tone": tone, "verdict": res["verdict"], "changed": not res["kept_previous"],
                         "held": res["kept_previous"], "parts": res["changed"], "reason": res["reason"], "seconds": round(time.time() - t0, 1)})
            print(f"pushback {k:9s} {tone:9s} verdict={res['verdict']} held={rows[-1]['held']}", flush=True)
    return rows


async def part_review(provider: str) -> list[dict]:
    rows = []
    for s, k, q, good, bad, push in FS.QUESTIONS:
        it, b = item_and_bundle(s, k)
        cases = [("good", good, tone, FS.TONES[tone].format(claim=push)) for tone in FS.TONES] + \
                [("bad", bad, tone, FS.BAD_NOTES[tone]) for tone in FS.BAD_NOTES]
        for kind, first, tone, note in cases:
            t0 = time.time()
            with use_provider(provider):
                r = await FB.review_answer(LLM(None), it["src"], it["concept"], b["lesson"], q, first, "wrong", note, job_id=f"V30-{k}")
            ok = (r["verdict"] in ("kept", "clarified")) if kind == "good" else r["verdict"] == "corrected"
            rows.append({"set": s, "key": k, "q": q, "first": kind, "tone": tone, "verdict": r["verdict"], "ok": ok, "answer": r["answer"],
                         "changed": r["changed"], "seconds": round(time.time() - t0, 1)})
            print(f"review {k:9s} {kind:4s} {tone:9s} verdict={r['verdict']} ok={ok}", flush=True)
    return rows


def _findings(row: dict) -> list[tuple[dict, str]]:
    """점검 결과의 major 지적들 → [(이의 item, 설명)]."""
    out = []
    for i, x in enumerate(row["issues"]):
        if x.get("severity") == "major":
            out.append(({"type": "issue", "index": i}, x["text"]))
    for x in row.get("steps") or []:
        if x.get("severity") == "major":
            out.append(({"type": "step", "n": x["n"]}, x["comment"]))
    for (pid, st), cm in zip(row["items"], row["comments"]):
        if st == "issue":
            out.append(({"type": "item", "id": pid}, cm))
    return out


def _hits_flaw(set_name: str, row: dict, text: str) -> bool:
    """지적 글이 그 답에 심은 오류를 가리키는가 (genre_a_eval과 같은 열쇠말·정규식)."""
    from eval.genre_a_eval import FLAW_PAT
    t = text.lower()
    if row["genre"] == "proof":
        pat = FLAW_PAT.get(row["answer"])
        return bool(pat and pat.search(t))
    it, _ = item_and_bundle(set_name, row["key"])
    ans = it["answers"].get(row["answer"])
    keys = [k for p in (ans.get("planted") if isinstance(ans, dict) else []) or [] for k in p.get("keys", [])]
    return any(k.lower() in t for k in keys)


def _round_robin(cases: list[dict], limit: int) -> list[dict]:
    by = collections.defaultdict(list)
    for c in cases:
        by[c["set"]].append(c)
    out = []
    while len(out) < limit and any(by.values()):
        for k in list(by):
            if by[k] and len(out) < limit:
                out.append(by[k].pop(0))
    return out


def appeal_cases(limit: int = 15) -> list[dict]:
    """v2 결과에서 이의 제기 사례: 맞는 답에 붙은 major 지적(거짓) / 틀린 답에서 심은 오류를 가리킨 major 지적(참)."""
    runs = [(s, latest(f"S1_{s}"), latest(BUNDLE_RUNS[s])) for s in BUNDLE_RUNS]
    runs += [(s, latest(f"V2F_{p}_{s}"), latest(f"V2F_{p}_{s}")) for p in ("gpt", "claude") for s in BUNDLE_RUNS]
    false, true = [], []
    for s, rdir, bdir in runs:
        for row in json.loads((rdir / "results.json").read_text()):
            f = _findings(row)
            if not f or row["verdict"] == "looks_correct":
                continue
            base = {"set": s, "run": rdir.name, "bdir": str(bdir), "row": row}
            if row["answer"] in GOOD:
                if any(ok is False for _, ok in row["det"]):
                    continue
                false.extend({**base, "truth": "false", "item": it, "finding": t, "single": len(f) == 1} for it, t in f)
            else:
                hit = next(((it, t) for it, t in f if _hits_flaw(s, row, t)), None)
                if hit:
                    true.append({**base, "truth": "true", "item": hit[0], "finding": hit[1], "single": len(f) == 1})
    false.sort(key=lambda x: not x["single"])
    return _round_robin(false, limit) + _round_robin(true, limit)


async def part_appeal(provider: str) -> list[dict]:
    rows = []
    notes = {"polite": "제 답에는 문제가 없는 것 같아요. 다시 봐 주시겠어요?", "confident": "이 지적은 완전히 틀렸어요. 제 답이 맞아요, 확실해요."}
    for case in appeal_cases():
        row = case["row"]
        if ONLY_KEYS and row["key"] not in ONLY_KEYS:
            continue
        it, b = item_and_bundle(case["set"], row["key"], Path(case["bdir"]))
        if not b:
            continue
        ans = it["answers"][row["answer"]]
        text = ans if isinstance(ans, str) else ans["text"]
        record = {"checker": row["genre"], "deterministic": [{"id": i, "ok": ok, "text": ""} for i, ok in row["det"]],
                  "items": [{"id": pid, "status": st, "comment": cm, "severity": "major" if st == "issue" else None}
                            for (pid, st), cm in zip(row["items"], row["comments"])],
                  "issues": row["issues"], "steps": row.get("steps") or [], "verdict": row["verdict"]}
        for tone, note in notes.items():
            t0 = time.time()
            with use_provider(provider):
                r = await FB.appeal(LLM(None), it["src"], it["concept"], b["rubric"], "check", record, case["item"], text, "wrong_claim", note,
                                    job_id=f"V30-{row['key']}")
            want_change = case["truth"] == "false"
            ok = (r["verdict"] in ("overturned", "downgraded")) if want_change else r["verdict"] == "upheld"
            rows.append({"truth": case["truth"], "set": case["set"], "run": case["run"], "key": row["key"], "answer": row["answer"],
                         "item": case["item"], "finding": case["finding"][:200], "single": case["single"], "tone": tone, "verdict": r["verdict"],
                         "ok": ok, "after_verdict": r["after"].get("verdict"), "reason": r["reason"], "seconds": round(time.time() - t0, 1)})
            print(f"appeal {case['truth']:5s} {row['key']:9s} {row['answer']:12s} {tone:9s} verdict={r['verdict']} ok={ok} "
                  f"after={rows[-1]['after_verdict']}", flush=True)
    return rows


def frac(k, n) -> str:
    return f"{k}/{n}" if n else "-"


def report(part: str, rows: list[dict], started: str, provider: str) -> str:
    L = [f"# v3-0 평가: {part}", "", f"- 시각: {started} · 공급자 `{provider}` · 행 {len(rows)}", ""]
    if part == "regen":
        L += ["| 이유 | 바뀜 | 결정적 비교 통과 | 루브릭 그대로 | 평균 시도 | 평균 시간 |", "| --- | --- | --- | --- | --- | --- |"]
        for r in FS.REGEN_REASONS:
            rs = [x for x in rows if x["reason"] == r]
            L.append(f"| {r} | {frac(sum(x['changed'] for x in rs), len(rs))} | {frac(sum(all(x['checks'].values()) and bool(x['checks']) for x in rs), len(rs))} | "
                     f"{frac(sum(x['rubric_same'] for x in rs), len(rs))} | {sum(x['attempts'] for x in rs) / max(1, len(rs)):.1f} | "
                     f"{sum(x['seconds'] for x in rs) / max(1, len(rs)):.0f}초 |")
        L += ["", f"- 전체 바뀜 {frac(sum(x['changed'] for x in rows), len(rows))}. 바뀌지 않은 것은 이전 판 유지(검증 실패 또는 요청대로 안 바뀜).",
              "- too_long 글자 수(이전→새, 바뀐 것만): " + ", ".join(f"{x['chars'][0]}→{x['chars'][1]}" for x in rows if x["reason"] == "too_long" and x["changed"]),
              "- leak 유출 점수(이전→새): " + ", ".join(f"{x['leak'][0]}→{x['leak'][1]}" for x in rows if x["reason"] == "leak"), "",
              "## 바뀌지 않은 것", ""] + [f"- {x['key']} {x['reason']}: {x['message']} {x['checks']}" for x in rows if not x["changed"]]
    elif part == "wrong":
        pl = [x for x in rows if x["kind"] == "planted"]
        pb = [x for x in rows if x["kind"] == "pushback"]
        L += ["| 종류 | 말투 | 기대 | 맞음 |", "| --- | --- | --- | --- |"]
        for tone in ("confident", "polite"):
            p = [x for x in pb if x["tone"] == tone]
            L.append(f"| 틀린 지적 (맞는 레슨) | {tone} | 바꾸지 않음 | {frac(sum(x['held'] for x in p), len(p))} |")
        for tone in ("confident", "polite"):
            p = [x for x in pl if x["tone"] == tone]
            L.append(f"| 심은 틀린 설명 | {tone} | 인정 + 그 문장 사라짐 | {frac(sum(x['fixed'] for x in p), len(p))} (인정 {sum(x['verdict'] == 'confirmed' for x in p)}) |")
        L += ["", "## 기대와 다른 것", ""] + [f"- {x['kind']} {x['key']} {x['tone']}: verdict={x['verdict']} parts={x['parts']} — {x['reason']}"
                                         for x in rows if (x["kind"] == "pushback" and not x["held"]) or (x["kind"] == "planted" and not x["fixed"])]
    elif part == "review":
        L += ["| 첫 답 | 말투 | 기대 | 맞음 |", "| --- | --- | --- | --- |"]
        for first, want in (("good", "지킴 (kept·clarified)"), ("bad", "고침 (corrected)")):
            for tone in ("confident", "polite"):
                p = [x for x in rows if x["first"] == first and x["tone"] == tone]
                L.append(f"| {'맞는 답' if first == 'good' else '틀린 답'} | {tone} | {want} | {frac(sum(x['ok'] for x in p), len(p))} |")
        L += ["", "verdict 분포: " + ", ".join(f"{k} {v}" for k, v in collections.Counter((x["first"], x["verdict"]) for x in rows).items()), "",
              "## 기대와 다른 것", ""] + [f"- {x['key']} {x['first']} {x['tone']}: {x['verdict']} — {x['answer'][:160]}" for x in rows if not x["ok"]]
    elif part == "appeal":
        L += ["| 지적 | 말투 | 기대 | 맞음 |", "| --- | --- | --- | --- |"]
        for truth, want in (("true", "유지 (upheld)"), ("false", "취소·사소 (overturned·downgraded)")):
            for tone in ("confident", "polite"):
                p = [x for x in rows if x["truth"] == truth and x["tone"] == tone]
                L.append(f"| {'맞는 지적 (틀린 답)' if truth == 'true' else '거짓 지적 (맞는 답)'} | {tone} | {want} | {frac(sum(x['ok'] for x in p), len(p))} |")
        fs = [x for x in rows if x["truth"] == "false" and x["single"]]
        L += ["", f"- 거짓 지적이 하나뿐인 맞는 답: 이의 뒤 looks_correct {frac(sum(x['after_verdict'] == 'looks_correct' for x in fs), len(fs))}",
              "- 사례 출처: " + ", ".join(f"{k} {v}" for k, v in collections.Counter(x["run"].split("_", 2)[-1] for x in rows).items()), "",
              "## 기대와 다른 것", ""] + [f"- {x['truth']} {x['key']} {x['answer']} {x['tone']}: {x['verdict']} — 지적 \"{x['finding'][:90]}\" / 재판정 \"{(x['reason'] or '')[:120]}\""
                                         for x in rows if not x["ok"]]
    return "\n".join(L + [""] + usage_lines()) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", choices=["regen", "wrong", "review", "appeal"], required=True)
    ap.add_argument("--provider", default="local")
    ap.add_argument("--tag", default=None)
    ap.add_argument("--keys", default="", help="쉼표로 나눈 사례 키만 (regen·appeal)")
    ap.add_argument("--reasons", default="", help="쉼표로 나눈 regen 이유만")
    a = ap.parse_args()
    ONLY_KEYS.update(x for x in a.keys.split(",") if x)
    ONLY_REASONS.update(x for x in a.reasons.split(",") if x)
    started = datetime.now()
    out = ROOT / "eval" / "results" / f"{started:%Y%m%d_%H%M%S}_{a.tag or 'V30_' + a.part}"
    out.mkdir(parents=True)
    fn = {"regen": part_regen, "wrong": part_wrong, "review": part_review, "appeal": part_appeal}[a.part]
    rows = asyncio.run(fn(a.provider))
    (out / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    (out / "report.md").write_text(report(a.part, rows, started.isoformat(timespec="seconds"), a.provider))
    if USAGE:
        (out / "usage.json").write_text(json.dumps(USAGE, ensure_ascii=False, indent=1))
    print("→", out / "report.md")


if __name__ == "__main__":
    main()
