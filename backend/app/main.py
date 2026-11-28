"""FastAPI 앱: API + 프론트 정적 파일.

AI 출력(개념, 레슨, 루브릭, 채점)은 schemas/ai_backend.py 모양 그대로 돌려준다. 엔드포인트 목록은 backend/README.md.
"""
from __future__ import annotations

import asyncio
import base64
import logging
import secrets
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import otp_ai as AI
from otp_ai import GOAL_LABEL, HINT_PENALTY, PASS_THRESHOLD, SCOPE_LABEL, GradeError, LLMError
from otp_ai import settings as ai_settings
from otp_ai.grading import HINT_LEVELS
from otp_ai.ingest.archive import is_archive_name
from otp_ai.ingest.source import validate as validate_input

from . import progress as P
from .auth import AuthError, current_user
from .auth import router as auth_router
from .shop import router as shop_router
from .config import settings
from .db import DB, now
from .pipeline import JOB_STAGES, Runtime

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("otp.api")
rt: Runtime


@asynccontextmanager
async def lifespan(app: FastAPI):
    global rt
    db = DB(settings.database_url, settings.db_pool_max)
    await db.open()
    app.state.db = db

    async def save_llm_call(rec: dict) -> int | None:
        return await db.fetchval(
            "INSERT INTO llm_calls (purpose, job_id, concept_id, attempt, model, request, output, reasoning, prompt_tokens,"
            " completion_tokens, finish_reason, latency_ms, error, created_at)"
            " VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14) RETURNING id",
            rec["purpose"], rec.get("job_id"), rec.get("concept_id"), rec.get("attempt"), rec.get("model"),
            rec.get("request"), rec.get("output"), rec.get("reasoning"), rec.get("prompt_tokens"),
            rec.get("completion_tokens"), rec.get("finish_reason"), rec.get("latency_ms"), rec.get("error"),
            rec.get("created_at") or now())

    llm = AI.LLM(log_hook=save_llm_call)
    rt = Runtime(db, llm)
    rt.start()
    try:
        yield
    finally:
        await rt.stop()
        await llm.aclose()
        await db.close()


app = FastAPI(title="OTP", lifespan=lifespan)
app.include_router(auth_router)    # /api/auth/* (auth.py)
app.include_router(shop_router)    # /api/shop/* (shop.py)


@app.middleware("http")
async def access_guard(request: Request, call_next):
    """OTP_DEBUG_API=0 이면 /api/debug 차단. OTP_BASIC_AUTH=user:pass 이면 앱 전체에 HTTP Basic (배포에서는 끔, 로그인이 대신함)."""
    if request.url.path.startswith("/api/debug") and not settings.debug_api:
        return JSONResponse({"error": {"code": "E_NOT_FOUND", "message": "not found"}}, status_code=404)
    if settings.basic_auth:
        expected = "Basic " + base64.b64encode(settings.basic_auth.encode()).decode()
        if not secrets.compare_digest(request.headers.get("authorization", "").encode(), expected.encode()):
            return Response("인증이 필요합니다.", status_code=401,
                            headers={"WWW-Authenticate": 'Basic realm="OTP", charset="UTF-8"'})
    return await call_next(request)


# ------------------------------------------------------------------ 오류 응답: {"error": {"code", "message"}}

class APIError(Exception):
    """field: 문제가 된 입력 (file | code | instructions | goal | scope | text). 프론트가 그 칸에 빨간 테두리를 단다."""

    def __init__(self, status: int, code: str, message: str, field: str | None = None):
        self.status, self.code, self.message, self.field = status, code, message, field


def _error_json(status: int, code: str, message: str, field: str | None = None) -> JSONResponse:
    err = {"code": code, "message": message}
    if field:
        err["field"] = field
    return JSONResponse({"error": err}, status_code=status)


@app.exception_handler(APIError)
@app.exception_handler(AuthError)
async def _api_error(_: Request, e: APIError | AuthError):
    return _error_json(e.status, e.code, e.message, e.field)


@app.exception_handler(RequestValidationError)
async def _validation_error(_: Request, e: RequestValidationError):
    """FastAPI 기본 422({"detail": [...]})도 같은 오류 모양으로 (프론트가 message를 그대로 보여 줌)."""
    loc = (e.errors() or [{}])[0].get("loc", ())
    field = next((str(x) for x in reversed(loc) if isinstance(x, str) and x not in ("body", "query", "path")), None)
    return _error_json(422, "E_BAD_REQUEST", "입력 형식이 올바르지 않아요.", field)


@app.exception_handler(LLMError)
async def _llm_error(_: Request, e: LLMError):
    return JSONResponse({"error": {"code": e.code, "message": "AI 서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요."}},
                        status_code=503)


@app.exception_handler(GradeError)
async def _grade_error(_: Request, e: GradeError):
    return JSONResponse({"error": {"code": "E_GRADE_FAILED", "message": "채점에 실패했어요. 다시 시도해 주세요."}},
                        status_code=502)


def _error_view(code: str | None, message: str | None) -> dict | None:
    if not code:
        return None
    if code == "E_INTERNAL" and not settings.debug_api:   # traceback은 공개 환경에서 숨긴다
        message = "처리 중 오류가 났어요. 다시 시도해 주세요."
    return {"code": code, "message": message}


# ------------------------------------------------------------------ 이벤트 · 상태

class EventIn(BaseModel):
    job_id: str | None = None
    concept_id: str | None = None
    type: str
    payload: dict | None = None


@app.post("/api/events")
async def post_event(e: EventIn, user: dict = Depends(current_user)):
    payload = e.payload or {}
    if len(str(payload)) > settings.max_event_payload_chars:
        raise APIError(400, "E_TOO_LARGE", "이벤트 내용이 너무 큽니다.")
    await rt.db.execute("INSERT INTO events (user_id, job_id, concept_id, type, payload, created_at) VALUES ($1,$2,$3,$4,$5,$6)",
                        user["id"], e.job_id, e.concept_id, e.type[:64], payload, now())
    return {"ok": True}


@app.get("/api/health")
async def health():
    try:
        db_ok = await rt.db.fetchval("SELECT 1") == 1
    except Exception:
        db_ok = False
    # 로그인 없이 볼 수 있으므로 job id·설정값은 디버그일 때만
    out = {"app": "ok", "db": db_ok, "llm": await rt.llm.health(), "worker": rt.worker_state, "queue": rt.queue.qsize(),
           "llm_waiters": rt.llm.lock.queue_len}
    if settings.debug_api:
        out.update(current_job=rt.current_job, settings={"ai": ai_settings.snapshot(), "backend": settings.snapshot()})
    return out


# ------------------------------------------------------------------ job (업로드 → 백그라운드 생성)

@app.post("/api/jobs", status_code=202)
async def create_job(file: UploadFile | None = File(None),
                     code: str | None = Form(None), filename: str | None = Form(None),
                     instructions: str | None = Form(None), goal: str = Form("explain"),
                     scope: str = Form("full"), user: dict = Depends(current_user)):
    if scope not in SCOPE_LABEL:
        raise APIError(400, "E_BAD_SCOPE", f"범위는 {list(SCOPE_LABEL)} 중 하나여야 합니다.", "scope")
    if goal not in GOAL_LABEL:
        raise APIError(400, "E_BAD_GOAL", f"학습 목표는 {list(GOAL_LABEL)} 중 하나여야 합니다.", "goal")
    if instructions and len(instructions) > ai_settings.max_instructions_chars:
        raise APIError(400, "E_TOO_LARGE", f"안내문은 {ai_settings.max_instructions_chars:,}자까지입니다.", "instructions")
    if file is not None and file.filename:
        raw = await file.read(ai_settings.max_ipynb_bytes + 1)     # 크기 검사는 ingest가 한다 (E_TOO_LARGE)
        fname, pasted = file.filename, False
    elif code is not None:
        raw = code.encode("utf-8")
        fname, pasted = (filename or None), True
    else:
        raise APIError(400, "E_EMPTY", "파일을 올리거나 코드를 붙여 넣어 주세요.", "file")
    field = "code" if pasted else "file"
    # 형식 · 크기 · 빈 내용 · 인코딩은 여기서 먼저 본다 (AI ingest와 같은 함수). 잘못된 파일이 job이 되어
    # 하루 한도를 깎고 나서야 '실패'로 보이는 일을 막는다. 압축은 풀어 봐야 알아서 워커(ingest_many)에 맡긴다
    if not is_archive_name(fname):
        try:
            await asyncio.to_thread(validate_input, raw, fname, pasted)
        except AI.IngestError as e:
            raise APIError(400, e.code, e.message, field) from None
    # jobs가 아니라 events(job_created)로 센다: 과제를 지워도 한도가 돌아오지 않게 (올리기 → 생성 → 삭제 반복으로 LLM 비용을 쓰지 못하게)
    n_today = await rt.db.fetchval("SELECT COUNT(*) FROM events WHERE user_id=$1 AND type='job_created' AND created_at > $2",
                                   user["id"], now() - 86400)
    if n_today >= settings.max_jobs_per_day:
        raise APIError(429, "E_QUOTA", f"하루에 과제는 {settings.max_jobs_per_day}개까지 올릴 수 있어요.")
    job_id = uuid.uuid4().hex[:12]
    await rt.create_job(job_id=job_id, user_id=user["id"], raw=raw, filename=fname, pasted=pasted,
                        instructions=(instructions or "").strip() or None, goal=goal, scope=scope)
    await rt.db.execute("INSERT INTO events (user_id, job_id, type, payload, created_at) VALUES ($1,$2,$3,$4,$5)",
                        user["id"], job_id, "job_created", {"pasted": pasted, "goal": goal, "scope": scope, "bytes": len(raw)}, now())
    return {"job_id": job_id}


async def _job_or_404(job_id: str, user: dict) -> dict:
    """내 과제만. 남의 과제는 있는지조차 알 수 없게 403이 아니라 404."""
    job = await rt.db.fetchrow("SELECT * FROM jobs WHERE id=$1 AND user_id=$2", job_id, user["id"])
    if not job:
        raise APIError(404, "E_NOT_FOUND", "과제를 찾을 수 없습니다.")
    return job


@app.get("/api/jobs")
async def list_jobs(user: dict = Depends(current_user)):
    rows = await rt.db.fetch(
        "SELECT j.id, j.title, j.status, j.goal, j.created_at,"
        " (SELECT COUNT(*) FROM concepts c WHERE c.job_id=j.id) AS n_concepts,"
        " (SELECT COUNT(*) FROM bundles b WHERE b.job_id=j.id AND b.status='ok') AS n_ok"
        " FROM jobs j WHERE j.user_id=$1 ORDER BY j.created_at DESC", user["id"])
    return [{"job_id": r["id"], "title": r["title"], "status": r["status"], "goal": r["goal"], "created_at": r["created_at"],
             "n_concepts": r["n_concepts"], "n_ok": r["n_ok"]} for r in rows]


def _progress(job: dict) -> list[dict]:
    cur, times = job["status"], job["stage_times"] or {}
    cur_idx = JOB_STAGES.index(cur) if cur in JOB_STAGES else -1
    out = []
    for i, s in enumerate(JOB_STAGES):
        if cur == "failed":
            state = "failed" if s == job["stage"] else "done" if s in times else "todo"
        else:
            state = "done" if (cur_idx > i or cur == "ready") else "active" if cur_idx == i else "todo"
        out.append({"id": s, "state": state, "started_at": times.get(s)})
    return out


@app.get("/api/jobs/{job_id}")
async def get_job(job_id: str, user: dict = Depends(current_user)):
    """대기·목록 화면. concepts[]는 ai_backend.Concept + 번들 상태(status, attempts)."""
    job = await _job_or_404(job_id, user)
    concepts = await rt.concepts(job_id)
    bundles = {r["concept_id"]: r for r in
               await rt.db.fetch("SELECT concept_id, status, attempts, ready_at FROM bundles WHERE job_id=$1", job_id)}
    scope_eff = job["scope_effective"] or job["scope"]
    return {
        "job_id": job_id, "title": job["title"], "status": job["status"], "stage": job["stage"],
        "error": _error_view(job["error_code"], job["error_message"]),
        "goal": job["goal"], "goal_label": GOAL_LABEL.get(job["goal"]), "pass_threshold": PASS_THRESHOLD.get(job["goal"]),
        "scope": job["scope"], "scope_effective": scope_eff, "scope_label": SCOPE_LABEL.get(scope_eff),
        "scope_note": job["scope_note"], "n_todo_sites": len(job["todo_sites"] or []), "notes": job["notes"] or [],
        "created_at": job["created_at"], "finished_at": job["finished_at"],
        "progress": {"stages": _progress(job)},
        "queue_position": rt.queue_position(job_id),
        "processing": rt.current_job == job_id,
        "concepts": [{**c, "status": bundles.get(c["id"], {}).get("status", "pending"),
                      "attempts": bundles.get(c["id"], {}).get("attempts", 0),
                      "ready_at": bundles.get(c["id"], {}).get("ready_at")} for c in concepts],
    }


@app.get("/api/jobs/{job_id}/source")
async def get_source(job_id: str, user: dict = Depends(current_user)):
    """원문 뷰어 (ai_backend.Source에서 화면에 필요한 것만)."""
    await _job_or_404(job_id, user)
    src = await rt.load_source(job_id)
    if not src:
        raise APIError(409, "E_NOT_READY", "아직 원문을 읽는 중입니다.")
    return {"filename": src.filename, "kind": src.kind, "lines": src.lines, "cells": src.cells,
            "syntax_error": bool(src.meta.get("syntax_error"))}


@app.post("/api/jobs/{job_id}/retry")
async def retry_job(job_id: str, user: dict = Depends(current_user)):
    job = await _job_or_404(job_id, user)
    if job["status"] not in ("ready", "failed"):
        raise APIError(409, "E_BUSY", "아직 처리 중입니다.")
    await rt.retry(job_id)
    return {"ok": True}


@app.delete("/api/jobs/{job_id}")
async def delete_job(job_id: str, user: dict = Depends(current_user)):
    await _job_or_404(job_id, user)
    async with rt.db.transaction() as c:
        await c.execute("DELETE FROM llm_calls WHERE job_id=$1", job_id)   # 요청 원문에 사용자 코드가 들어 있음
        await c.execute("DELETE FROM jobs WHERE id=$1", job_id)            # 나머지 테이블은 ON DELETE CASCADE
    rt.forget(job_id)
    return {"ok": True}


# ------------------------------------------------------------------ 학습 화면

async def _ctx(job_id: str, cid: str, user: dict, need_ok: bool = True):
    job = await _job_or_404(job_id, user)
    c = await rt.concept(job_id, cid)
    if not c:
        raise APIError(404, "E_NOT_FOUND", "개념을 찾을 수 없습니다.")
    b = await rt.bundle(job_id, cid)
    if need_ok and (not b or b["status"] != "ok"):
        raise APIError(409, "E_NOT_READY", "이 개념의 레슨이 아직 준비되지 않았습니다.")
    src = await rt.load_source(job_id)
    return job, c, b, src


# 힌트·설명 시도·점검은 job·개념 단위로 센다. job에 들어올 때 이미 주인 확인(_job_or_404)을 거쳤으므로
# 여기서는 사용자 조건이 필요 없다 (기록에는 user_id를 남긴다)
SAME_CONCEPT = "job_id=$1 AND concept_id=$2"


async def _hints_used(job_id: str, cid: str) -> int:
    return await rt.db.fetchval(f"SELECT COUNT(*) FROM hints WHERE {SAME_CONCEPT}", job_id, cid)


async def _last_attempt(job_id: str, cid: str) -> dict | None:
    return await rt.db.fetchrow(f"SELECT * FROM explain_attempts WHERE {SAME_CONCEPT} ORDER BY id DESC LIMIT 1", job_id, cid)


async def _last_check(job_id: str, cid: str) -> dict | None:
    return await rt.db.fetchrow(f"SELECT result, verdict FROM impl_checks WHERE {SAME_CONCEPT} ORDER BY id DESC LIMIT 1",
                                job_id, cid)


@app.get("/api/jobs/{job_id}/concepts/{cid}")
async def get_concept(job_id: str, cid: str, user: dict = Depends(current_user)):
    """학습 화면. 루브릭 포인트는 채점 전까지 숨기고 과제 문구(task)와 개수만 준다."""
    job, c, b, _ = await _ctx(job_id, cid, user, need_ok=False)
    out = {"concept": c, "status": b["status"] if b else "pending", "goal": job["goal"]}
    if b and b["status"] == "ok":
        if not b["exposed"]:
            await rt.db.set_bundle(job_id, cid, exposed=True)
        names = {x["id"]: x["name"] for x in await rt.concepts(job_id)}
        n_hints = len(b["hints"] or []) if c["kind"] == "todo" else 0
        lc = await _last_check(job_id, cid)
        last = await _last_attempt(job_id, cid)
        issued_hints = await rt.db.fetch(f"SELECT hint FROM hints WHERE {SAME_CONCEPT} ORDER BY id", job_id, cid)
        out.update(
            lesson=b["lesson"], task=b["rubric"]["task"], n_points=len(b["rubric"]["points"]),
            n_hints=n_hints, hint_levels=HINT_LEVELS[:n_hints] if c.get("role") == "task" else [],
            hints_used=len(issued_hints), issued_hints=[row["hint"] for row in issued_hints],
            penalty_per_hint=HINT_PENALTY,
            needs=[{"id": i, "name": names.get(i, i)} for i in c.get("needs") or []],
            used_by=[{"id": i, "name": names.get(i, i)} for i in c.get("used_by") or []],
            last_check=lc["result"] if lc else None,
            last_attempt=_attempt_view(last, b["rubric"], job["goal"]) if last else None,
        )
    elif b and b["status"] == "failed":
        out["fail_reason"] = b["fail_reason"]
    return out


class TextIn(BaseModel):
    text: str = ""


@app.post("/api/jobs/{job_id}/concepts/{cid}/hint")
async def hint(job_id: str, cid: str, body: TextIn, user: dict = Depends(current_user)):
    _, c, b, _ = await _ctx(job_id, cid, user)
    used = await _hints_used(job_id, cid)
    h = AI.next_hint(c, {"hints": b["hints"], "rubric": b["rubric"]}, used)
    if h is None:
        return {"hint": None, "hints_used": used, "message": "더 줄 힌트가 없어요."}
    await rt.db.execute("INSERT INTO hints (job_id, concept_id, user_id, hint, created_at) VALUES ($1,$2,$3,$4,$5)",
                        job_id, cid, user["id"], h, now())
    return {"hint": h, "hints_used": used + 1, "penalty_per_hint": HINT_PENALTY}


@app.post("/api/jobs/{job_id}/concepts/{cid}/ask")
async def ask(job_id: str, cid: str, body: TextIn, user: dict = Depends(current_user)):
    _, c, b, src = await _ctx(job_id, cid, user)
    q = body.text.strip()
    if not q:
        raise APIError(400, "E_EMPTY", "질문을 입력해 주세요.", "text")
    if len(q) > ai_settings.max_question_chars:
        raise APIError(400, "E_TOO_LARGE", f"질문은 {ai_settings.max_question_chars:,}자까지입니다.", "text")
    return {"answer": await AI.ask(rt.llm, src, c, b["lesson"], q, job_id=job_id)}


@app.post("/api/jobs/{job_id}/concepts/{cid}/submit")
async def submit(job_id: str, cid: str, body: TextIn, user: dict = Depends(current_user)):
    _, c, b, src = await _ctx(job_id, cid, user)
    t = body.text.strip()
    if not t:
        raise APIError(400, "E_EMPTY", "제출할 내용을 입력해 주세요.", "text")
    if len(t) > settings.max_submit_chars:
        raise APIError(400, "E_TOO_LARGE", f"{settings.max_submit_chars:,}자까지입니다.", "text")
    return {"feedback": await AI.submit_feedback(rt.llm, src, c, b["rubric"], t, job_id=job_id)}


@app.post("/api/jobs/{job_id}/concepts/{cid}/check")
async def check(job_id: str, cid: str, body: TextIn, user: dict = Depends(current_user)):
    """구현 점검 (ai_backend.ImplCheck): 로컬 문법 검사 + 루브릭 항목별 체크리스트. 정답 코드는 주지 않는다."""
    _, c, b, src = await _ctx(job_id, cid, user)
    code = body.text.strip("\n")
    if not code.strip():
        raise APIError(400, "E_EMPTY", "점검할 코드를 붙여 넣어 주세요.", "text")
    if len(code) > ai_settings.max_code_check_chars:
        raise APIError(400, "E_TOO_LARGE", f"코드는 {ai_settings.max_code_check_chars:,}자까지입니다.", "text")
    res = await AI.check_implementation(rt.llm, src, c, b["rubric"], code, job_id=job_id)
    await rt.db.execute("INSERT INTO impl_checks (job_id, concept_id, user_id, code, result, verdict, created_at)"
                        " VALUES ($1,$2,$3,$4,$5,$6,$7)", job_id, cid, user["id"], code, res, res["verdict"], now())
    return res


# ------------------------------------------------------------------ 설명 · 채점

def _points_view(results: list[dict], rubric: dict) -> list[dict]:
    """PointGrade에 루브릭 포인트 문장·근거 줄을 붙인다 (채점 후에는 포인트를 공개)."""
    rp = {p["id"]: p for p in rubric["points"]}
    return [{**r, "text": rp[r["id"]]["text"], "lines": rp[r["id"]]["lines"], "category": rp[r["id"]].get("category")}
            for r in results if r["id"] in rp]


def _attempt_view(a: dict, rubric: dict, goal: str) -> dict:
    final = a["round2"] or a["round1"]
    return {"attempt_id": a["id"], "try_no": a["try_no"], "round": 2 if a["round2"] else 1,
            "round1_text": a["round1_text"], "round2_text": a["round2_text"],
            "points": _points_view(final, rubric), "round1_points": _points_view(a["round1"], rubric),
            "followup": a["followup"], "score": a["score"], "passed": a["passed"], "feedback": a["feedback"],
            "misconceptions": a["misconceptions"], "hints_used": a["hints_used"],
            "threshold": PASS_THRESHOLD.get(goal)}


async def _reward(user: dict, job: dict, concept: dict, attempt: dict) -> dict | None:
    """출석 · 뱃지 · 보상 (progress.py). 여기서 실패해도 채점 결과는 돌려준다 (시도는 이미 저장됨)."""
    try:
        return await P.on_explain(rt.db, user["id"], job, concept, attempt)
    except Exception:
        log.exception("보상 처리 실패: job %s concept %s", job["id"], concept.get("id"))
        return None


def _check_text(text: str, what: str) -> str:
    text = text.strip()
    if not text:
        raise APIError(400, "E_EMPTY", f"{what}을 입력해 주세요.", "text")
    if len(text) > ai_settings.max_explain_chars:
        raise APIError(400, "E_TOO_LARGE", f"{what}은 {ai_settings.max_explain_chars:,}자까지입니다.", "text")
    return text


@app.post("/api/jobs/{job_id}/concepts/{cid}/explain")
async def explain(job_id: str, cid: str, body: TextIn, user: dict = Depends(current_user)):
    """1차 설명 채점. 빠진 포인트가 있으면 추가 질문(followup)을 하나 만든다. 매번 새 시도(try_no)."""
    job, c, b, src = await _ctx(job_id, cid, user)
    text = _check_text(body.text, "설명")
    rubric, goal = b["rubric"], job["goal"]
    hints_used = await _hints_used(job_id, cid)
    pts, absorbed, mis = await AI.grade(rt.llm, src, c, rubric, goal, text, job_id=job_id)
    score = AI.compute_score(pts, hints_used)
    ok = AI.passed(score, goal)
    feedback = AI.make_feedback(pts, rubric, ok, absorbed)
    fp = AI.pick_followup_point(pts)
    followup = None
    if fp:
        followup = {"point_id": fp["id"], "question": await AI.make_followup(rt.llm, c, rubric, fp, text, job_id=job_id)}
    t = now()
    aid = await rt.db.fetchval(
        "INSERT INTO explain_attempts (job_id, concept_id, user_id, try_no, round1_text, round1, followup, hints_used,"
        " score, passed, feedback, misconceptions, absorbed, created_at, updated_at)"
        " VALUES ($1,$2,$3,"
        "  (SELECT COUNT(*) + 1 FROM explain_attempts WHERE job_id=$1 AND concept_id=$2),"
        "  $4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$13) RETURNING id",
        job_id, cid, user["id"], text, pts, followup, hints_used, score, ok, feedback, mis, absorbed, t)
    a = await rt.db.fetchrow("SELECT * FROM explain_attempts WHERE id=$1", aid)
    return {**_attempt_view(a, rubric, goal), "reward": await _reward(user, job, c, a)}


@app.post("/api/jobs/{job_id}/concepts/{cid}/followup")
async def followup(job_id: str, cid: str, body: TextIn, user: dict = Depends(current_user)):
    """추가 질문에 대한 답 → 2차 채점. 포인트별로 1차보다 낮아지지 않는다(merge_rounds)."""
    job, c, b, src = await _ctx(job_id, cid, user)
    a = await _last_attempt(job_id, cid)
    if not a or not a["followup"] or a["round2"]:
        raise APIError(409, "E_NO_FOLLOWUP", "답할 추가 질문이 없습니다.")
    ans = _check_text(body.text, "답변")
    rubric, goal = b["rubric"], job["goal"]
    pts2, absorbed, mis = await AI.grade(rt.llm, src, c, rubric, goal, a["round1_text"], job_id=job_id,
                                         followup=a["followup"], answer=ans)
    pts = AI.merge_rounds(a["round1"], pts2)
    score = AI.compute_score(pts, a["hints_used"])
    ok = AI.passed(score, goal)
    feedback = AI.make_feedback(pts, rubric, ok, absorbed)
    mis_all = list(dict.fromkeys([*(a["misconceptions"] or []), *mis]))[:3]
    await rt.db.execute(
        "UPDATE explain_attempts SET round2_text=$2, round2=$3, score=$4, passed=$5, feedback=$6, misconceptions=$7,"
        " absorbed=$8, updated_at=$9 WHERE id=$1",
        a["id"], ans, pts, score, ok, feedback, mis_all, [*(a["absorbed"] or []), *absorbed], now())
    a = await rt.db.fetchrow("SELECT * FROM explain_attempts WHERE id=$1", a["id"])
    return {**_attempt_view(a, rubric, goal), "reward": await _reward(user, job, c, a)}


@app.post("/api/jobs/{job_id}/concepts/{cid}/reset")
async def reset(job_id: str, cid: str, body: TextIn, user: dict = Depends(current_user)):
    await _ctx(job_id, cid, user)
    return {"ok": True}  # 다음 explain 호출이 새 시도를 만든다 (기록은 유지)


@app.get("/api/jobs/{job_id}/results")
async def results(job_id: str, user: dict = Depends(current_user)):
    """결과 화면: 개념별 최근 시도 기준 점수, 빠진 포인트, 복습 목록."""
    job = await _job_or_404(job_id, user)
    goal = job["goal"]
    out, scores = [], []
    for c in await rt.concepts(job_id):
        b = await rt.bundle(job_id, c["id"])
        lc = await _last_check(job_id, c["id"])
        item = {"id": c["id"], "order": c.get("order"), "name": c["name"], "kind": c["kind"], "ranges": c["ranges"],
                "role": c.get("role"), "status": b["status"] if b else "pending",
                "check": lc["verdict"] if lc else None, "hints_used": await _hints_used(job_id, c["id"]),
                "score": None, "passed": None, "try_no": None, "feedback": None, "missing": [], "review": []}
        if b and b["status"] == "ok":
            a = await _last_attempt(job_id, c["id"])
            if a:
                v = _attempt_view(a, b["rubric"], goal)
                r1 = {p["id"]: p["result"] for p in v["round1_points"]}
                item.update(score=v["score"], passed=v["passed"], try_no=v["try_no"], feedback=v["feedback"])
                item["missing"] = [p for p in v["points"] if p["result"] != "met"]
                # 복습용 (규칙 기반): 첫 설명에서 met → 한 줄로 압축, 그 외 → 원문 그대로
                item["review"] = [{"point_id": p["id"], "text": p["text"], "lines": p["lines"], "result": p["result"],
                                   "core": p.get("core"),
                                   "mode": "compressed" if r1.get(p["id"]) == "met" else "full"} for p in v["points"]]
                scores.append(v["score"])
        out.append(item)
    weak = [x["id"] for x in out if x["score"] is not None
            and (not x["passed"] or any(m["result"] == "missing" for m in x["missing"]))]
    tasks = [x for x in out if x.get("role") == "task"]
    return {"job_id": job_id, "title": job["title"], "goal": goal, "threshold": PASS_THRESHOLD.get(goal),
            "scope": job["scope_effective"] or job["scope"],
            "solve": {"n_tasks": len(tasks), "planned": sum(1 for x in tasks if x["passed"]),
                      "checked_ok": sum(1 for x in tasks if x["check"] == "looks_correct")} if tasks else None,
            "concepts": out, "overall": round(sum(scores) / len(scores), 1) if scores else None,
            "n_attempted": len(scores), "n_passed": sum(1 for x in out if x["passed"]), "n_total": len(out), "weak": weak}


# ------------------------------------------------------------------ 학습 진행 · 보상

@app.get("/api/progress")
async def get_progress(days: int = 105, user: dict = Depends(current_user)):
    """포인트 · 정지권 · 스트릭 · 최근 days일 잔디 · 뱃지 · 오늘 받은 수 (progress.py snapshot)."""
    return await P.snapshot(rt.db, user["id"], max(1, min(days, 400)))


# ------------------------------------------------------------------ 디버그 (OTP_DEBUG_API=1일 때만)

@app.get("/api/debug/jobs/{job_id}/calls")
async def debug_calls(job_id: str, user: dict = Depends(current_user)):
    await _job_or_404(job_id, user)
    return await rt.db.fetch("SELECT id, purpose, concept_id, attempt, prompt_tokens, completion_tokens, finish_reason,"
                             " latency_ms, error FROM llm_calls WHERE job_id=$1 ORDER BY id", job_id)


@app.get("/api/debug/jobs/{job_id}/attempts")
async def debug_attempts(job_id: str, user: dict = Depends(current_user)):
    await _job_or_404(job_id, user)
    return await rt.db.fetch("SELECT id, concept_id, attempt, verdict, reasons, absorbed FROM attempt_log"
                             " WHERE job_id=$1 ORDER BY id", job_id)


@app.get("/api/debug/jobs/{job_id}/error")
async def debug_error(job_id: str, user: dict = Depends(current_user)):
    job = await _job_or_404(job_id, user)
    return {"error_code": job["error_code"], "error_message": job["error_message"], "stage": job["stage"]}


# ------------------------------------------------------------------ 프론트 (마지막에 등록: 위의 /api 경로가 먼저 매칭됨)

if settings.frontend_dir.is_dir():
    app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
else:
    log.warning("프론트 폴더가 없음: %s", settings.frontend_dir)
