"""4단계: 받아쓰기(OCR)에 넘길 이미지 준비. LLM 호출은 ai/ocr.py가 한다.

- 이미지 파일(.png .jpg .jpeg .webp .bmp .gif): 한 장 = 한 페이지
- 텍스트 레이어가 없는 PDF(스캔본): 페이지를 그림으로 (pypdfium2, 150dpi)
- 텍스트 레이어가 있는 PDF 속 그림(스크린샷·도표): 그림 영역만 잘라서. 글자 레이어로는 못 읽는 내용(코드 스크린샷,
  패킷 캡처 화면 등)을 받아쓰기 위해. 작은 그림(아이콘·로고)은 건너뛴다.

모든 이미지는 긴 변 MAX_SIDE 이하의 PNG로 바꾼다 (모델 입력 토큰·호출 기록 크기를 줄이려고).
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import PurePath

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
MAX_SIDE = 1600
RENDER_DPI = 150
FIG_MIN_PT = 90            # 그림 영역의 가로·세로가 이보다 작으면 건너뜀 (pt = 1/72 인치)
FIG_MIN_AREA = 0.03        # 페이지 넓이의 3% 미만이면 건너뜀
MAX_FIGURES = 20           # 문서 하나에서 받아쓸 그림 수 상한 (비용·시간)


@dataclass
class PageImage:
    page: int              # 1부터
    png: bytes
    index: int = 0         # 같은 페이지의 그림 번호 (스캔 페이지는 0)
    width: int = 0
    height: int = 0


def is_image_name(name: str | None) -> bool:
    return bool(name) and PurePath(name).suffix.lower() in IMAGE_EXTS


def _to_png(im) -> tuple[bytes, int, int]:
    from PIL import Image
    if im.mode not in ("RGB", "L"):
        bg = Image.new("RGB", im.size, "white")
        bg.paste(im.convert("RGBA"), mask=im.convert("RGBA").split()[-1])
        im = bg
    w, h = im.size
    if max(w, h) > MAX_SIDE:
        s = MAX_SIDE / max(w, h)
        im = im.resize((max(1, round(w * s)), max(1, round(h * s))))
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue(), im.size[0], im.size[1]


def image_file_pages(raw: bytes) -> list[PageImage]:
    """이미지 파일 → 페이지 하나 (GIF 등 여러 프레임이면 첫 프레임)."""
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(raw))
        im.load()
    except Exception as e:
        raise ValueError(f"이미지를 열 수 없습니다: {type(e).__name__}") from e
    png, w, h = _to_png(im)
    return [PageImage(1, png, 0, w, h)]


def pdf_page_images(raw: bytes, max_pages: int, dpi: int = RENDER_DPI) -> list[PageImage]:
    """스캔 PDF의 페이지를 그림으로."""
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(raw)
    try:
        if len(doc) > max_pages:
            raise ValueError(f"PDF가 너무 깁니다 ({len(doc)}쪽 > {max_pages}쪽).")
        out = []
        for i in range(len(doc)):
            pil = doc[i].render(scale=dpi / 72).to_pil()
            png, w, h = _to_png(pil)
            out.append(PageImage(i + 1, png, 0, w, h))
        return out
    finally:
        doc.close()


def pdf_figures(raw: bytes, max_figures: int = MAX_FIGURES, dpi: int = RENDER_DPI) -> list[PageImage]:
    """텍스트 PDF 속 큰 그림(스크린샷·도표) 영역을 잘라 낸다. 페이지를 그린 뒤 그림 상자만 자르므로
    그림 위에 겹친 글자·도형도 함께 담긴다."""
    import pdfplumber
    import pypdfium2 as pdfium
    boxes: list[tuple[int, tuple[float, float, float, float], float, float]] = []
    with pdfplumber.open(io.BytesIO(raw)) as pdf:
        for pno, page in enumerate(pdf.pages, 1):
            pw, ph = float(page.width), float(page.height)
            for im in page.images:
                x0, top, x1, bottom = (max(0.0, float(im["x0"])), max(0.0, float(im["top"])),
                                       min(pw, float(im["x1"])), min(ph, float(im["bottom"])))
                w, h = x1 - x0, bottom - top
                if w < FIG_MIN_PT or h < FIG_MIN_PT or w * h < FIG_MIN_AREA * pw * ph:
                    continue
                boxes.append((pno, (x0, top, x1, bottom), pw, ph))
    boxes = boxes[:max_figures]
    if not boxes:
        return []
    doc = pdfium.PdfDocument(raw)
    out: list[PageImage] = []
    try:
        rendered: dict[int, object] = {}
        per_page: dict[int, int] = {}
        for pno, (x0, top, x1, bottom), pw, ph in boxes:
            if pno not in rendered:
                rendered[pno] = doc[pno - 1].render(scale=dpi / 72).to_pil()
            pil = rendered[pno]
            sx, sy = pil.size[0] / pw, pil.size[1] / ph
            crop = pil.crop((int(x0 * sx), int(top * sy), int(x1 * sx), int(bottom * sy)))
            per_page[pno] = per_page.get(pno, 0) + 1
            png, w, h = _to_png(crop)
            out.append(PageImage(pno, png, per_page[pno], w, h))
    finally:
        doc.close()
    return out
