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
- 보이는 언어 그대로 옮기세요. 일본어·영어·스페인어 같은 외국어를 한국어로 옮기거나, 한국어 제목을 외국어로 바꾸면 안 됩니다. 한 쪽에 여러 언어가 섞여 있으면 섞인 그대로 둡니다.
- 종이 뒷면이 비쳐 보이는 흐린 글자, 책 옆쪽에 걸친 다른 쪽의 잘린 글자는 옮기지 마세요.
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
    rotations: list[int] = field(default_factory=list)   # v2-1: 이미지 파일을 바로 세우려고 돌린 각도 (반시계, 페이지별)
    agreement: list[float | None] = field(default_factory=list)   # v2-1: 교차 확인 일치율 (페이지별, 확인 안 했으면 None)
    retried: int = 0                               # v2-1: 교차 확인에 걸려 다시 받아쓴 쪽 수
    suspect: list[int] = field(default_factory=list)   # v2-1: 다시 받아써도 일치율이 낮은 쪽 (1부터) → [확인 필요] 줄
    photo: bool = False                            # 사진 여러 장을 합친 PDF (merge_photos) → 쪽마다 방향 판별


async def transcribe_image(llm: LLM, png: bytes, *, figure: bool, job_id: str | None, label: str, hint: str = "") -> str:
    content = [{"type": "text", "text": (f"과제 문서 {label}의 그림입니다. 그림 속 글자를 옮기세요." if figure
                                         else f"과제 문서 {label}입니다. 이 페이지의 글자를 모두 옮겨 적으세요.") + (f" {hint}" if hint else "")},
               {"type": "image", "media_type": "image/png", "data": base64.b64encode(png).decode()}]
    res = await llm.chat([{"role": "system", "content": FIGURE_SYSTEM if figure else OCR_SYSTEM},
                          {"role": "user", "content": content}],
                         purpose="ocr_figure" if figure else "ocr", max_tokens=settings.max_tokens_ocr,
                         temperature=0.0, reasoning="none", priority=PRIORITY_GENERATE, job_id=job_id,
                         fake_meta={"figure": figure, "label": label})
    return res.content or ""


ORIENT_SYSTEM = ("You are shown one image made of four tiles numbered 1-4. Each tile is the same piece of a document, rotated "
                 "differently. Exactly one tile shows the text upright (lines run left to right, letters not sideways or upside down). "
                 "Answer with only that tile's number.")


# v2-1 교차 확인: 쪽 가운데 가로 띠(높이 40%)를 따로 받아써서 전체 받아쓰기와 글자 3-gram이 얼마나 겹치는지 본다.
# 실측(실제 촬영 21장): 제대로 옮긴 쪽 0.85~1.0, 흐린 사진에서 지어낸 쪽 0.48·0.56, 일본어 쪽을 한국어로 번역해 옮긴 쪽 0.0.
# 지어낸 글·번역은 두 번 똑같이 나오지 않아서 겹침이 낮다.
XCHECK_BAND = 0.4
XCHECK_MIN = 0.7
SUSPECT_LINE = ("[확인 필요] 사진이 흐리거나 작아서(또는 다른 언어로 옮겨져서) 이 쪽 받아쓰기가 원본과 다를 수 있습니다. "
                "'원본 보기'와 대조하고, 다르면 더 가까이·밝게 다시 찍어 올려 주세요.")
_SCRIPT_NAME = {"kana": "일본어", "hangul": "한국어", "han": "중국어(한자)", "latin": "로마자(영어·스페인어 등)"}


def _grams(t: str) -> set[str]:
    from .validate import latex_norm
    t = re.sub(r"\s+", "", latex_norm(t).replace("$", "")).lower()
    return {t[i:i + 3] for i in range(len(t) - 2)}


def agreement(part: str, full: str) -> float | None:
    """띠 받아쓰기의 글자 3-gram 중 전체 받아쓰기에도 있는 비율 (띠에 글자가 거의 없으면 None)."""
    a = _grams(part.replace(UNREADABLE, ""))
    if len(a) < 30:
        return None
    return round(len(a & _grams(full)) / len(a), 3)


def main_script(t: str) -> str | None:
    """가장 많은 글자 체계 (가나가 조금이라도 많으면 일본어: 일본어 글은 한자가 섞여 있다)."""
    c = {"hangul": 0, "kana": 0, "han": 0, "latin": 0}
    for ch in t:
        o = ord(ch)
        if 0xAC00 <= o <= 0xD7A3:
            c["hangul"] += 1
        elif 0x3040 <= o <= 0x30FF:
            c["kana"] += 1
        elif 0x4E00 <= o <= 0x9FFF:
            c["han"] += 1
        elif ch.isascii() and ch.isalpha():
            c["latin"] += 1
    n = sum(c.values())
    if n < 20:
        return None
    if c["kana"] >= 0.15 * n:
        return "kana"
    return max(c, key=c.get)


async def cross_check(llm: LLM, png: bytes, text: str, *, job_id: str | None, label: str) -> tuple[float | None, str]:
    """쪽 가운데 가로 띠를 따로 받아써서 전체 받아쓰기와의 일치율. → (일치율, 띠 받아쓰기)"""
    from PIL import Image
    import io
    im = Image.open(io.BytesIO(png))
    w, h = im.size
    band = im.crop((0, int(h * (1 - XCHECK_BAND) / 2), w, int(h * (1 + XCHECK_BAND) / 2)))
    part = await transcribe_image(llm, IM._to_png(band)[0], figure=False, job_id=job_id, label=f"{label}의 가운데 부분")
    return agreement(part, text), part


async def detect_rotation(llm: LLM, png: bytes, *, job_id: str | None = None) -> int | None:
    """v2-1: 사진이 바로 서려면 반시계로 몇 도 돌려야 하는지 (0·90·180·270). 세 조각 다수결, 둘이 같으면 셋째는 묻지 않음.
    셋이 다 다르거나 답을 못 받으면 None (돌리지 않음)."""
    votes: list[int] = []
    for crop in IM.ORIENT_CROPS:
        grid = IM.orientation_grid(png, crop)
        try:
            res = await llm.chat([{"role": "system", "content": ORIENT_SYSTEM},
                                  {"role": "user", "content": [
                                      {"type": "text", "text": "Which tile is upright?"},
                                      {"type": "image", "media_type": "image/jpeg", "data": base64.b64encode(grid).decode()}]}],
                                 purpose="ocr_orient", max_tokens=5, temperature=0.0, reasoning="none",
                                 priority=PRIORITY_GENERATE, job_id=job_id, fake_meta={"orient": True})
            m = re.search(r"[1-4]", res.content or "")
            if m:
                votes.append(IM.ORIENT_ROTS[int(m.group()) - 1])
        except Exception:
            pass
        for r in set(votes):
            if votes.count(r) >= 2:
                return r
    return None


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
                    doc.photo = IM.is_photo_pdf(raw)   # 사진 묶음 PDF: 쪽마다 방향 판별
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
            png = pg.png
            if (doc.kind == "image" or doc.photo) and settings.ocr_orient:   # v2-1: 휴대폰 사진은 옆으로·거꾸로 찍힌 것이 많음
                rot = await detect_rotation(llm, png, job_id=job_id)
                doc.rotations.append(rot or 0)
                if rot:
                    png = IM.rotate_png(png, rot)[0]
            ok = True
            try:
                text = await transcribe_image(llm, png, figure=doc.kind == "figures", job_id=job_id, label=label)
                doc.calls += 1
            except Exception:   # 한 페이지가 실패해도 나머지는 계속 (그 페이지·그림은 [판독 불가])
                text = UNREADABLE
                doc.failed += 1
                ok = False
            suspect = False
            if ok and doc.kind != "figures" and settings.ocr_xcheck:   # v2-1: 지어낸 글·번역해 옮긴 글 잡기
                try:
                    r, part = await cross_check(llm, png, text, job_id=job_id, label=label)
                    doc.calls += 1
                    if r is not None and r < XCHECK_MIN:
                        sp, st = main_script(part), main_script(text)
                        hint = (f"이 쪽 본문은 {_SCRIPT_NAME[sp]} 글입니다. 다른 언어로 옮기지 말고 보이는 글자 그대로 쓰세요."
                                if sp and st and sp != st else "읽을 수 없는 글자는 지어내지 말고 [판독 불가]로 쓰세요.")
                        text2 = await transcribe_image(llm, png, figure=False, job_id=job_id, label=label, hint=hint)
                        doc.calls += 1
                        doc.retried += 1
                        r2 = agreement(part, text2)
                        if r2 is not None and r2 > r:
                            text, r = text2, r2
                        suspect = r < XCHECK_MIN
                    doc.agreement.append(r)
                except Exception:
                    doc.agreement.append(None)
            lines = clean_transcript(text) or [UNREADABLE]
            if suspect:
                doc.suspect.append(k)
                lines = [SUSPECT_LINE] + lines
            if doc.kind == "figures":
                doc.figures.setdefault(pg.page, []).append((pg.index, lines))
            else:
                doc.pages.append(lines)
        out[name] = doc
    return out
