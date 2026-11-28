"""API 전체 흐름 (가짜 LLM + 테스트용 PostgreSQL). AI 출력이 schemas/ai_backend.py 모양 그대로 나가는지도 본다."""
from __future__ import annotations

import asyncio
import threading

import pytest
from conftest import EDGE, VAL, S, TEST_DB, login, run_async, upload, wait_job

CONCEPT_FIELDS = set(S.Concept.model_fields)
POINT_FIELDS = set(S.PointGrade.model_fields)


def _only(d: dict, keys: set) -> dict:
    return {k: v for k, v in d.items() if k in keys}


def _query(sql: str, *args):
    import asyncpg

    async def go():
        conn = await asyncpg.connect(TEST_DB)
        try:
            return [dict(r) for r in await conn.fetch(sql, *args)]
        finally:
            await conn.close()
    return run_async(go())


# ------------------------------------------------------------------ 기본 흐름

def test_flow_explain_followup_results(client):
    c = client
    assert c.patch("/api/auth/me", json={"pet_id": "pet2"}).json()["pet_id"] == "pet2"
    jid = upload(c, VAL / "01_fc_layer.py", goal="exam")
    st = wait_job(c, jid)
    assert st["status"] == "ready" and st["error"] is None and len(st["concepts"]) >= 3
    assert all(x["status"] == "ok" for x in st["concepts"])
    assert st["concepts"][1]["attempts"] == 2                        # 가짜 LLM은 c2 첫 시도를 일부러 반려
    assert [s_["state"] for s_ in st["progress"]["stages"]] == ["done"] * 7
    # 개념 목록은 ai_backend.Concept 모양 + 번들 상태
    S.ExtractResult.model_validate({"concepts": [_only(x, CONCEPT_FIELDS) for x in st["concepts"]], "scope": "full"})

    src = c.get(f"/api/jobs/{jid}/source").json()
    assert src["kind"] == "py" and len(src["lines"]) > 50

    cid = st["concepts"][0]["id"]
    g = c.get(f"/api/jobs/{jid}/concepts/{cid}").json()
    S.Lesson.model_validate(g["lesson"])
    S.Concept.model_validate(g["concept"])
    assert g["task"] and g["n_points"] >= 2 and "points" not in g        # 루브릭 포인트는 채점 전 숨김

    e = c.post(f"/api/jobs/{jid}/concepts/{cid}/explain", json={"text": "모르겠어요"}).json()
    assert e["round"] == 1 and e["try_no"] == 1 and e["followup"]["question"] and e["score"] < 50 and e["feedback"]
    S.GradeOutput.model_validate({"points": [_only(p, POINT_FIELDS) for p in e["points"]],
                                  "misconceptions": e["misconceptions"]})
    assert all(p["text"] and p["lines"] for p in e["points"])          # 채점 후에는 포인트 공개

    f = c.post(f"/api/jobs/{jid}/concepts/{cid}/followup",
               json={"text": "입력과 출력, 핵심 계산 과정, 경계 조건"}).json()
    assert f["round"] == 2 and f["score"] >= e["score"]
    assert c.post(f"/api/jobs/{jid}/concepts/{cid}/followup", json={"text": "x"}).status_code == 409

    h = c.post(f"/api/jobs/{jid}/concepts/{cid}/hint", json={}).json()
    assert h["hint"] and h["hints_used"] == 1
    assert c.post(f"/api/jobs/{jid}/concepts/{cid}/ask", json={"text": "왜요?"}).json()["answer"]
    assert c.post(f"/api/jobs/{jid}/concepts/{cid}/explain", json={"text": ""}).status_code == 400
    assert c.post(f"/api/jobs/{jid}/concepts/{cid}/explain", json={"text": "x" * 3000}).status_code == 400

    # 두 번째 시도: 힌트 1회 감점이 들어간다
    e2 = c.post(f"/api/jobs/{jid}/concepts/{cid}/explain", json={"text": "모르겠어요"}).json()
    assert e2["try_no"] == 2 and e2["hints_used"] == 1

    r = c.get(f"/api/jobs/{jid}/results").json()
    assert r["n_attempted"] == 1 and r["concepts"][0]["try_no"] == 2 and r["concepts"][0]["review"]
    assert r["threshold"] == 80 and cid in r["weak"]
    assert c.get("/api/jobs").json()[0]["job_id"] == jid
    assert c.post("/api/events", json={"type": "tab_hidden"}).json()["ok"]

    # LLM 호출 기록은 ai_backend.LLMCallRecord 모양으로 저장된다
    rows = _query("SELECT purpose, job_id, concept_id, attempt, model, request, output, reasoning, prompt_tokens,"
                  " completion_tokens, finish_reason, latency_ms, error, created_at FROM llm_calls WHERE job_id=$1", jid)
    assert {"extract", "bundle", "grade1", "followup", "grade2", "ask"} <= {x["purpose"] for x in rows}
    import json
    for x in rows:
        S.LLMCallRecord.model_validate({**x, "request": json.loads(x["request"])})


def test_solve_flow_and_impl_check(client):
    c = client
    jid = upload(c, VAL / "01_fc_layer.py", scope="solve")
    st = wait_job(c, jid)
    assert st["status"] == "ready" and st["scope_effective"] == "solve" and st["n_todo_sites"] == 7
    roles = [x["role"] for x in st["concepts"]]
    assert roles.count("task") >= 5
    task = next(x for x in st["concepts"] if x["role"] == "task")
    g = c.get(f"/api/jobs/{jid}/concepts/{task['id']}").json()
    assert g["issued_hints"] == []
    assert g["lesson"]["blocks"][0]["type"] == "requirement" and g["hint_levels"] == ["방향", "도구", "의사코드"]
    issued_hint = c.post(f"/api/jobs/{jid}/concepts/{task['id']}/hint", json={}).json()["hint"]
    assert issued_hint.startswith("[방향]")
    chk = c.post(f"/api/jobs/{jid}/concepts/{task['id']}/check",
                 json={"text": "def forward(self, x)\n    pass"}).json()
    S.ImplCheck.model_validate(chk)
    assert chk["syntax_ok"] is False and chk["verdict"] == "needs_work"
    chk = c.post(f"/api/jobs/{jid}/concepts/{task['id']}/check",
                 json={"text": "    self.x = x\n    return x @ self.W + self.b"}).json()
    assert chk["syntax_ok"] and chk["verdict"] == "looks_correct"
    g = c.get(f"/api/jobs/{jid}/concepts/{task['id']}").json()
    assert g["last_check"]["verdict"] == "looks_correct" and g["hints_used"] == 1
    assert g["issued_hints"] == [issued_hint]
    r = c.get(f"/api/jobs/{jid}/results").json()
    assert r["scope"] == "solve" and r["solve"]["checked_ok"] == 1
    # TODO 없는 파일은 자동으로 전체 범위
    st2 = wait_job(c, upload(c, VAL / "02_linked_list.py", scope="solve"))
    assert st2["status"] == "ready" and st2["scope_effective"] == "full" and st2["scope_note"]


def test_paste_and_ipynb(client):
    jid = client.post("/api/jobs", data={"code": (VAL / "03_text_stats.py").read_text(encoding="utf-8")}).json()["job_id"]
    st = wait_job(client, jid)
    assert st["status"] == "ready"
    assert client.get(f"/api/jobs/{jid}/source").json()["filename"] == "pasted.py"
    st = wait_job(client, upload(client, VAL / "04_kmeans.ipynb"))
    assert st["status"] == "ready"
    src = client.get(f"/api/jobs/{st['job_id']}/source").json()
    assert src["kind"] == "ipynb" and src["cells"]


# ------------------------------------------------------------------ 실패 · 잘못된 요청

@pytest.mark.parametrize("name,code", [("binary.py", "E_BINARY"), ("wrong_ext.rtf", "E_UNSUPPORTED_TYPE"),
                                       ("empty.py", "E_EMPTY")])
def test_bad_file_rejected_at_upload(client, name, code):
    """형식·빈 내용·바이너리는 올리는 순간 400 (job을 만들지 않아 하루 한도도 그대로)."""
    r = client.post("/api/jobs", files={"file": (name, (EDGE / name).read_bytes())})
    assert r.status_code == 400 and r.json()["error"] == {"code": code, "message": r.json()["error"]["message"], "field": "file"}
    assert client.get("/api/jobs").json() == []


def test_bad_paste_rejected_at_upload(client):
    r = client.post("/api/jobs", data={"code": "   \n"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "E_EMPTY" and r.json()["error"]["field"] == "code"


def test_ingest_failures(client):
    """올릴 때 검사를 통과해도 읽다가 실패하면 job이 '실패'로 남는다 (노트북 JSON이 깨진 경우)."""
    st = wait_job(client, upload(client, EDGE / "broken.ipynb"))
    assert st["status"] == "failed" and st["error"]["code"] == "E_IPYNB_INVALID" and st["stage"] == "validating"
    assert [x["state"] for x in st["progress"]["stages"]][:2] == ["done", "failed"]
    assert client.get(f"/api/jobs/{st['job_id']}/source").status_code == 409


def test_edge_inputs_ok(client):
    for name in ["syntax_error.py", "long_file.py", "nbformat3.ipynb", "only_comments.py", "injection.py"]:
        st = wait_job(client, upload(client, EDGE / name), timeout=60)
        assert st["status"] == "ready", (name, st["error"])


def test_bad_requests(client):
    assert client.post("/api/jobs", data={"goal": "explain"}).status_code == 400
    assert client.post("/api/jobs", data={"goal": "zzz", "code": "x=1"}).status_code == 400
    assert client.post("/api/jobs", data={"scope": "zzz", "code": "x=1"}).status_code == 400
    assert client.get("/api/jobs/nope").status_code == 404
    assert client.get("/api/jobs/nope/concepts/c1").status_code == 404


def test_public_guards(client, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "debug_api", False)
    assert client.get("/api/debug/jobs/x/calls").status_code == 404
    h = client.get("/api/health")                               # 로그인 없이도 열리지만 설정·job id는 숨김
    assert h.status_code == 200 and h.json()["db"] is True and h.json()["worker"] == "running"
    assert "settings" not in h.json() and "current_job" not in h.json() and "database_url" not in h.text
    # Basic Auth는 설정했을 때만 (배포에서는 끔)
    monkeypatch.setattr(settings, "basic_auth", "team:pw")
    assert client.get("/api/health").status_code == 401
    assert client.get("/", follow_redirects=False).status_code == 401
    assert client.get("/api/health", auth=("team", "pw")).status_code == 200


def test_frontend_served(client):
    r = client.get("/")
    assert r.status_code == 200 and "<html" in r.text.lower()
    assert client.get("/css/tokens.css").status_code == 200


# ------------------------------------------------------------------ 재시작 복구 · 재시도 · 삭제

def test_resume_after_restart_keeps_finished_bundles(db_url):
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        login(c)
        jid = upload(c, VAL / "03_text_stats.py")
        st = wait_job(c, jid)
        assert st["status"] == "ready" and len(st["concepts"]) >= 2
        first, rest = st["concepts"][0]["id"], [x["id"] for x in st["concepts"][1:]]
    # 생성 도중 서버가 죽은 상태를 만든다: 첫 개념만 ok, 나머지는 생성 중
    _query("UPDATE jobs SET status='generating', stage='generating' WHERE id=$1", jid)
    _query("UPDATE bundles SET status='generating', lesson=NULL, rubric=NULL WHERE job_id=$1 AND concept_id <> $2", jid, first)
    n_before = _query("SELECT concept_id, COUNT(*) n FROM attempt_log WHERE job_id=$1 GROUP BY concept_id", jid)
    with TestClient(app) as c:
        login(c)                                               # 재시작해도 계정·세션은 DB에 있음
        st = wait_job(c, jid)
        assert st["status"] == "ready" and all(x["status"] == "ok" for x in st["concepts"])
    n_after = _query("SELECT concept_id, COUNT(*) n FROM attempt_log WHERE job_id=$1 GROUP BY concept_id", jid)
    before, after = {r["concept_id"]: r["n"] for r in n_before}, {r["concept_id"]: r["n"] for r in n_after}
    assert after[first] == before[first]                       # 끝난 번들은 다시 만들지 않음
    assert all(after[x] > before[x] for x in rest)
    assert len(_query("SELECT 1 FROM concepts WHERE job_id=$1", jid)) == len(st["concepts"])   # 개념 목록 고정


def test_retry_regenerates_only_unexposed_failed(client):
    jid = upload(client, VAL / "03_text_stats.py")
    st = wait_job(client, jid)
    a, b = st["concepts"][0]["id"], st["concepts"][1]["id"]
    client.get(f"/api/jobs/{jid}/concepts/{a}")                # a는 사용자에게 보여 줌 (exposed)
    _query("UPDATE bundles SET status='failed', fail_reason='[\"x\"]' WHERE job_id=$1 AND concept_id = ANY($2::text[])",
           jid, [a, b])
    assert client.post(f"/api/jobs/{jid}/retry").json()["ok"]
    st = wait_job(client, jid)
    status = {x["id"]: x["status"] for x in st["concepts"]}
    assert status[a] == "failed" and status[b] == "ok"


def test_delete_job_removes_everything(client):
    jid = upload(client, VAL / "08_tiny.py")
    st = wait_job(client, jid)
    cid = st["concepts"][0]["id"]
    client.post(f"/api/jobs/{jid}/concepts/{cid}/explain", json={"text": "모르겠어요"})
    assert client.delete(f"/api/jobs/{jid}").json()["ok"]
    assert client.get(f"/api/jobs/{jid}").status_code == 404
    for t in ("sources", "concepts", "bundles", "attempt_log", "explain_attempts", "llm_calls"):
        assert _query(f"SELECT 1 FROM {t} WHERE job_id=$1", jid) == [], t


def test_worker_waits_for_lock(db_url):
    """배포 중 두 인스턴스가 겹칠 때: 잠금을 쥔 쪽이 놓기 전까지 새 인스턴스의 워커는 job을 처리하지 않는다."""
    import asyncpg
    from fastapi.testclient import TestClient
    from app.db import WORKER_LOCK
    from app.main import app

    held, release = threading.Event(), threading.Event()

    def hold():
        async def go():
            conn = await asyncpg.connect(TEST_DB)
            await conn.execute("SELECT pg_advisory_lock($1)", WORKER_LOCK)
            held.set()
            await asyncio.get_running_loop().run_in_executor(None, release.wait)
            await conn.close()
        asyncio.run(go())

    t = threading.Thread(target=hold)
    t.start()
    held.wait(5)
    try:
        with TestClient(app) as c:
            login(c)
            jid = upload(c, VAL / "08_tiny.py")
            import time
            time.sleep(0.5)
            st = c.get(f"/api/jobs/{jid}").json()
            assert st["status"] == "queued" and st["queue_position"] == 1
            assert c.get("/api/health").json()["worker"] == "waiting_lock"
            release.set()
            assert wait_job(c, jid)["status"] == "ready"
    finally:
        release.set()
        t.join(5)
