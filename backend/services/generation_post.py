
"""[2] 생성 후처리 — AI가 반환한 JobResult 검증
스키마 검증과 개념·번들 연결 관계 확인 후 DB 저장 및 프론트 전달에 사용할 dict를 반환
"""

from dataclasses import asdict, is_dataclass
from typing import Any

from schemas.ai_backend import JobResult as JobResultSchema


def process_generation(job: Any) -> dict:
    """JobResult → 검증된 dict."""

    # 입력을 dict로 통일
    if is_dataclass(job) and not isinstance(job, type):
        payload = asdict(job)
    elif isinstance(job, dict):
        payload = job
    elif hasattr(job, "model_dump"):
        payload = job.model_dump()
    else:
        raise TypeError("job must be an AI JobResult, dict, or Pydantic model")

    result = JobResultSchema.model_validate(payload)

    concept_ids = {c.id for c in result.concepts}

    # 번들 키와 concept_id가 일치하는지 확인
    for key, bundle in result.bundles.items():
        if key != bundle.concept_id:
            raise ValueError("bundle map key and concept_id do not match")

        if key not in concept_ids:
            raise ValueError("bundle references an unknown concept")

    return result.model_dump(mode="json")