"""업로드 한 건을 처음부터 끝까지 처리하는 실행기 (DB 없음).

[1]~[3] ingest → [4] 개념 추출(+solve 후처리) → [5]~[7] 개념 순서대로 번들 생성·검증·재생성.

- 평가(eval/)와 CLI가 이 함수로 파이프라인을 돌린다.
- 백엔드 job 워커의 참고 구현이기도 하다. 콜백(on_stage, on_concepts, on_bundle, on_attempt)에서
  DB에 저장하면 목업의 job 워커와 같은 동작이 된다. 상태 값은 ai/README.md "상태 값" 참고.
- 재시작 복구(이미 ok인 번들 건너뛰기)는 저장소를 가진 쪽(백엔드)이 맡는다.
  이어서 처리하려면 concepts와 done(이미 끝난 번들)을 넘긴다.
"""
from __future__ import annotations

import time
import traceback
import uuid
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from .generate import AttemptRecord, ExtractError, ExtractResult, extract_concepts, generate_bundle
from .ingest.images import is_image_name
from .ingest.archive import expand_inputs
from .ingest.source import ingest_many, IngestError, Source, ingest
from .ocr import transcribe_inputs
from .limits import check_limits, count_pages, source_tokens
from .llm import LLM, LLMError, active_provider, provider_model, use_provider
from .validate import Verdict


@dataclass
class BundleState:
    concept_id: str
    status: str = "pending"            # pending | generating | regenerating | ok | failed
    lesson: dict | None = None
    rubric: dict | None = None
    hints: list[str] = field(default_factory=list)
    attempts: int = 0
    fail_reason: list[str] | None = None
    ready_at: float | None = None       # ok가 된 시각 (유닉스 초)
    context: list[dict] = field(default_factory=list)   # ai-1.4.0: 검색으로 함께 본 원문 조각 [{path, lines}] (화면 "참고한 곳")


@dataclass
class JobResult:
    job_id: str
    status: str = "queued"              # queued → validating → parsing → chunking → extracting → generating → ready | failed
    error_code: str | None = None
    error_message: str | None = None
    title: str | None = None
    provider: str | None = None         # 이 job을 처리한 공급자 (local | gpt | claude | fake). 채점·질문도 같은 공급자로
    model: str | None = None            # 그 공급자의 모델 이름
    source: Source | None = None
    extract: ExtractResult | None = None
    concepts: list[dict] = field(default_factory=list)
    bundles: dict[str, BundleState] = field(default_factory=dict)
    attempt_log: list[dict] = field(default_factory=list)   # 번들 시도별 {concept_id, attempt, verdict, reasons, absorbed, raw}
    notes: list[str] = field(default_factory=list)          # 개념 추출 중 안내 (분할 추출, 재시도 등)
    input_note: str | None = None       # ai-0.8.0에서 로컬 전환 안내였으나 v2에서 전환을 없애 항상 None (호환용)
    started_at: float = field(default_factory=time.time)
    finished_at: float | None = None


Cb = Callable[..., Awaitable[None]] | None


async def _call(cb: Cb, *args: Any) -> None:
    if cb:
        await cb(*args)


async def run_job(llm: LLM, raw: bytes, filename: str | None, *, pasted: bool = False,
                  instructions: str | None = None, goal: str = "explain", scope: str = "full",
                  job_id: str | None = None,
                  source: Source | None = None, concepts: list[dict] | None = None,
                  done: dict[str, BundleState] | None = None,
                  on_stage: Cb = None, on_concepts: Cb = None, on_bundle: Cb = None, on_attempt: Cb = None,
                  provider: str | None = None, files: list[tuple[str, bytes]] | None = None,
                  instructions_path: str | None = None) -> JobResult:
    """provider: 이 job에 쓸 LLM 공급자 (local | gpt | claude | fake). None이면 settings.llm_provider.
    files (ai-0.5.0): 함께 올린 파일 [(이름, 바이트)] — 지시문 .txt/.md, 코드 여러 개. instructions(붙여 넣은 안내문)와
    함께 문서 리스트가 된다(ingest_many). raw=None이면 첫 문서는 files[0] 또는 instructions.
    ai-1.3.0: files에 압축 파일(.zip .tar .tar.gz .tgz .tar.bz2 .tar.xz)을 그대로 넘기거나, 폴더 업로드라면 이름을 상대 경로
    ("hw/src/main.c")로 넘긴다. 압축은 메모리에서 풀고 폴더·압축 안 파일은 거른다(source.meta.skipped). instructions_path:
    학생이 업로드 화면에서 고른 지시문 파일 경로(없으면 이름·위치·내용으로 찾음, source.meta.instructions_doc).
    같은 job의 채점·질문도 같은 공급자로 부르려면 job.provider를 저장해 두고 `with use_provider(job.provider):` 안에서 부른다.

    콜백 (모두 async, 선택):
    - on_stage(job: JobResult)                          job.status가 바뀔 때마다
    - on_concepts(job: JobResult)                       개념 목록이 확정됐을 때 (job.extract, job.concepts)
    - on_bundle(job: JobResult, b: BundleState)         번들 상태가 바뀔 때마다 (ok면 바로 화면에 공개 가능)
    - on_attempt(job: JobResult, rec: dict)             번들 생성 시도 하나가 끝날 때마다
    """
    with use_provider(provider):
        prov = active_provider()
        job = JobResult(job_id=job_id or uuid.uuid4().hex[:12], provider=prov, model=provider_model(prov))
        return await _run(job, llm, raw, filename, pasted, instructions, goal, scope, source, concepts, done,
                          on_stage, on_concepts, on_bundle, on_attempt, files, instructions_path)


async def _run(job: JobResult, llm: LLM, raw: bytes, filename: str | None, pasted: bool, instructions: str | None,
               goal: str, scope: str, source: Source | None, concepts: list[dict] | None,
               done: dict[str, BundleState] | None, on_stage: Cb, on_concepts: Cb, on_bundle: Cb, on_attempt: Cb,
               files: list[tuple[str, bytes]] | None = None, instructions_path: str | None = None) -> JobResult:
    async def stage(s: str) -> None:
        job.status = s
        await _call(on_stage, job)

    async def fail(code: str, msg: str) -> JobResult:
        job.error_code, job.error_message = code, msg
        job.finished_at = time.time()
        await stage("failed")
        return job

    try:
        # [1]~[3] 검증 · 파싱 · 청크
        if source is None:
            await stage("validating")
            try:
                # 2단계: 안내문 + 파일 여러 개 → 문서 리스트. 파일 하나에 안내문이 없으면 ingest()와 같다
                items = ([(filename, raw, pasted)] if raw is not None else []) + [(n, b, False) for n, b in files or []]
                # ai-1.3.0: 압축은 풀고 폴더 경로는 거른 뒤에 쪽수·받아쓰기 (압축 안 PDF·사진도 같은 이름으로)
                items, skipped, _ = expand_inputs(items)
                # 입력 길이 제한 (모든 공급자 같음): 쪽수는 받아쓰기 전에, 토큰은 원문을 만든 뒤에
                pages = count_pages(items)
                if msg := check_limits(pages, None):
                    return await fail("E_TOO_LARGE", msg)
                ocr = None
                if any(n and (n.lower().endswith((".pdf", ".docx", ".pptx")) or is_image_name(n)) for n, _, _ in items):
                    # 4단계: 스캔 PDF·이미지는 페이지 전체, 텍스트 PDF 속 큰 그림은 그 영역을 받아쓴다 (LLM)
                    await stage("parsing")
                    try:
                        ocr = await transcribe_inputs(llm, items, job_id=job.job_id)
                    except LLMError as e:
                        return await fail("E_LLM_UNAVAILABLE", str(e)[:500])
                source = ingest_many(items, instructions, ocr=ocr, skipped_in=skipped, prefer_instructions=instructions_path)
                if msg := check_limits(pages, source_tokens(source)):
                    return await fail("E_TOO_LARGE", msg)
            except IngestError as e:
                return await fail(e.code, e.message)
            await stage("parsing")
            await stage("chunking")
        job.source = source
        job.title = source.filename
        # 안내문이 원문의 글 문서가 됐으면 프롬프트에 따로 붙이지 않는다 (문서가 하나뿐인 예전 원문은 예전처럼)
        if len(source.documents) > 1 or source.kind == "text":
            instructions = None

        # [4] 개념 추출 (넘겨받은 목록이 있으면 그대로 → 재시작/재시도 시 목록 고정)
        if concepts:
            job.concepts = concepts
        else:
            await stage("extracting")

            async def on_note(t: str) -> None:
                job.notes.append(t)
            try:
                ex = await extract_concepts(llm, source, instructions, job.job_id, on_note=on_note, scope=scope)
            except ExtractError as e:
                return await fail(e.code, str(e))
            except LLMError as e:
                return await fail("E_LLM_UNAVAILABLE", str(e)[:500])
            job.extract, job.concepts = ex, ex.concepts
            if ex.title:
                job.title = ex.title
            await _call(on_concepts, job)

        job.bundles = {c["id"]: BundleState(c["id"]) for c in job.concepts}
        for cid, b in (done or {}).items():
            if cid in job.bundles:
                job.bundles[cid] = b

        # [5]~[7] 번들: 개념 순서대로, 각 개념의 재생성을 끝낸 뒤 다음 개념
        await stage("generating")
        for c in job.concepts:
            b = job.bundles[c["id"]]
            if b.status in ("ok", "failed"):
                continue
            ok_bundles = [{"rubric": x.rubric} for x in job.bundles.values() if x.status == "ok"]
            b.status, b.attempts = "generating", 0
            await _call(on_bundle, job, b)

            async def _on_attempt(rec: AttemptRecord, v: Verdict | None, b: BundleState = b) -> None:
                row = {"concept_id": b.concept_id, "attempt": rec.attempt, "verdict": rec.verdict,
                       "reasons": rec.reasons, "absorbed": rec.absorbed, "raw": rec.raw}
                job.attempt_log.append(row)
                b.attempts = rec.attempt
                await _call(on_attempt, job, row)

            async def _on_regen(attempt: int, b: BundleState = b) -> None:
                b.status = "regenerating"
                await _call(on_bundle, job, b)

            try:
                bundle, reasons, attempts = await generate_bundle(
                    llm, source, c, job.concepts, goal, instructions, ok_bundles, job.job_id,
                    on_attempt=_on_attempt, on_regen=_on_regen)
            except LLMError as e:
                b.status = "pending"
                await _call(on_bundle, job, b)
                return await fail("E_LLM_UNAVAILABLE", str(e)[:500])
            b.attempts = attempts
            if bundle:
                b.status, b.lesson, b.rubric, b.hints = "ok", bundle["lesson"], bundle["rubric"], bundle["hints"]
                b.context = bundle.get("context") or []
                b.fail_reason, b.ready_at = None, time.time()
            else:
                b.status, b.fail_reason = "failed", reasons
            await _call(on_bundle, job, b)

        if not any(b.status == "ok" for b in job.bundles.values()):
            return await fail("E_NO_BUNDLES", "모든 개념의 레슨 생성에 실패했습니다.")
        job.finished_at = time.time()
        await stage("ready")
        return job
    except Exception as e:  # 예상 못 한 오류도 job을 멈춘 채로 두지 않는다
        return await fail("E_INTERNAL", f"{type(e).__name__}: {e}\n{traceback.format_exc()[-1500:]}")
