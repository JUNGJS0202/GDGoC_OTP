"""4단계: 비전 모델로 받아쓰기. 스캔 PDF·이미지 파일은 페이지 전체, 텍스트 PDF 속 그림은 그림 영역만.

결과는 ingest_many(..., ocr=결과)로 넘기면 글 문서(페이지 머리줄 [p.N], 문제 분할)로 들어간다.
세 공급자(로컬 strata, GPT, Claude) 모두 이미지 입력을 받으므로 job에 고른 공급자 그대로 부른다.
"""
from __future__ import annotations

import base64
import re
from dataclasses import dataclass, field
from pathlib import PurePath
from typing import Awaitable, Callable

from .config import settings
from .ingest import images as IM
from .llm import LLM, PRIORITY_GENERATE
from . import prompts as P

OCR_SYSTEM = f"""당신은 문서 받아쓰기 도구입니다. 이미지에 보이는 글자를 **보이는 그대로** 옮겨 적습니다.
- 줄 단위로 옮기고, 원래 줄바꿈과 들여쓰기(특히 코드)를 지키세요. 문단 사이는 빈 줄 하나.
- 요약·설명·번역·교정을 하지 마세요. 틀린 글자나 문법도 원문대로 둡니다.
- 읽을 수 없는 부분은 [판독 불가]라고 쓰세요. 없는 내용을 지어내지 마세요.
- 표는 칸을 ' | '로 구분해 한 줄에 한 행씩 쓰세요. 수식은 보이는 대로(필요하면 LaTeX) 쓰세요.
- 머리말·꼬리말·쪽 번호도 보이면 옮기세요(정리는 프로그램이 합니다).
- 출력은 옮겨 적은 글만. 코드 펜스(```)나 "다음은 …입니다" 같은 말을 붙이지 마세요.
{P.INJECTION_RULE}"""

FIGURE_SYSTEM = f"""당신은 과제 문서 속 그림(스크린샷·도표·사진)을 글로 옮기는 도구입니다.
- 그림 속 글자(코드, 명령어, 터미널 출력, 패킷 목록, 표, 축 이름 등)를 줄 단위로 보이는 그대로 옮기세요. 들여쓰기를 지키세요.
- 글자가 거의 없는 그림이면, 무엇을 보여 주는지 한두 문장으로 "[그림 설명] …" 형식으로 쓰세요(한국어).
- 글자를 옮긴 뒤 그림의 구조가 중요하면(예: 화살표로 이어진 도표) 마지막 줄에 "[그림 설명] …"을 한 줄 덧붙여도 됩니다.
- 읽을 수 없는 부분은 [판독 불가]. 없는 내용을 지어내지 마세요. 코드 펜스(```)나 머리말 없이 옮긴 글만 출력하세요.
{P.INJECTION_RULE}"""

_FENCE = re.compile(r"^```[\w+-]*\s*$")
UNREADABLE = "[판독 불가]"
# 모델마다 다른 '못 읽음' 표기를 하나로
_UNREADABLE_VARIANTS = re.compile(r"[\[(（]\s*(?:판독\s*불가|판독\s*불능|읽을\s*수\s*없음|illegible|unreadable|unclear)\s*[\])）]", re.I)
_PREAMBLE = re.compile(r"^(다음은|아래는|Here is|Here's|The (image|text) (shows|reads))", re.I)


def clean_transcript(text: str) -> list[str]:
    """모델 출력 → 줄. 코드 펜스·인사말 줄을 빼고 앞뒤 빈 줄을 정리한다."""
    text = _UNREADABLE_VARIANTS.sub(UNREADABLE, text or "")
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").split("\n")]
    lines = [ln for ln in lines if not _FENCE.match(ln.strip())]
    if lines and _PREAMBLE.match(lines[0].strip()) and len(lines) > 1:
        lines = lines[1:]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    out: list[str] = []
    for ln in lines:   # 빈 줄이 여러 개 이어지면 하나로
        if ln.strip() or (out and out[-1].strip()):
            out.append(ln)
    return out


@dataclass
class OcrDoc:
    kind: str                                      # scan | image | figures
    pages: list[list[str]] = field(default_factory=list)          # scan·image: 페이지별 줄
    figures: dict[int, list[tuple[int, list[str]]]] = field(default_factory=dict)   # 쪽 → [(그림 번호, 줄)]
    calls: int = 0
    failed: int = 0
    duplicates: int = 0                            # 같은 그림·쪽이라 받아쓰지 않은 수


async def transcribe_image(llm: LLM, png: bytes, *, figure: bool, job_id: str | None, label: str) -> str:
    content = [{"type": "text", "text": (f"과제 문서 {label}의 그림입니다. 그림 속 글자를 옮기세요." if figure
                                         else f"과제 문서 {label}입니다. 이 페이지의 글자를 모두 옮겨 적으세요.")},
               {"type": "image", "media_type": "image/png", "data": base64.b64encode(png).decode()}]
    res = await llm.chat([{"role": "system", "content": FIGURE_SYSTEM if figure else OCR_SYSTEM},
                          {"role": "user", "content": content}],
                         purpose="ocr_figure" if figure else "ocr", max_tokens=settings.max_tokens_ocr,
                         temperature=0.0, reasoning="none", priority=PRIORITY_GENERATE, job_id=job_id,
                         fake_meta={"figure": figure, "label": label})
    return res.content or ""


async def transcribe_inputs(llm: LLM, items: list[tuple[str | None, bytes, bool]], *, job_id: str | None = None,
                            figures: bool | None = None,
                            on_progress: Callable[[str], Awaitable[None]] | None = None) -> dict[str, OcrDoc]:
    """올린 파일 중 받아쓰기가 필요한 것만 받아쓴다 → {파일 이름: OcrDoc}.
    - 이미지 파일, 텍스트 레이어 없는 PDF: 페이지 전체
    - 텍스트 PDF·docx·pptx: settings.ocr_figures가 켜져 있으면 큰 그림만 (최대 MAX_FIGURES개)
    준비 단계의 오류(깨진 파일 등)는 여기서 무시하고, 뒤의 ingest가 원인 코드로 실패시킨다."""
    from .ingest.pdf import PdfError, pdf_lines
    use_figs = settings.ocr_figures if figures is None else figures
    out: dict[str, OcrDoc] = {}
    for name, raw, _ in items:
        if raw is None or not name:
            continue
        ext = PurePath(name).suffix.lower()
        try:
            if IM.is_image_name(name):
                doc, pages = OcrDoc("image"), IM.image_file_pages(raw)
            elif ext == ".pdf":
                try:
                    pdf_lines(raw, settings.max_pdf_pages)
                    if not use_figs:
                        continue
                    doc, pages = OcrDoc("figures"), IM.pdf_figures(raw)
                except PdfError as e:
                    if e.code != "E_PDF_NO_TEXT":
                        continue
                    doc, pages = OcrDoc("scan"), IM.pdf_page_images(raw, settings.max_pdf_pages)
            elif ext in (".docx", ".pptx"):   # v2-0-3: 오피스 문서 속 그림 (글은 office.py가 직접 읽음)
                if not use_figs:
                    continue
                doc, pages = OcrDoc("figures"), (IM.docx_figures(raw) if ext == ".docx" else IM.pptx_figures(raw))
            else:
                continue
        except Exception:   # 깨진 파일 등: 여기서는 건너뛰고 뒤의 ingest가 원인 코드로 실패시킨다
            continue
        if not pages:
            continue
        for k, pg in enumerate(pages, 1):
            if pg.dup_of is not None:   # 앞에서 나온 같은 그림·쪽: 다시 받아쓰지 않음
                ref = [f"(p.{pg.dup_of[0]}-{pg.dup_of[1]} 그림과 같은 그림)" if doc.kind == "figures"
                       else f"(p.{pg.dup_of[0]}과 같은 쪽)"]
                if doc.kind == "figures":
                    doc.figures.setdefault(pg.page, []).append((pg.index, ref))
                else:
                    doc.pages.append(ref)
                doc.duplicates += 1
                continue
            if on_progress:
                await on_progress(f"{name} {'그림' if doc.kind == 'figures' else '페이지'} {k}/{len(pages)} 받아쓰는 중")
            label = (f"슬라이드 {pg.page} 그림 {pg.index}" if ext == ".pptx" else f"그림 {pg.index}" if ext == ".docx"
                     else f"{pg.page}쪽" + (f" 그림 {pg.index}" if doc.kind == "figures" else ""))
            try:
                text = await transcribe_image(llm, pg.png, figure=doc.kind == "figures", job_id=job_id, label=label)
                doc.calls += 1
            except Exception:   # 한 페이지가 실패해도 나머지는 계속 (그 페이지·그림은 [판독 불가])
                text = UNREADABLE
                doc.failed += 1
            lines = clean_transcript(text) or [UNREADABLE]
            if doc.kind == "figures":
                doc.figures.setdefault(pg.page, []).append((pg.index, lines))
            else:
                doc.pages.append(lines)
        out[name] = doc
    return out
