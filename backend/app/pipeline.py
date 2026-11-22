"""job 워커: otp_ai.run_job을 돌리고, 콜백마다 DB에 저장한다.

- 직렬 처리: 프로세스 안의 asyncio 큐 하나 + 워커 하나. LLM 잠금(otp_ai.LLM)도 프로세스 안에 있어서
  Cloud Run 인스턴스는 1개로 둔다(--max-instances 1).
- 배포 중에는 옛 인스턴스와 새 인스턴스가 잠깐 같이 뜬다. 워커는 PostgreSQL advisory lock을 잡은 쪽만 돌고,
  잠금을 잡은 뒤에 DB에서 끝나지 않은 job을 다시 읽어 큐에 넣는다(재시작 복구).
- 재시작 복구: 저장해 둔 원문(source)·개념 목록(concepts)·끝난 번들(done)을 run_job에 넘기면 남은 번들만 만든다.
"""
from __future__ import annotations

import asyncio
import dataclasses
import logging
from collections import deque

from otp_ai import LLM, BundleState, Chunk, JobResult, Source, run_job
from otp_ai import settings as ai_settings
from otp_ai.ingest.source import Document

from .db import DB, WORKER_LOCK, now

log = logging.getLogger("otp.pipeline")

JOB_STAGES = ["queued", "validating", "parsing", "chunking", "extracting", "generating", "ready"]


def source_to_dict(src: Source) -> dict:
    """Source(데이터클래스) → JSONB에 넣을 dict. documents(문서·구역)까지 전부."""
    return dataclasses.asdict(src)


def source_from_dict(d: dict) -> Source:
    """DB에서 되살리기. documents를 반드시 넘긴다: 비어 있으면 Source가 kind·cells로 다시 계산하는데,
    그건 예전 형식(.py·.ipynb 한 파일)만 맞고 글(.txt·.md)·PDF·이미지·여러 문서는 틀어진다.
    (documents가 없는 ai-0.2.0 시절 행은 그 재계산으로 그대로 동작)"""
    return Source(filename=d["filename"], kind=d["kind"], lines=d["lines"], cells=d.get("cells"),
                  chunks=[Chunk(**c) for c in d.get("chunks") or []], meta=d.get("meta") or {},
                  documents=[Document.from_dict(x) for x in d.get("documents") or []])


class Runtime:
    def __init__(self, db: DB, llm: LLM):
        self.db = db
        self.llm = llm
        self.queue: asyncio.Queue[str] = asyncio.Queue()
        self._waiting: deque[str] = deque()          # 큐 순서 (대기 순번 표시용)
        self._sources: dict[str, Source] = {}        # 원문 캐시 (채점·질문마다 DB에서 다시 읽지 않게)
        self._task: asyncio.Task | None = None
        self._lock_conn = None
        self.current_job: str | None = None
        self.worker_state = "starting"               # starting → waiting_lock → running

    # ------------------------------------------------------------ 큐
    def start(self) -> None:
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass
        if self._lock_conn is not None:
            try:
                await self._lock_conn.close()
            except Exception:
                pass

    def enqueue(self, job_id: str) -> None:
        if job_id not in self._waiting:
            self._waiting.append(job_id)
            self.queue.put_nowait(job_id)

    def queue_position(self, job_id: str) -> int | None:
        """1이면 다음 차례. 처리 중이거나 큐에 없으면 None."""
        try:
            return self._waiting.index(job_id) + 1
        except ValueError:
            return None

    async def _run(self) -> None:
        self.worker_state = "waiting_lock"
        self._lock_conn = await self.db.connect_raw()
        await self._lock_conn.execute("SELECT pg_advisory_lock($1)", WORKER_LOCK)   # 다른 인스턴스가 쥐고 있으면 여기서 기다림
        self.worker_state = "running"
        await self.resume_unfinished()
        while True:
            job_id = await self.queue.get()
            if job_id in self._waiting:
                self._waiting.remove(job_id)
            self.current_job = job_id
            try:
                await self.process(job_id)
            except asyncio.CancelledError:
                raise
            except Exception as e:  # 워커는 죽지 않는다
                log.exception("job %s crashed", job_id)
                try:
                    await self.db.set_job(job_id, status="failed", error_code="E_INTERNAL",
                                          error_message=f"{type(e).__name__}: {e}"[:2000], finished_at=now())
                except Exception:
                    log.exception("job %s: 실패 상태 저장도 실패", job_id)
            finally:
                self.current_job = None

    async def resume_unfinished(self) -> None:
        rows = await self.db.fetch("SELECT id FROM jobs WHERE status NOT IN ('ready','failed') ORDER BY created_at")
        for r in rows:
            await self.db.execute("UPDATE bundles SET status='pending' WHERE job_id=$1 AND status IN ('generating','regenerating')",
                                  r["id"])
            self.enqueue(r["id"])
        if rows:
            log.info("재시작 복구: job %d개를 다시 큐에 넣음", len(rows))

    # ------------------------------------------------------------ 생성
    async def create_job(self, *, job_id: str, session_id: str | None, raw: bytes, filename: str | None, pasted: bool,
                         instructions: str | None, goal: str, scope: str) -> str:
        t = now()
        async with self.db.transaction() as c:
            await c.execute(
                "INSERT INTO jobs (id, session_id, title, status, stage, goal, scope, instructions, settings,"
                " stage_times, created_at, updated_at) VALUES ($1,$2,$3,'queued','queued',$4,$5,$6,$7,$8,$9,$9)",
                job_id, session_id, filename or "붙여넣은 코드", goal, scope, instructions,
                ai_settings.snapshot(), {"queued": t}, t)
            await c.execute("INSERT INTO sources (job_id, filename, pasted, raw) VALUES ($1,$2,$3,$4)",
                            job_id, filename, pasted, raw)
        self.enqueue(job_id)
        return job_id

    async def process(self, job_id: str) -> None:
        job = await self.db.fetchrow("SELECT * FROM jobs WHERE id=$1", job_id)
        if not job or job["status"] in ("ready", "failed"):
            return
        row = await self.db.fetchrow("SELECT filename, pasted, raw, source FROM sources WHERE job_id=$1", job_id)
        if not row:
            return
        src = source_from_dict(row["source"]) if row["source"] else None
        concepts = await self.concepts(job_id)
        done = {r["concept_id"]: BundleState(concept_id=r["concept_id"], status=r["status"], lesson=r["lesson"],
                                             rubric=r["rubric"], hints=r["hints"] or [], attempts=r["attempts"],
                                             fail_reason=r["fail_reason"], ready_at=r["ready_at"])
                for r in await self.db.fetch("SELECT * FROM bundles WHERE job_id=$1 AND status IN ('ok','failed')", job_id)}
        await self.db.set_job(job_id, error_code=None, error_message=None, finished_at=None)
        saved_source = src is not None

        async def on_stage(j: JobResult) -> None:
            nonlocal saved_source
            if j.source is not None and not saved_source:
                await self.db.execute("UPDATE sources SET source=$2 WHERE job_id=$1", job_id, source_to_dict(j.source))
                self._sources[job_id] = j.source
                saved_source = True
            if j.status == "failed":
                await self.db.set_job(job_id, status="failed", error_code=j.error_code,
                                      error_message=(j.error_message or "")[:4000], finished_at=j.finished_at or now())
            elif j.status == "ready":
                await self.db.mark_stage(job_id, "ready", finished_at=j.finished_at or now())
            elif j.status == "extracting":   # 이 시점의 제목은 파일명. LLM이 지은 제목은 on_concepts에서
                await self.db.mark_stage(job_id, j.status, **({"title": j.title} if j.title else {}))
            else:
                await self.db.mark_stage(job_id, j.status)

        async def on_concepts(j: JobResult) -> None:
            ex = j.extract
            t = now()
            async with self.db.transaction() as c:
                await c.execute("DELETE FROM concepts WHERE job_id=$1", job_id)
                for i, cpt in enumerate(j.concepts):
                    await c.execute("INSERT INTO concepts (job_id, id, ord, data) VALUES ($1,$2,$3,$4)",
                                    job_id, cpt["id"], i, cpt)
                    await c.execute("INSERT INTO bundles (job_id, concept_id, status, updated_at) VALUES ($1,$2,'pending',$3)",
                                    job_id, cpt["id"], t)
                await c.execute(
                    "UPDATE jobs SET title=$2, scope_effective=$3, scope_note=$4, todo_sites=$5, rule_added=$6, notes=$7,"
                    " updated_at=$8 WHERE id=$1",
                    job_id, j.title, ex.scope if ex else None, ex.note if ex else None,
                    list(ex.todo_sites) if ex else [], ex.rule_added if ex else 0, list(j.notes), t)

        async def on_bundle(j: JobResult, b: BundleState) -> None:
            await self.db.set_bundle(job_id, b.concept_id, status=b.status, lesson=b.lesson, rubric=b.rubric,
                                     hints=list(b.hints), attempts=b.attempts, fail_reason=b.fail_reason,
                                     ready_at=b.ready_at)

        async def on_attempt(j: JobResult, rec: dict) -> None:
            await self.db.execute(
                "INSERT INTO attempt_log (job_id, concept_id, attempt, verdict, reasons, absorbed, raw, created_at)"
                " VALUES ($1,$2,$3,$4,$5,$6,$7,$8)",
                job_id, rec["concept_id"], rec["attempt"], rec["verdict"], rec["reasons"], rec["absorbed"],
                rec["raw"], now())

        await run_job(self.llm, bytes(row["raw"]), row["filename"], pasted=row["pasted"],
                      instructions=job["instructions"], goal=job["goal"], scope=job["scope"], job_id=job_id,
                      source=src, concepts=concepts or None, done=done,
                      on_stage=on_stage, on_concepts=on_concepts, on_bundle=on_bundle, on_attempt=on_attempt)

    async def retry(self, job_id: str) -> None:
        """실패한 job/번들을 다시 처리. 사용자에게 이미 보여 준 번들은 건드리지 않는다."""
        await self.db.execute("UPDATE bundles SET status='pending', attempts=0, fail_reason=NULL"
                              " WHERE job_id=$1 AND status='failed' AND NOT exposed", job_id)
        await self.db.set_job(job_id, status="queued", error_code=None, error_message=None, finished_at=None)
        self.enqueue(job_id)

    def forget(self, job_id: str) -> None:
        self._sources.pop(job_id, None)

    # ------------------------------------------------------------ 조회
    async def load_source(self, job_id: str) -> Source | None:
        if job_id in self._sources:
            return self._sources[job_id]
        d = await self.db.fetchval("SELECT source FROM sources WHERE job_id=$1", job_id)
        if not d:
            return None
        src = self._sources[job_id] = source_from_dict(d)
        return src

    async def concepts(self, job_id: str) -> list[dict]:
        rows = await self.db.fetch("SELECT data FROM concepts WHERE job_id=$1 ORDER BY ord", job_id)
        return [r["data"] for r in rows]

    async def concept(self, job_id: str, cid: str) -> dict | None:
        return await self.db.fetchval("SELECT data FROM concepts WHERE job_id=$1 AND id=$2", job_id, cid)

    async def bundle(self, job_id: str, cid: str) -> dict | None:
        return await self.db.fetchrow("SELECT * FROM bundles WHERE job_id=$1 AND concept_id=$2", job_id, cid)
