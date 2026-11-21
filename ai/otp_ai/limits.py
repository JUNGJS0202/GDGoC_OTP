"""입력 길이 제한 (v1 마무리): 페이지 수와 예상 토큰으로 거부하거나, 외부 API 대신 로컬 모델로만 처리한다.

- PDF 쪽수 합 > settings.max_pdf_pages(70) 또는 예상 토큰 > settings.max_input_tokens(120k) → 거부 (E_TOO_LARGE)
- 외부 API(gpt·claude)인데 쪽수 > api_max_pdf_pages(30) 또는 예상 토큰 > api_max_input_tokens(30k)
  → 로컬 모델로 바꿔서 처리 (긴 PDF는 API를 부르지 않음). 로컬이 없으면 거부.
쪽수는 받아쓰기 전에(스캔 PDF도 API로 보내지 않게), 토큰은 원문을 만든 뒤에 본다.
"""
from __future__ import annotations

import io
from pathlib import PurePath

from .config import settings
from .ingest.images import is_image_name
from .llm import provider_configured
from .generate import estimate_tokens

API_PROVIDERS = ("gpt", "claude")


def count_pages(items: list[tuple[str | None, bytes, bool]]) -> int:
    """올린 파일들의 쪽수 합 (PDF는 쪽수, 이미지는 1, 나머지 0). 깨진 PDF는 0 (뒤의 ingest가 원인 코드로 실패)."""
    n = 0
    for name, raw, _ in items:
        if not name or raw is None:
            continue
        if PurePath(name).suffix.lower() == ".pdf":
            try:
                import pypdfium2 as pdfium
                doc = pdfium.PdfDocument(io.BytesIO(raw))
                n += len(doc)
                doc.close()
            except Exception:
                pass
        elif is_image_name(name):
            n += 1
    return n


def source_tokens(src) -> int:
    """LLM에 보낼 원문(줄 번호 포함)의 예상 토큰."""
    return estimate_tokens(src.numbered())


def check_limits(pages: int, tokens: int | None, provider: str) -> tuple[str, str]:
    """→ ("ok" | "to_local" | "reject", 안내 문구)."""
    if pages > settings.max_pdf_pages:
        return "reject", f"PDF가 너무 깁니다 ({pages}쪽 > {settings.max_pdf_pages}쪽)."
    if tokens is not None and tokens > settings.max_input_tokens:
        return "reject", f"입력이 너무 깁니다 (약 {tokens:,}토큰 > {settings.max_input_tokens:,}토큰). 나눠서 올려 주세요."
    long_ = pages > settings.api_max_pdf_pages or (tokens is not None and tokens > settings.api_max_input_tokens)
    if provider in API_PROVIDERS and long_:
        what = f"{pages}쪽" if pages > settings.api_max_pdf_pages else f"약 {tokens:,}토큰"
        if provider_configured("local"):
            return "to_local", f"긴 입력({what})이라 외부 API로 보내지 않고 로컬 모델로 처리해요."
        return "reject", f"긴 입력({what})은 로컬 모델로만 처리하는데, 이 서버에 로컬 모델이 없습니다."
    return "ok", ""
