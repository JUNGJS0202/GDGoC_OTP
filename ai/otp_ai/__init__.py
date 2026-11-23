"""OTP AI 모듈 — 백엔드가 import하는 공개 함수.

    from otp_ai import LLM, run_job, grade, compute_score, ...

입출력 데이터 모양은 ai/README.md "데이터 규약"에 있다.
LLM 없이 개발하려면 환경 변수 OTP_LLM_PROVIDER=fake. 공급자는 local | gpt | claude | fake.
"""
from .config import GOAL_LABEL, HINT_PENALTY, PASS_THRESHOLD, PROVIDER_LABEL, PROVIDERS, SCOPE_LABEL, normalize_provider, settings
from .sandbox import available as sandbox_available, run_python
from .feedback import (APPEAL_REASONS, REGEN_REASONS, RETRY_FAILED, REVIEW_REASONS, appeal, regenerate_bundle,
                       review_answer)
from .generate import AttemptRecord, ExtractError, ExtractResult, extract_concepts, finalize_solve, generate_bundle
from .grading import (GradeError, ask, check_implementation, check_submission, compute_score, grade, make_feedback, make_followup, merge_rounds, next_hint,
                    passed, pick_followup_point, submit_feedback, syntax_check)
from .ingest.archive import expand_inputs
from .ingest.source import Chunk, Document, IngestError, Segment, Source, ingest, ingest_many
from .ingest.todos import TodoSite, find_questions, find_todos
from .llm import (PRIORITY_GENERATE, PRIORITY_INTERACTIVE, LLM, LLMError, LLMResult, active_provider, provider_configured,
                  provider_model, use_provider)
from .retrieve import RetrievalIndex, get_embedder, get_reranker, should_retrieve
from .runner import BundleState, JobResult, run_job

__all__ = [
    # 설정·상수
    "settings", "PASS_THRESHOLD", "GOAL_LABEL", "SCOPE_LABEL", "HINT_PENALTY",
    # LLM 클라이언트
    "LLM", "LLMError", "LLMResult", "PRIORITY_INTERACTIVE", "PRIORITY_GENERATE",
    # 공급자 (local | gpt | claude | fake)
    "PROVIDERS", "PROVIDER_LABEL", "normalize_provider", "use_provider", "active_provider", "provider_model",
    "provider_configured",
    # [1]~[3] 입력 처리
    "ingest", "ingest_many", "find_questions", "IngestError", "Source", "Document", "Segment", "Chunk", "find_todos", "TodoSite",
    # [4]~[7] 생성
    "extract_concepts", "finalize_solve", "generate_bundle", "ExtractResult", "ExtractError", "AttemptRecord",
    "run_job", "JobResult", "BundleState",
    # 학습 화면: 채점·추가 질문·힌트·질문·구현 점검
    "grade", "GradeError", "compute_score", "passed", "make_feedback", "pick_followup_point", "make_followup", "merge_rounds",
    "next_hint", "ask", "submit_feedback", "syntax_check", "check_implementation", "check_submission",
    # v3-0 학생 요청: 번들 다시 만들기 · 질문 답 다시 보기 · 채점·점검 이의 제기
    "regenerate_bundle", "review_answer", "appeal", "REGEN_REASONS", "RETRY_FAILED", "REVIEW_REASONS", "APPEAL_REASONS",
    # v3-1 격리 실행 (검산은 번들 생성·답안 점검 안에서 저절로)
    "run_python", "sandbox_available",
    # v3-2 폴더·압축 입력 (run_job·ingest_many가 저절로 부름 — 업로드 전에 미리 보고 싶을 때만)
    "expand_inputs",
    # v3-3 검색 (번들 생성·질문 답·점검 안에서 저절로. 색인을 따로 저장하려면 RetrievalIndex.to_bytes)
    "RetrievalIndex", "should_retrieve", "get_embedder", "get_reranker",
]
