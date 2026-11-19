"""AI 모듈 설정. 모든 값은 환경 변수로 덮어쓸 수 있다 (ai/README.md "설정").

LLM 주소·키는 코드나 저장소에 쓰지 않는다. 환경 변수(또는 CI 시크릿)로만 넣는다.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass
class Settings:
    # LLM 연결
    llm_provider: str = field(default_factory=lambda: _env("OTP_LLM_PROVIDER", "openai"))   # openai | fake
    llm_base_url: str = field(default_factory=lambda: _env("OTP_LLM_BASE_URL", "http://127.0.0.1:8100/v1"))
    llm_api_key: str = field(default_factory=lambda: _env("OTP_LLM_API_KEY", "none"))
    llm_model: str = field(default_factory=lambda: _env("OTP_LLM_MODEL", "strata"))
    llm_timeout_s: float = field(default_factory=lambda: float(_env("OTP_LLM_TIMEOUT", "900")))
    llm_retries: int = field(default_factory=lambda: int(_env("OTP_LLM_RETRIES", "3")))

    # 파이프라인 실험 변수
    context_tokens: int = field(default_factory=lambda: int(_env("OTP_CONTEXT_TOKENS", "32768")))
    json_mode: str = field(default_factory=lambda: _env("OTP_JSON_MODE", "direct"))          # direct | two_stage
    bundle_source: str = field(default_factory=lambda: _env("OTP_BUNDLE_SOURCE", "range"))   # full | range
    regen_scope: str = field(default_factory=lambda: _env("OTP_REGEN_SCOPE", "bundle"))      # bundle | component
    validation: str = field(default_factory=lambda: _env("OTP_VALIDATION", "normal"))        # lenient | normal | strict
    max_regen: int = field(default_factory=lambda: int(_env("OTP_MAX_REGEN", "2")))
    max_concepts: int = field(default_factory=lambda: int(_env("OTP_MAX_CONCEPTS", "30")))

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
    max_paste_chars: int = 300_000
    max_instructions_chars: int = 20_000
    max_explain_chars: int = 2_000
    max_question_chars: int = 2_000
    max_code_check_chars: int = 20_000

    def snapshot(self) -> dict:
        """실험 기록용 설정 스냅샷 (키·주소 제외: 결과 파일을 저장소에 올리기 때문)."""
        d = dict(self.__dict__)
        d.pop("llm_api_key", None)
        d.pop("llm_base_url", None)
        return d


settings = Settings()

PASS_THRESHOLD = {"flow": 50, "explain": 70, "exam": 85}           # 학습 목표별 통과 점수
GOAL_LABEL = {"flow": "흐름만 이해", "explain": "설명할 수 있게", "exam": "시험 대비"}
SCOPE_LABEL = {"solve": "과제 해결에 필요한 것만", "full": "파일 전체"}
HINT_PENALTY = 10                                                  # 힌트 1회당 감점
