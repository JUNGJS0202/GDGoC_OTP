
"""[1] 업로드 파일 처리 — 파일 검증, 파싱, 청크 생성
실제 파일 분석은 AI 모듈의 ingest()를 사용
반환된 Source를 스키마에 맞게 검증하고 dict로 변환
"""

from dataclasses import asdict

from otp_ai import IngestError, ingest
from schemas.ai_backend import Source as SourceSchema


class FileProcessingError(ValueError):
    """파일 처리 실패 시 오류 코드와 메시지를 전달"""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def process_file(raw: bytes, filename: str | None, *, pasted: bool = False) -> dict:
    """업로드 파일 → Source(dict) /  실패 시 FileProcessingError."""

    if not isinstance(raw, bytes):
        raise TypeError("raw must be bytes")

    try:
        source = ingest(raw, filename, pasted=pasted)
    except IngestError as e:
        raise FileProcessingError(e.code, e.message) from e

    # AI 모듈의 Source를 검증하고 저장 가능한 형태로 변환
    validated = SourceSchema.model_validate(asdict(source))

    return validated.model_dump(mode="json")