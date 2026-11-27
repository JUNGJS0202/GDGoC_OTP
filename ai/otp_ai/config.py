"""AI 모듈 설정. 모든 값은 환경 변수로 덮어쓸 수 있다 (ai/README.md "설정").

LLM 주소·키는 코드나 저장소에 쓰지 않는다. 환경 변수(또는 CI 시크릿)로만 넣는다.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


# 공급자 이름: local(OpenAI 호환 로컬 서버, 예전 이름 openai) | gpt(OpenAI) | claude(Anthropic) | fake
PROVIDERS = ("local", "gpt", "claude", "fake")
PROVIDER_LABEL = {"local": "로컬 LLM", "gpt": "GPT (OpenAI)", "claude": "Claude (Anthropic)", "fake": "가짜 LLM (테스트)"}


def normalize_provider(name: str | None) -> str:
    n = (name or "").strip().lower()
    return {"openai": "local", "openai_compat": "local", "anthropic": "claude"}.get(n, n)


_AI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # ai/


@dataclass
class Settings:
    # LLM 연결. 기본 공급자: local | gpt | claude | fake (예전 이름 openai = local).
    # 과제마다 다른 공급자를 쓰려면 run_job(provider=...) 또는 llm.use_provider(...) (ai/README.md "공급자")
    llm_provider: str = field(default_factory=lambda: normalize_provider(_env("OTP_LLM_PROVIDER", "local")))
    llm_base_url: str = field(default_factory=lambda: _env("OTP_LLM_BASE_URL", "http://127.0.0.1:8100/v1"))
    llm_api_key: str = field(default_factory=lambda: _env("OTP_LLM_API_KEY", "none"))
    llm_model: str = field(default_factory=lambda: _env("OTP_LLM_MODEL", "strata"))
    llm_timeout_s: float = field(default_factory=lambda: float(_env("OTP_LLM_TIMEOUT", "900")))
    llm_retries: int = field(default_factory=lambda: int(_env("OTP_LLM_RETRIES", "3")))
    llm_concurrency: int = field(default_factory=lambda: int(_env("OTP_LLM_CONCURRENCY", "1")))   # 로컬: GPU 하나라 1

    # GPT (OpenAI). 키는 환경 변수 OTP_GPT_API_KEY 또는 OPENAI_API_KEY
    gpt_api_key: str = field(default_factory=lambda: _env("OTP_GPT_API_KEY", _env("OPENAI_API_KEY", "")))
    gpt_base_url: str = field(default_factory=lambda: _env("OTP_GPT_BASE_URL", "https://api.openai.com/v1"))
    gpt_model: str = field(default_factory=lambda: _env("OTP_GPT_MODEL", "gpt-5.1"))
    gpt_concurrency: int = field(default_factory=lambda: int(_env("OTP_GPT_CONCURRENCY", "4")))

    # Claude (Anthropic). 키는 환경 변수 OTP_CLAUDE_API_KEY 또는 ANTHROPIC_API_KEY. anthropic 패키지 필요 (pip install -e ".[api]")
    claude_api_key: str = field(default_factory=lambda: _env("OTP_CLAUDE_API_KEY", _env("ANTHROPIC_API_KEY", "")))
    claude_model: str = field(default_factory=lambda: _env("OTP_CLAUDE_MODEL", "claude-opus-5-5"))
    claude_concurrency: int = field(default_factory=lambda: int(_env("OTP_CLAUDE_CONCURRENCY", "4")))
    claude_fallbacks: bool = field(default_factory=lambda: _env("OTP_CLAUDE_FALLBACKS", "1") == "1")

    # 파이프라인 실험 변수
    # 원문을 한 번에 넣을 수 있는 예산(호출당). 로컬(strata, 서버 문맥 196k)은 128k.
    # 외부 API도 크레딧을 충전한 뒤 128k로 올릴 예정(OTP_API_CONTEXT_TOKENS=131072). 그 전까지는 32k라 긴 원문은 나눠 추출한다.
    # 가짜 LLM은 32k(api 값)를 써서 결정적 스냅샷이 바뀌지 않게 한다 (generate.context_budget)
    context_tokens: int = field(default_factory=lambda: int(_env("OTP_CONTEXT_TOKENS", "131072")))
    api_context_tokens: int = field(default_factory=lambda: int(_env("OTP_API_CONTEXT_TOKENS", "32768")))
    # 입력 길이 제한 (예상 토큰 = 원문 글자 수 기준 추정). 넘으면 거부. 모든 공급자에 같게 (v2: 로컬 전환 없앰, ai/limits.py)
    max_input_tokens: int = field(default_factory=lambda: int(_env("OTP_MAX_INPUT_TOKENS", "120000")))
    json_mode: str = field(default_factory=lambda: _env("OTP_JSON_MODE", "direct"))          # direct | two_stage
    bundle_source: str = field(default_factory=lambda: _env("OTP_BUNDLE_SOURCE", "range"))   # full | range
    regen_scope: str = field(default_factory=lambda: _env("OTP_REGEN_SCOPE", "bundle"))      # bundle | component
    validation: str = field(default_factory=lambda: _env("OTP_VALIDATION", "normal"))        # lenient | normal | strict
    max_regen: int = field(default_factory=lambda: int(_env("OTP_MAX_REGEN", "2")))
    max_concepts: int = field(default_factory=lambda: int(_env("OTP_MAX_CONCEPTS", "30")))
    # 루브릭 근거로 인정할 줄: excerpt = 번들 생성 때 모델에게 보여 준 원문 전체 (기본)
    #                         concept = 예전 규칙 (개념 범위 · code_ref · 앞 마크다운 셀 · 쓰는 TODO 범위만)
    rubric_grounding: str = field(default_factory=lambda: _env("OTP_RUBRIC_GROUNDING", "excerpt"))
    # 미완성 과제 힌트 하나에 인라인 코드 문장이 이만큼 이상(대입·제어문 포함)이거나 호출만 이만큼+1개 이상이면 반려 (0이면 끔)
    hint_leak_limit: int = field(default_factory=lambda: int(_env("OTP_HINT_LEAK_LIMIT", "2")))

    # 생성 파라미터
    reasoning_gen: str = field(default_factory=lambda: _env("OTP_REASONING_GEN", "low"))
    reasoning_grade: str = field(default_factory=lambda: _env("OTP_REASONING_GRADE", "low"))
    max_tokens_extract: int = field(default_factory=lambda: int(_env("OTP_MAX_TOKENS_EXTRACT", "12000")))
    max_tokens_bundle: int = field(default_factory=lambda: int(_env("OTP_MAX_TOKENS_BUNDLE", "10000")))
    max_tokens_grade: int = field(default_factory=lambda: int(_env("OTP_MAX_TOKENS_GRADE", "6000")))
    max_tokens_chat: int = field(default_factory=lambda: int(_env("OTP_MAX_TOKENS_CHAT", "4000")))
    temp_gen: float = field(default_factory=lambda: float(_env("OTP_TEMP_GEN", "0.6")))
    temp_grade: float = field(default_factory=lambda: float(_env("OTP_TEMP_GRADE", "0.1")))

    # 입력 제한. ingest()가 검사하고, 백엔드는 요청 검증에 같은 값을 쓴다.
    max_py_bytes: int = 2 * 1024 * 1024
    max_ipynb_bytes: int = 20 * 1024 * 1024
    max_pdf_bytes: int = 20 * 1024 * 1024          # 3단계: PDF (텍스트 레이어)
    max_pdf_pages: int = 70                       # 넘으면 거부 (모든 공급자)
    max_image_bytes: int = 10 * 1024 * 1024        # 4단계: 이미지 파일
    max_data_bytes: int = 5 * 1024 * 1024          # v2-0-3: .csv .tsv .xlsx
    max_office_bytes: int = 20 * 1024 * 1024       # v2-0-3: .docx .pptx
    max_tokens_ocr: int = field(default_factory=lambda: int(_env("OTP_MAX_TOKENS_OCR", "4096")))
    # 4단계: 텍스트 PDF 속 큰 그림(스크린샷·도표)도 받아쓸지 (그림마다 LLM 호출 1번, 문서당 최대 20개)
    ocr_figures: bool = field(default_factory=lambda: _env("OTP_OCR_FIGURES", "1").lower() not in ("0", "false", "no"))
    # v2-1: 이미지 파일을 받아쓰기 전에 방향(0·90·180·270)을 판별해 바로 세울지 (사진마다 작은 호출 2~3번)
    ocr_orient: bool = field(default_factory=lambda: _env("OTP_OCR_ORIENT", "1").lower() not in ("0", "false", "no"))
    # v2-1: 스캔·사진 쪽마다 가운데 띠를 한 번 더 받아써서 지어낸 글·번역을 잡을지 (쪽마다 호출 1번, 걸리면 1번 더)
    ocr_xcheck: bool = field(default_factory=lambda: _env("OTP_OCR_XCHECK", "1").lower() not in ("0", "false", "no"))
    max_paste_chars: int = 300_000
    max_files: int = 200                      # v3-2: 5 → 200 (폴더 업로드 파일 수, 백엔드가 요청에서 검사). 크기 제한이 실제 기준
    max_instructions_chars: int = 20_000
    max_explain_chars: int = 2_000
    max_question_chars: int = 2_000
    max_code_check_chars: int = 20_000
    submit_hollow_retries: int = field(default_factory=lambda: int(_env("OTP_SUBMIT_HOLLOW_RETRIES", "1")))   # v3-0: 예시를 지운 뒤 빈 지적 → 다시 점검 횟수
    # v3-2 폴더·압축 입력 (archive.py). 압축 파일 한 개 50MB, 푼 합 200MB, 항목 5,000, 걸러 낸 뒤 파일 200, 압축률 100배
    archive_max_bytes: int = field(default_factory=lambda: int(_env("OTP_ARCHIVE_MAX_BYTES", str(50 * 1024 * 1024))))
    archive_max_total_bytes: int = field(default_factory=lambda: int(_env("OTP_ARCHIVE_MAX_TOTAL_BYTES", str(200 * 1024 * 1024))))
    archive_max_entries: int = field(default_factory=lambda: int(_env("OTP_ARCHIVE_MAX_ENTRIES", "5000")))
    archive_max_files: int = field(default_factory=lambda: int(_env("OTP_ARCHIVE_MAX_FILES", "200")))
    archive_max_ratio: float = field(default_factory=lambda: float(_env("OTP_ARCHIVE_MAX_RATIO", "100")))
    # v3-3 검색(RAG): 메인 bm25+symbol(+RRF), vector·rerank는 선택 (기본 없음 — CPU 서버에서 추가 설치 없이)
    retrieve: str = field(default_factory=lambda: _env("OTP_RETRIEVE", "bm25,symbol"))   # 켤 검색기: bm25,symbol,vector,rerank
    retrieve_min_tokens: int = field(default_factory=lambda: int(_env("OTP_RETRIEVE_MIN_TOKENS", "24000")))   # 이보다 큰 원문(또는 폴더)만 검색
    retrieve_budget_bundle: int = field(default_factory=lambda: int(_env("OTP_RETRIEVE_BUDGET_BUNDLE", "8000")))
    retrieve_budget_qa: int = field(default_factory=lambda: int(_env("OTP_RETRIEVE_BUDGET_QA", "6000")))
    retrieve_budget_check: int = field(default_factory=lambda: int(_env("OTP_RETRIEVE_BUDGET_CHECK", "6000")))
    retrieve_timeout: float = field(default_factory=lambda: float(_env("OTP_RETRIEVE_TIMEOUT", "30")))
    embed_provider: str = field(default_factory=lambda: _env("OTP_EMBED_PROVIDER", "none"))        # none | openai_compat
    embed_base_url: str = field(default_factory=lambda: _env("OTP_EMBED_BASE_URL", ""))
    embed_model: str = field(default_factory=lambda: _env("OTP_EMBED_MODEL", ""))
    embed_api_key: str = field(default_factory=lambda: _env("OTP_EMBED_API_KEY", ""))
    rerank_provider: str = field(default_factory=lambda: _env("OTP_RERANK_PROVIDER", "none"))      # none | openai_compat | llm
    rerank_base_url: str = field(default_factory=lambda: _env("OTP_RERANK_BASE_URL", ""))
    rerank_model: str = field(default_factory=lambda: _env("OTP_RERANK_MODEL", ""))
    rerank_api_key: str = field(default_factory=lambda: _env("OTP_RERANK_API_KEY", ""))
    max_input_tokens_rag: int = field(default_factory=lambda: int(_env("OTP_MAX_INPUT_TOKENS_RAG", "300000")))   # 검색을 켜면 받는 원문 상한
    file_list_min_docs: int = 6               # v3-2: 문서가 이만큼 이상이면 프롬프트에 파일 목록을 붙임 (5개 이하는 요청이 그대로)
    # v3-1 격리 실행 (Deno + Pyodide, ai/sandbox/setup.sh로 설치). 실행기가 없으면 검산 없이 지금처럼 동작
    sandbox_deno: str = field(default_factory=lambda: _env("OTP_SANDBOX_DENO", os.path.join(_AI_DIR, "sandbox", "bin", "deno")))
    sandbox_dir: str = field(default_factory=lambda: _env("OTP_SANDBOX_DIR", os.path.join(_AI_DIR, "sandbox")))
    sandbox_timeout_s: float = 5.0          # 사용자 코드 실행 시간 (Pyodide·패키지 로딩은 sandbox_boot_s)
    sandbox_boot_s: float = 15.0
    sandbox_memory_mb: int = 512
    sandbox_concurrency: int = 2
    # 검산(rubric.verify). 가짜 LLM에서는 기본으로 끔 (시험이 실행기를 띄우지 않게)
    verify_enabled: bool = field(default_factory=lambda: _env("OTP_VERIFY", "1") != "0")
    verify_with_fake: bool = field(default_factory=lambda: _env("OTP_VERIFY_FAKE", "0") == "1")

    def snapshot(self) -> dict:
        """실험 기록용 설정 스냅샷 (키·주소 제외: 결과 파일을 저장소에 올리기 때문)."""
        d = dict(self.__dict__)
        for k in ("llm_api_key", "llm_base_url", "gpt_api_key", "gpt_base_url", "claude_api_key", "embed_api_key", "rerank_api_key"):
            d.pop(k, None)
        return d


settings = Settings()

PASS_THRESHOLD = {"flow": 50, "explain": 65, "exam": 80}           # 학습 목표별 통과 점수
GOAL_LABEL = {"flow": "흐름만 이해", "explain": "설명할 수 있게", "exam": "시험 대비"}
SCOPE_LABEL = {"solve": "과제 해결에 필요한 것만", "full": "파일 전체"}
HINT_PENALTY = 10                                                  # 힌트 1회당 감점
CORE_SHARE = 0.9                                                   # 설명 점수에서 핵심(core) 묶음의 비중, 나머지는 디테일 묶음 (ai_patch 실험: 0.875~0.975가 최적)
