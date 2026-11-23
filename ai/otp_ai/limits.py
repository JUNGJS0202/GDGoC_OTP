"""입력 길이 제한: 페이지 수와 예상 토큰이 넘으면 거부한다. 모든 공급자에 같은 기준.

- PDF 쪽수 합 > settings.max_pdf_pages(70) 또는 예상 토큰 > settings.max_input_tokens(120k) → 거부 (E_TOO_LARGE)
- v1 마무리에 있던 "외부 API면 30쪽·30k토큰 넘으면 로컬로 전환"은 v2에서 없앰: 배포 때 로컬 모델이 빠지므로.
  대신 외부 API의 호출당 컨텍스트는 settings.api_context_tokens(지금 32k, 충전 후 128k)라 긴 원문은 나눠 추출한다.
쪽수는 받아쓰기 전에(긴 스캔본을 받아쓰지 않게), 토큰은 원문을 만든 뒤에 본다.
"""
from __future__ import annotations

import io
from pathlib import PurePath

from .config import settings
from .ingest.images import is_image_name
from .generate import estimate_tokens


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
        elif PurePath(name).suffix.lower() == ".pptx":   # v2-0-3: 슬라이드 한 장 = 한 쪽
            from .ingest.office import count_slides
            n += count_slides(raw)
    return n


def source_tokens(src) -> int:
    """LLM에 보낼 원문(줄 번호 포함)의 예상 토큰."""
    return estimate_tokens(src.numbered())


def check_limits(pages: int, tokens: int | None) -> str | None:
    """넘으면 거부 문구, 아니면 None."""
    if pages > settings.max_pdf_pages:
        return f"PDF가 너무 깁니다 ({pages}쪽 > {settings.max_pdf_pages}쪽)."
    cap = max_input_tokens()
    if tokens is not None and tokens > cap:
        return f"입력이 너무 깁니다 (약 {tokens:,}토큰 > {cap:,}토큰). 나눠서 올려 주세요."
    return None


def max_input_tokens() -> int:
    """v3-3: 검색(RAG)을 켜면 큰 원문도 받는다 (근거 줄 + 검색 조각만 보내므로). 끄면 예전 상한(120k)."""
    from .retrieve import enabled
    return max(settings.max_input_tokens, settings.max_input_tokens_rag) if enabled() else settings.max_input_tokens
