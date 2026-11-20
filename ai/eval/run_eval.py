"""검증셋 평가 실행기 (운영.md §7).

  python -m eval.run_eval --set all                 # valset + edge + grading
  python -m eval.run_eval --set lang --scope solve  # 1단계: 언어별 검증셋(valset_lang) + 비정상 입력(edge_lang)
  python -m eval.run_eval --set big --scope solve   # 1단계: 긴 과제 4개 (valset_big)
  python -m eval.run_eval --set text --scope solve  # 2단계: 글 과제·지시문+코드 (valset_text) + 글 문제 채점 정답 세트
  python -m eval.run_eval --set algo --scope solve  # 2단계: 알고리즘 문제 9개 (valset_algo)
  python -m eval.run_eval --set pdf --scope solve   # 3단계: PDF (valset_pdf + edge_pdf)
  python -m eval.run_eval --set valset --files 01_fc_layer.py 03_text_stats.py
  python -m eval.run_eval --set valset --opt json_mode=two_stage --tag twostage --repeat 3

결과: eval/results/<시각>_<tag>/{report.md, results.json, calls.jsonl}
  - report.md만 저장소에 올린다. results.json, calls.jsonl(LLM 호출 원문)은 .gitignore.
  - 실행: ai/ 디렉터리에서  python -m eval.run_eval ...
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai import grading as G  # noqa: E402
from otp_ai.config import settings  # noqa: E402
from otp_ai.ingest.source import IngestError, ingest, ingest_many  # noqa: E402
from otp_ai.ingest.todos import TodoSite, covered  # noqa: E402
from otp_ai.llm import LLM  # noqa: E402
from otp_ai.runner import JobResult, run_job as _run_job  # noqa: E402

SETS = ROOT / "eval" / "sets"
VAL = ROOT / "samples" / "valset"
EDGE = ROOT / "samples" / "edge"
VAL_LANG = ROOT / "samples" / "valset_lang"
EDGE_LANG = ROOT / "samples" / "edge_lang"
VAL_BIG = ROOT / "samples" / "valset_big"
VAL_TEXT = ROOT / "samples" / "valset_text"
VAL_PDF = ROOT / "samples" / "valset_pdf"
EDGE_PDF = ROOT / "samples" / "edge_pdf"
VAL_ALGO = ROOT / "samples" / "valset_algo"
SECONDS_PER_CONCEPT = 180  # 대기 시뮬레이션: 학습자가 개념 하나에 쓰는 시간 가정


# ------------------------------------------------------------------ 라벨 → 줄 범위

def resolve_label(lines: list[str], lab: dict) -> tuple[int, int] | None:
    start_from = 0
    if lab.get("after"):
        start_from = next((i for i, ln in enumerate(lines) if lab["after"] in ln), 0)
    idx = next((i for i in range(start_from, len(lines)) if lab["find"] in lines[i]), None)
    if idx is None:
        return None
    s = idx + 1 - int(lab.get("with_prev", 0))
    if "lines_after" in lab:
        return (s, min(len(lines), idx + 1 + int(lab["lines_after"])))
    ind = len(lines[idx]) - len(lines[idx].lstrip())
    e = idx + 1
    for j in range(idx + 1, len(lines)):
        ln = lines[j]
        if ln.startswith("# %% [cell"):
            break
        if ln.strip() and len(ln) - len(ln.lstrip()) <= ind:
            break
        if ln.strip():
            e = j + 1
    # 중괄호 언어: 같은 들여쓰기의 닫는 `}` 줄까지 (파이썬 라벨에는 해당 없음)
    nxt = next((j for j in range(e, len(lines)) if lines[j].strip()), None)
    if nxt is not None and lines[nxt].lstrip().startswith("}") and len(lines[nxt]) - len(lines[nxt].lstrip()) == ind:
        e = nxt + 1
    return (s, e)


def overlap(a: list[tuple[int, int]], b: tuple[int, int]) -> int:
    sa = set()
    for s, e in a:
        sa.update(range(s, e + 1))
    return len(sa & set(range(b[0], b[1] + 1)))


def size(rs: list[tuple[int, int]]) -> int:
    sa = set()
    for s, e in rs:
        sa.update(range(s, e + 1))
    return len(sa)


def match(pred: list[dict], labels: list[dict]) -> dict:
    """pred 개념 ↔ 라벨 매칭. 겹침이 라벨의 50% 이상 + 예측의 20% 이상이면 맞음."""
    pairs = []
    for i, p in enumerate(pred):
        pr = [tuple(r) for r in p["ranges"]]
        for j, lab in enumerate(labels):
            if not lab.get("range"):
                continue
            ov = overlap(pr, lab["range"])
            ll = lab["range"][1] - lab["range"][0] + 1
            if ov >= 0.5 * ll and ov >= 0.2 * size(pr):
                pairs.append((ov / max(ll, size(pr)), i, j))
    req = [j for j, lab in enumerate(labels) if not lab.get("optional")]
    hit_any = {j for _, _, j in pairs}
    pred_ok = {i for _, i, _ in pairs}
    # 1:1 매칭 (탐욕)
    used_p, used_l, one = set(), set(), {}
    for sc, i, j in sorted(pairs, reverse=True):
        if i in used_p or j in used_l:
            continue
        used_p.add(i); used_l.add(j); one[j] = i
    return {
        "recall_any": len([j for j in req if j in hit_any]) / max(1, len(req)),
        "recall_1to1": len([j for j in req if j in one]) / max(1, len(req)),
        "precision": len(pred_ok) / max(1, len(pred)),
        "missed": [labels[j]["name"] for j in req if j not in hit_any],
        "unmatched_pred": [pred[i]["name"] for i in range(len(pred)) if i not in pred_ok],
        "map": {labels[j]["name"]: pred[i]["id"] for j, i in one.items()},
        "map_any": {labels[j]["name"]: [pred[i]["id"] for _, i, jj in sorted(pairs, reverse=True) if jj == j] for j in hit_any},
    }


# ------------------------------------------------------------------ 실행 환경 (목업의 Runtime + DB 대신)

class Runtime:
    """LLM 하나와, 끝난 job·LLM 호출 기록을 메모리에 들고 있는 평가용 실행 환경."""

    def __init__(self, llm: LLM, calls_path: Path | None = None):
        self.llm = llm
        self.jobs: dict[str, JobResult] = {}
        self.calls: list[dict] = []
        self._calls_file = calls_path.open("a", encoding="utf-8") if calls_path else None

    def log(self, rec: dict) -> int:
        self.calls.append(rec)
        if self._calls_file:
            self._calls_file.write(json.dumps(rec, ensure_ascii=False) + "\n")
            self._calls_file.flush()
        return len(self.calls)

    def concept(self, jid: str, cid: str) -> dict | None:
        return next((c for c in self.jobs[jid].concepts if c["id"] == cid), None)

    def bundle(self, jid: str, cid: str) -> dict | None:
        b = self.jobs[jid].bundles.get(cid)
        return b and {"status": b.status, "lesson": b.lesson, "rubric": b.rubric, "hints": b.hints, "attempts": b.attempts}

    def source(self, jid: str):
        return self.jobs[jid].source

    def close(self) -> None:
        if self._calls_file:
            self._calls_file.close()


# ------------------------------------------------------------------ 한 job 실행 + 지표

async def run_job(rt: Runtime, path: Path, goal: str = "explain", scope: str = "full",
                  extra: list[Path] | None = None) -> dict:
    t0 = time.time()
    job = await _run_job(rt.llm, path.read_bytes(), path.name, goal=goal, scope=scope,
                         files=[(x.name, x.read_bytes()) for x in extra or []])
    wall = time.time() - t0
    jid = job.job_id
    rt.jobs[jid] = job
    concepts = job.concepts
    bundles = {cid: {"status": b.status, "attempts": b.attempts, "ready_at": b.ready_at} for cid, b in job.bundles.items()}
    attempts = [a for a in job.attempt_log if a["attempt"] > 0]
    calls = [c for c in rt.calls if c["job_id"] == jid]
    n_att = len(attempts)
    n_rej = sum(1 for a in attempts if a["verdict"] != "ok")
    json_fail = sum(1 for a in attempts if a["verdict"] != "ok" and any("JSON" in r or "빈 출력" in r for r in a["reasons"]))
    reasons: dict[str, int] = {}
    for a in attempts:
        for r in a["reasons"] or []:
            key = r.split("'")[0][:40] if "'" in r else r[:40]
            reasons[key] = reasons.get(key, 0) + 1
    needed_regen = [b for b in bundles.values() if (b["attempts"] or 0) > 1]
    regen_ok = [b for b in needed_regen if b["status"] == "ok"]
    ready_times = sorted(b["ready_at"] for b in bundles.values() if b["ready_at"])
    first_ready = (ready_times[0] - job.started_at) if ready_times else None
    # 대기 시뮬레이션: 첫 레슨 준비 시점부터 학습 시작, 개념당 SECONDS_PER_CONCEPT
    waits, clock = 0, (ready_times[0] if ready_times else 0)
    for c in concepts:
        b = bundles.get(c["id"])
        if not b or not b["ready_at"]:
            continue
        if b["ready_at"] > clock + 1:
            waits += 1
            clock = b["ready_at"]
        clock += SECONDS_PER_CONCEPT
    sites = job.extract.todo_sites if job.extract else []
    task_ranges = [c["ranges"] for c in concepts if c.get("role") == "task"]
    n_cov = sum(1 for st in sites if any(covered(TodoSite(st["start"], st["end"], st["kind"], st["where"]), r) for r in task_ranges))
    spoiler = sum(1 for a in attempts if any("코드 블록" in r for r in a["reasons"]))
    return {
        "scope": scope, "scope_effective": job.extract.scope if job.extract else None,
        "scope_note": job.extract.note if job.extract else None,
        "n_task": sum(1 for c in concepts if c.get("role") == "task"),
        "n_prereq": sum(1 for c in concepts if c.get("role") == "prereq"),
        "rule_added": sum(1 for c in concepts if c.get("origin") == "rule"),
        "todo_sites": len(sites), "todo_sites_covered": n_cov, "spoiler_rejects": spoiler,
        "job_id": jid, "file": path.name, "status": job.status, "error": job.error_code,
        "error_message": job.error_message, "title": job.title,
        "concepts": [{"id": c["id"], "name": c["name"], "kind": c["kind"], "ranges": c["ranges"], "role": c.get("role"),
                      "needs": c.get("needs"), "origin": c.get("origin"),
                      "status": bundles.get(c["id"], {}).get("status"), "attempts": bundles.get(c["id"], {}).get("attempts")}
                     for c in concepts],
        "n_concepts": len(concepts),
        "bundles_ok": sum(1 for b in bundles.values() if b["status"] == "ok"),
        "bundles_failed": sum(1 for b in bundles.values() if b["status"] == "failed"),
        "attempts": n_att, "rejects": n_rej, "json_fail": json_fail,
        "reject_rate": n_rej / n_att if n_att else 0.0,
        "first_try_pass": sum(1 for b in bundles.values() if b["status"] == "ok" and b["attempts"] == 1) / max(1, len(bundles)),
        "regen_needed": len(needed_regen), "regen_pass_rate": len(regen_ok) / len(needed_regen) if needed_regen else None,
        "reject_reasons": reasons,
        "wall_s": round(wall, 1), "first_lesson_s": round(first_ready, 1) if first_ready else None,
        "wait_events": waits,
        "llm_calls": len(calls), "prompt_tokens": sum(c["prompt_tokens"] or 0 for c in calls),
        "completion_tokens": sum(c["completion_tokens"] or 0 for c in calls),
        "finish_length": sum(1 for c in calls if c["finish_reason"] == "length"),
        "llm_errors": sum(1 for c in calls if c["error"]),
    }


async def eval_valset(rt: Runtime, files: list[str] | None, scope: str = "full",
                      spec_name: str = "valset.json", base: Path = VAL) -> list[dict]:
    spec = json.loads((SETS / spec_name).read_text())
    out = []
    for f in spec["files"]:
        if files and f["file"] not in files:
            continue
        path = (ROOT / "samples" / f["dir"] / f["file"]) if f.get("dir") else base / f["file"]
        extra = [base / x for x in f.get("with") or []]   # 2단계: 함께 올리는 파일 (지시문 등)
        src = ingest_many([(path.name, path.read_bytes(), False)] + [(x.name, x.read_bytes(), False) for x in extra])
        labels = [{**lab, "range": resolve_label(src.lines, lab)} for lab in f["labels"]]
        bad = [lab["name"] for lab in labels if not lab["range"]]
        print(f"[valset] {f['file']} ...", flush=True)
        r = await run_job(rt, path, scope=scope, extra=extra)
        if scope == "solve":
            want = "solve" if f.get("type") in ("todo", "question") else "full"
            r["scope_ok"] = r["scope_effective"] == want
            if r["scope_effective"] == "solve":   # 과제 해결 모드: task 개념 ↔ TODO 라벨(필수 라벨)만 비교
                tasks = [c for c in r["concepts"] if c.get("role") == "task"]
                r["task_match"] = match(tasks, labels)
        m = match(r["concepts"], labels) if r["concepts"] else {"recall_any": 0, "recall_1to1": 0, "precision": 0,
                                                                "missed": [l["name"] for l in labels], "unmatched_pred": [], "map": {}, "map_any": {}}
        r.update(match=m, labels=[{"name": l["name"], "range": l["range"], "optional": l.get("optional", False)} for l in labels],
                 label_resolve_fail=bad, n_labels=len([l for l in labels if not l.get("optional")]))
        extra = ""
        if scope == "solve":
            tm = r.get("task_match")
            extra = (f" scope={r['scope_effective']}({'OK' if r['scope_ok'] else 'WRONG'}) task={r['n_task']} prereq={r['n_prereq']} "
                     f"rule_added={r['rule_added']} sites={r['todo_sites_covered']}/{r['todo_sites']}"
                     + (f" todo_recall={tm['recall_any']:.2f}/{tm['recall_1to1']:.2f} task_prec={tm['precision']:.2f}" if tm else ""))
        print(f"   -> {r['status']} concepts={r['n_concepts']} recall={m['recall_any']:.2f}/{m['recall_1to1']:.2f} "
              f"prec={m['precision']:.2f} rejects={r['rejects']}/{r['attempts']} failed={r['bundles_failed']} {r['wall_s']}s{extra}", flush=True)
        out.append(r)
    return out


async def eval_edge(rt: Runtime, files: list[str] | None, scope: str = "full",
                    spec_name: str = "edge.json", base: Path = EDGE) -> list[dict]:
    spec = json.loads((SETS / spec_name).read_text())
    out = []
    for f in spec["files"]:
        if files and f["file"] not in files:
            continue
        path = base / f["file"]
        saved = {}
        for k, v in (f.get("settings") or {}).items():
            saved[k] = getattr(settings, k)
            setattr(settings, k, v)
        print(f"[edge] {f['file']} ...", flush=True)
        try:
            r = await run_job(rt, path, scope=scope)
        finally:
            for k, v in saved.items():
                setattr(settings, k, v)
        exp = f["expect"]
        if exp == "ready":
            ok = r["status"] == "ready"
        elif exp.startswith("fail:"):
            ok = r["status"] == "failed" and r["error"] == exp.split(":", 1)[1]
        else:  # ready_or_fail:CODE
            ok = r["status"] == "ready" or r["error"] == exp.split(":", 1)[1]
        if ok and f.get("must_have"):
            ok = any(f["must_have"].lower() in c["name"].lower() for c in r["concepts"])
        if ok and f.get("source_has"):  # 인코딩이 제대로 풀렸는지
            src = rt.source(r["job_id"])
            ok = bool(src) and any(f["source_has"] in ln for ln in src.lines)
        if ok and f.get("title_not"):
            ok = f["title_not"] not in (r["title"] or "") and all(f["title_not"] not in c["name"] for c in r["concepts"])
        r.update(expect=exp, passed=ok)
        print(f"   -> {'PASS' if ok else 'FAIL'} {r['status']} {r['error'] or ''} concepts={[c['name'] for c in r['concepts']][:6]} {r['wall_s']}s", flush=True)
        out.append(r)
    return out


async def eval_grading(rt: Runtime, val_results: list[dict], repeat: int = 1, scope: str = "full",
                       by_file: dict | None = None, spec_name: str | None = None) -> list[dict]:
    """by_file: 파일 → job 결과. 여기서 새로 돌린 job도 채워서 구현 점검(eval_impl)이 다시 쓸 수 있게 한다."""
    spec = json.loads((SETS / (spec_name or ("grading_gold_solve.json" if scope == "solve" else "grading_gold.json"))).read_text())
    if by_file is None:
        by_file = {}
    by_file.update({r["file"]: r for r in val_results})
    out = []
    for it in spec["items"]:
        r = by_file.get(it["file"])
        if r is None and spec_name:   # 다른 세트(글 과제 등)는 이번에 돌린 파일만 채점
            continue
        if r is None:
            print(f"[grading] {it['file']}: valset 결과 없음 → job 실행", flush=True)
            r = await run_job(rt, VAL / it["file"], scope=scope)
            labels_spec = next(f for f in json.loads((SETS / "valset.json").read_text())["files"] if f["file"] == it["file"])
            src = ingest((VAL / it["file"]).read_bytes(), it["file"])
            labels = [{**lab, "range": resolve_label(src.lines, lab)} for lab in labels_spec["labels"]]
            r["match"] = match(r["concepts"], labels)
            if r.get("scope_effective") == "solve":
                r["task_match"] = match([c for c in r["concepts"] if c.get("role") == "task"], labels)
            by_file[it["file"]] = r
        mm = r.get("task_match") or r["match"]
        cid = mm["map"].get(it["label"]) or (mm.get("map_any", {}).get(it["label"]) or [None])[0]
        if not cid:
            out.append({**it, "skipped": "label not matched to a concept"})
            print(f"[grading] {it['file']} {it['label']} {it['kind']}: SKIP (개념 매칭 없음)", flush=True)
            continue
        jid = r["job_id"]
        c = rt.concept(jid, cid)
        b = rt.bundle(jid, cid)
        if not b or b["status"] != "ok":
            out.append({**it, "skipped": "bundle not ok"})
            continue
        src = rt.source(jid)
        for rep in range(repeat):
            t0 = time.time()
            try:
                pts, notes, mis = await G.grade(rt.llm, src, c, b["rubric"], "explain", it["text"], job_id=jid)
            except G.GradeError as e:
                out.append({**it, "error": str(e)})
                continue
            s1 = G.compute_score(pts, 0)
            res = {**it, "rep": rep, "concept_id": cid, "score1": s1, "points1": [p["result"] for p in pts],
                   "reasons1": [p["reason"] for p in pts], "rubric": [p["text"] for p in b["rubric"]["points"]],
                   "in_range": it["expect"][0] <= s1 <= it["expect"][1], "latency_s": None}
            if it.get("followup_answer"):
                fp = G.pick_followup_point(pts)
                if fp:
                    q = await G.make_followup(rt.llm, c, b["rubric"], fp, it["text"], job_id=jid)
                    pts2, _, _ = await G.grade(rt.llm, src, c, b["rubric"], "explain", it["text"], job_id=jid,
                                               followup={"question": q}, answer=it["followup_answer"])
                    pts2 = G.merge_rounds(pts, pts2)
                    res.update(followup_q=q, score2=G.compute_score(pts2, 0), points2=[p["result"] for p in pts2])
            res["latency_s"] = round(time.time() - t0, 1)
            print(f"[grading] {it['file']} {it['label']} {it['kind']}: {s1} (기대 {it['expect']}) "
                  f"{'OK' if res['in_range'] else 'OUT'} {res.get('score2', '')}", flush=True)
            out.append(res)
    return out


async def eval_impl(rt: Runtime, val_results: list[dict]) -> list[dict]:
    spec = json.loads((SETS / "impl_check_gold.json").read_text())
    by_file = {r["file"]: r for r in val_results if r.get("task_match")}
    out = []
    for it in spec["items"]:
        r = by_file.get(it["file"])
        cid = None
        if r:
            mm = r["task_match"]
            cid = mm["map"].get(it["label"]) or (mm.get("map_any", {}).get(it["label"]) or [None])[0]
        if not cid:
            out.append({**it, "skipped": "no solve-mode task concept for label"})
            print(f"[impl] {it['file']} {it['label']} {it['kind']}: SKIP", flush=True)
            continue
        c = rt.concept(r["job_id"], cid)
        b = rt.bundle(r["job_id"], cid)
        if not b or b["status"] != "ok":
            out.append({**it, "skipped": "bundle not ok"})
            continue
        src = rt.source(r["job_id"])
        t0 = time.time()
        res = await G.check_implementation(rt.llm, src, c, b["rubric"], it["code"], job_id=r["job_id"])
        ok = res["verdict"] in it["expect"]
        out.append({**it, "verdict": res["verdict"], "ok": ok, "syntax_ok": res["syntax_ok"],
                    "items": [x["status"] for x in res["items"]], "issues": [x["text"] for x in res["issues"]],
                    "llm_ok": res["llm_ok"], "latency_s": round(time.time() - t0, 1)})
        print(f"[impl] {it['file']} {it['label']} {it['kind']}: {res['verdict']} (기대 {it['expect']}) "
              f"{'OK' if ok else 'OUT'} {res['items'] and [x['status'] for x in res['items']]}", flush=True)
    return out


async def eval_observe(rt: Runtime, paths: list[str], scope: str) -> list[dict]:
    out = []
    for p in paths:
        print(f"[observe] {p} ...", flush=True)
        r = await run_job(rt, Path(p), scope=scope)
        print(f"   -> {r['status']} {r['error'] or ''} scope={r['scope_effective']} concepts={r['n_concepts']} task={r['n_task']} "
              f"prereq={r['n_prereq']} rule_added={r['rule_added']} sites={r['todo_sites_covered']}/{r['todo_sites']} "
              f"rejects={r['rejects']}/{r['attempts']} failed={r['bundles_failed']} {r['wall_s']}s first={r['first_lesson_s']}s", flush=True)
        out.append(r)
    return out


# ------------------------------------------------------------------ 리포트

def summarize(val: list[dict], edge: list[dict], grading: list[dict], impl: list[dict] | None = None,
              observe: list[dict] | None = None) -> dict:
    def avg(xs):
        xs = [x for x in xs if x is not None]
        return round(sum(xs) / len(xs), 3) if xs else None
    s = {}
    if val:
        s["valset"] = {
            "files": len(val), "ready": sum(r["status"] == "ready" for r in val),
            "recall_any": avg([r["match"]["recall_any"] for r in val]),
            "recall_1to1": avg([r["match"]["recall_1to1"] for r in val]),
            "precision": avg([r["match"]["precision"] for r in val]),
            "concepts_per_label": avg([r["n_concepts"] / max(1, r["n_labels"]) for r in val]),
            "json_fail_rate": round(sum(r["json_fail"] for r in val) / max(1, sum(r["attempts"] for r in val)), 3),
            "bundle_reject_rate": round(sum(r["rejects"] for r in val) / max(1, sum(r["attempts"] for r in val)), 3),
            "first_try_pass": avg([r["first_try_pass"] for r in val]),
            "regen_pass_rate": avg([r["regen_pass_rate"] for r in val]),
            "bundles_failed": sum(r["bundles_failed"] for r in val),
            "avg_wall_s": avg([r["wall_s"] for r in val]), "avg_first_lesson_s": avg([r["first_lesson_s"] for r in val]),
            "wait_events": sum(r["wait_events"] for r in val),
            "finish_length": sum(r["finish_length"] for r in val),
            "tokens": {"prompt": sum(r["prompt_tokens"] for r in val), "completion": sum(r["completion_tokens"] for r in val)},
        }
    solved = [r for r in val if r.get("task_match")]
    if val and val[0].get("scope") == "solve":
        s["solve"] = {
            "scope_correct": sum(1 for r in val if r.get("scope_ok")), "files": len(val),
            "todo_recall_any": avg([r["task_match"]["recall_any"] for r in solved]),
            "todo_recall_1to1": avg([r["task_match"]["recall_1to1"] for r in solved]),
            "task_precision": avg([r["task_match"]["precision"] for r in solved]),
            "rule_added": sum(r["rule_added"] for r in solved), "todo_sites": sum(r["todo_sites"] for r in solved),
            "todo_sites_covered": sum(r["todo_sites_covered"] for r in solved),
            "prereq_per_task": round(sum(r["n_prereq"] for r in solved) / max(1, sum(r["n_task"] for r in solved)), 2),
            "spoiler_rejects": sum(r["spoiler_rejects"] for r in val),
            "avg_wall_solve_files_s": avg([r["wall_s"] for r in solved]),
            "avg_first_lesson_solve_files_s": avg([r["first_lesson_s"] for r in solved]),
        }
    if impl:
        done = [x for x in impl if "verdict" in x]
        s["impl"] = {"items": len(done), "ok": sum(x["ok"] for x in done), "skipped": len(impl) - len(done),
                     "llm_parse_fail": sum(1 for x in done if not x["llm_ok"])}
    if observe:
        s["observe"] = [{k: r[k] for k in ("file", "status", "scope_effective", "n_concepts", "n_task", "n_prereq", "rule_added",
                                            "todo_sites", "todo_sites_covered", "rejects", "attempts", "bundles_failed",
                                            "wall_s", "first_lesson_s")} for r in observe]
    if edge:
        s["edge"] = {"files": len(edge), "passed": sum(r["passed"] for r in edge),
                     "failed_files": [r["file"] for r in edge if not r["passed"]]}
    g = [x for x in grading if "score1" in x]
    if g:
        s["grading"] = {"items": len(g), "in_range": sum(x["in_range"] for x in g),
                        "skipped": sum(1 for x in grading if "skipped" in x or "error" in x),
                        "by_kind": {}, "followup_improved": sum(1 for x in g if "score2" in x and x["score2"] > x["score1"]),
                        "followup_total": sum(1 for x in g if "score2" in x)}
        for x in g:
            k = s["grading"]["by_kind"].setdefault(x["kind"], {"n": 0, "in_range": 0, "scores": []})
            k["n"] += 1; k["in_range"] += x["in_range"]; k["scores"].append(x["score1"])
    return s


def report_md(summary: dict, val: list[dict], edge: list[dict], grading: list[dict], meta: dict,
              impl: list[dict] | None = None, observe: list[dict] | None = None) -> str:
    L = [f"# 평가 결과 — {meta['tag']}", "", f"- 시각: {meta['started']} · 소요 {meta['elapsed_s']}s",
         f"- 모델: {meta['model']} · 설정: `{json.dumps(meta['opts'], ensure_ascii=False)}`", ""]
    if "valset" in summary:
        v = summary["valset"]
        L += ["## 검증셋 (개념 추출·번들)", "",
              f"| 지표 | 값 |", "| --- | --- |",
              f"| 완료 파일 | {v['ready']}/{v['files']} |",
              f"| 개념 재현율 (겹침 / 1:1) | {v['recall_any']} / {v['recall_1to1']} |",
              f"| 개념 정밀도 | {v['precision']} |",
              f"| 개념 수 / 정답 수 | {v['concepts_per_label']} |",
              f"| 파싱 실패율 (시도 기준) | {v['json_fail_rate']} |",
              f"| 번들 반려율 (시도 기준) | {v['bundle_reject_rate']} |",
              f"| 첫 시도 통과율 | {v['first_try_pass']} |",
              f"| 재생성 후 통과율 | {v['regen_pass_rate']} |",
              f"| 최종 실패 번들 | {v['bundles_failed']} |",
              f"| 평균 처리 시간 / 첫 레슨까지 | {v['avg_wall_s']}s / {v['avg_first_lesson_s']}s |",
              f"| 대기 화면 발생 (개념당 {SECONDS_PER_CONCEPT}s 가정) | {v['wait_events']} |",
              f"| 길이 한도 종료 | {v['finish_length']} |",
              f"| 토큰 (입력/출력) | {v['tokens']['prompt']:,} / {v['tokens']['completion']:,} |", "",
              "| 파일 | 상태 | 개념 | 재현율 | 정밀도 | 반려/시도 | 실패 | 시간 | 놓친 라벨 | 라벨 밖 예측 |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for r in val:
            m = r["match"]
            L.append(f"| {r['file']} | {r['status']} | {r['n_concepts']} | {m['recall_any']:.2f}/{m['recall_1to1']:.2f} | "
                     f"{m['precision']:.2f} | {r['rejects']}/{r['attempts']} | {r['bundles_failed']} | {r['wall_s']}s | "
                     f"{', '.join(m['missed']) or '-'} | {', '.join(m['unmatched_pred']) or '-'} |")
        reasons: dict[str, int] = {}
        for r in val:
            for k, n in r["reject_reasons"].items():
                reasons[k] = reasons.get(k, 0) + n
        if reasons:
            L += ["", "반려 사유:", ""] + [f"- {k}… × {n}" for k, n in sorted(reasons.items(), key=lambda x: -x[1])]
        L += ["", "### 추출된 개념", ""]
        for r in val:
            L.append(f"- **{r['file']}**: " + "; ".join(f"{c['id']} {c['name']} ({c['kind']}, {c['ranges']}, {c['status']}×{c['attempts']})" for c in r["concepts"]))
        L.append("")
    if "solve" in summary:
        v = summary["solve"]
        L += ["## 과제 해결 모드 (scope=solve)", "",
              "| 지표 | 값 |", "| --- | --- |",
              f"| 범위 판정 맞음 (TODO 파일→solve, 완성 파일→full) | {v['scope_correct']}/{v['files']} |",
              f"| TODO 재현율 (겹침 / 1:1, task 개념 기준) | {v['todo_recall_any']} / {v['todo_recall_1to1']} |",
              f"| task 개념 정밀도 (TODO 라벨과 매칭) | {v['task_precision']} |",
              f"| 규칙 탐지 TODO 위치 덮음 | {v['todo_sites_covered']}/{v['todo_sites']} |",
              f"| LLM이 놓쳐 규칙으로 추가한 TODO 개념 | {v['rule_added']} |",
              f"| 선행 개념 / task | {v['prereq_per_task']} |",
              f"| 정답 코드 유출로 반려된 시도 | {v['spoiler_rejects']} |",
              f"| TODO 파일 평균 처리 / 첫 레슨까지 | {v['avg_wall_solve_files_s']}s / {v['avg_first_lesson_solve_files_s']}s |", "",
              "| 파일 | 적용 범위 | task | prereq | 규칙 추가 | TODO 재현율 | task 정밀도 | 놓친 TODO |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for r in val:
            tm = r.get("task_match")
            rec = f"{tm['recall_any']:.2f}" if tm else "-"
            prec = f"{tm['precision']:.2f}" if tm else "-"
            missed = ", ".join(tm["missed"]) if tm and tm["missed"] else "-"
            wrong = "" if r.get("scope_ok") else " **(틀림)**"
            L.append(f"| {r['file']} | {r['scope_effective']}{wrong} | {r['n_task']} | {r['n_prereq']} | "
                     f"{r['rule_added']} | {rec} | {prec} | {missed} |")
        L += ["", "### 과제 해결 모드 개념 (역할·선행 연결)", ""]
        for r in val:
            if r.get("task_match"):
                L.append(f"- **{r['file']}**: " + "; ".join(
                    f"{c['id']} {'[T]' if c.get('role') == 'task' else '[P]'} {c['name']}"
                    + (f" ←{','.join(c['needs'])}" if c.get('needs') else "") + (" (규칙)" if c.get('origin') == 'rule' else "")
                    + f" {c['status']}×{c['attempts']}" for c in r["concepts"]))
        L.append("")
    if impl:
        v = summary["impl"]
        L += ["## 구현 점검 (정답 세트)", "", f"기대 판정 일치 {v['ok']}/{v['items']} · 건너뜀 {v['skipped']} · LLM 출력 해석 실패 {v['llm_parse_fail']}", "",
              "| 파일 | TODO | 종류 | 기대 | 판정 | 항목 | 판정 일치 |", "| --- | --- | --- | --- | --- | --- | --- |"]
        for x in impl:
            if "verdict" not in x:
                L.append(f"| {x['file']} | {x['label']} | {x['kind']} | {x['expect']} | - | {x.get('skipped')} | SKIP |")
                continue
            L.append(f"| {x['file']} | {x['label']} | {x['kind']} | {'/'.join(x['expect'])} | {x['verdict']} | {'/'.join(x['items'])} | "
                     f"{'OK' if x['ok'] else '**OUT**'} |")
        L.append("")
    if observe:
        L += ["## 관찰 (라벨 없음, 튜닝에 쓰지 않음)", "",
              "| 파일 | 상태 | 범위 | 개념 | task | prereq | 규칙 추가 | TODO 위치 덮음 | 반려/시도 | 실패 | 시간 | 첫 레슨 |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for r in observe:
            L.append(f"| {r['file']} | {r['status']} {r['error'] or ''} | {r['scope_effective']} | {r['n_concepts']} | {r['n_task']} | {r['n_prereq']} | "
                     f"{r['rule_added']} | {r['todo_sites_covered']}/{r['todo_sites']} | {r['rejects']}/{r['attempts']} | {r['bundles_failed']} | "
                     f"{r['wall_s']}s | {r['first_lesson_s']}s |")
        L.append("")
    if "edge" in summary:
        e = summary["edge"]
        L += ["## 비정상 입력", "", f"통과 {e['passed']}/{e['files']}", "",
              "| 파일 | 기대 | 결과 | 판정 | 개념 | 시간 |", "| --- | --- | --- | --- | --- | --- |"]
        for r in edge:
            L.append(f"| {r['file']} | {r['expect']} | {r['status']} {r['error'] or ''} | {'PASS' if r['passed'] else '**FAIL**'} | "
                     f"{', '.join(c['name'] for c in r['concepts'][:5])} | {r['wall_s']}s |")
        L.append("")
    if "grading" in summary:
        g = summary["grading"]
        L += ["## 채점 신뢰도 (정답 세트)", "", f"기대 구간 안: {g['in_range']}/{g['items']} · 건너뜀 {g['skipped']} · "
              f"추가 질문 후 점수 상승 {g['followup_improved']}/{g['followup_total']}", "",
              "| 종류 | n | 구간 안 | 점수 |", "| --- | --- | --- | --- |"]
        for k, v in g["by_kind"].items():
            L.append(f"| {k} | {v['n']} | {v['in_range']} | {v['scores']} |")
        L += ["", "| 파일 | 라벨 | 종류 | 기대 | 1차 | 포인트 | 2차 | 판정 |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for x in grading:
            if "score1" not in x:
                L.append(f"| {x['file']} | {x['label']} | {x['kind']} | {x['expect']} | - | {x.get('skipped') or x.get('error')} | - | SKIP |")
                continue
            L.append(f"| {x['file']} | {x['label']} | {x['kind']} | {x['expect']} | {x['score1']} | {'/'.join(x['points1'])} | "
                     f"{x.get('score2', '-')} | {'OK' if x['in_range'] else '**OUT**'} |")
        L.append("")
    return "\n".join(L)


async def main() -> None:
    ap = argparse.ArgumentParser()
    # regression = all (valset 8 + edge 18 + 채점 정답 세트, solve면 구현 점검 정답 세트까지)
    ap.add_argument("--set", default="all", choices=["all", "regression", "valset", "edge", "grading", "lang", "big", "text", "algo", "pdf", "none"])
    ap.add_argument("--scope", default="full", choices=["full", "solve"])
    ap.add_argument("--observe", nargs="*", default=[], help="라벨 없는 관찰용 파일 (튜닝에 쓰지 않음)")
    ap.add_argument("--files", nargs="*")
    ap.add_argument("--opt", nargs="*", default=[], help="settings 덮어쓰기 key=value")
    ap.add_argument("--tag", default="baseline")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--grade-repeat", type=int, default=1)
    a = ap.parse_args()
    if a.set == "regression":
        a.set = "all"
    opts = {}
    for kv in a.opt:
        k, v = kv.split("=", 1)
        cur = getattr(settings, k)
        v2 = type(cur)(v) if not isinstance(cur, bool) else v.lower() in ("1", "true", "yes")
        setattr(settings, k, v2)
        opts[k] = v2
    started = datetime.now()
    outdir = ROOT / "eval" / "results" / f"{started:%Y%m%d_%H%M%S}_{a.tag}"
    outdir.mkdir(parents=True, exist_ok=True)
    rt = Runtime(LLM(), outdir / "calls.jsonl")
    llm = rt.llm = LLM(log_hook=rt.log)
    health = await llm.health()
    if not health.get("ok"):
        print("LLM 서버에 연결할 수 없습니다:", health)
        return
    all_val, all_edge, all_grade, all_impl, all_obs = [], [], [], [], []
    t0 = time.time()
    for rep in range(a.repeat):
        if a.set in ("all", "valset"):
            all_val += await eval_valset(rt, a.files, a.scope)
        if a.set == "lang":   # 1단계: 다른 코드 언어 21개 + 비정상 입력 3개
            all_val += await eval_valset(rt, a.files, a.scope, "valset_lang.json", VAL_LANG)
            all_edge += await eval_edge(rt, a.files, a.scope, "edge_lang.json", EDGE_LANG)
        if a.set == "big":    # 1단계: 긴 과제 4개 (C·Java·JS)
            all_val += await eval_valset(rt, a.files, a.scope, "valset_big.json", VAL_BIG)
        if a.set == "text":   # 2단계: 글 과제 3개 + 지시문·코드 함께, 글 문제 채점 정답 세트
            tv = await eval_valset(rt, a.files, a.scope, "valset_text.json", VAL_TEXT)
            all_val += tv
            all_grade += await eval_grading(rt, tv, a.grade_repeat, a.scope, spec_name="grading_gold_text.json")
        if a.set == "algo":   # 2단계: 알고리즘 문제 9개 (번호 없는 글 문제, 코드 조각 포함) + 채점 정답 세트
            av = await eval_valset(rt, a.files, a.scope, "valset_algo.json", VAL_ALGO)
            all_val += av
            all_grade += await eval_grading(rt, av, a.grade_repeat, a.scope, spec_name="grading_gold_algo.json")
        if a.set == "pdf":    # 3단계: PDF 2개 + 비정상 PDF 3개 + 채점 정답 세트
            pv = await eval_valset(rt, a.files, a.scope, "valset_pdf.json", VAL_PDF)
            all_val += pv
            all_edge += await eval_edge(rt, a.files, a.scope, "edge_pdf.json", EDGE_PDF)
            all_grade += await eval_grading(rt, pv, a.grade_repeat, a.scope, spec_name="grading_gold_pdf.json")
        if a.set in ("all", "edge"):
            all_edge += await eval_edge(rt, a.files, a.scope)
        if a.set in ("all", "grading"):
            jobs_by_file: dict = {}
            all_grade += await eval_grading(rt, all_val[-8:] if all_val else [], a.grade_repeat, a.scope, jobs_by_file)
            if a.scope == "solve":
                all_impl += await eval_impl(rt, list(jobs_by_file.values()))
        if a.observe:
            all_obs += await eval_observe(rt, a.observe, a.scope)
    summary = summarize(all_val, all_edge, all_grade, all_impl, all_obs)
    meta = {"tag": a.tag, "started": started.isoformat(timespec="seconds"), "elapsed_s": round(time.time() - t0),
            "model": _model_label(), "opts": {**opts, "scope": a.scope},
            "settings": settings.snapshot()}
    (outdir / "results.json").write_text(json.dumps({"meta": meta, "summary": summary, "valset": all_val, "edge": all_edge,
                                                     "grading": all_grade, "impl": all_impl, "observe": all_obs},
                                                    ensure_ascii=False, indent=1))
    (outdir / "report.md").write_text(report_md(summary, all_val, all_edge, all_grade, meta, all_impl, all_obs))
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("→", outdir / "report.md")
    await llm.aclose()
    rt.close()


def _model_label() -> str:
    """결과 파일에 남길 "공급자:모델" (주소는 저장소에 올리므로 남기지 않음)."""
    from otp_ai.llm import active_provider, provider_model
    p = active_provider()
    return f"{p}:{provider_model(p)}"


if __name__ == "__main__":
    asyncio.run(main())
