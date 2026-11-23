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
FIG_MIN_PT = 90            # 가로·세로가 모두 이보다 작으면 건너뜀 (아이콘·로고, pt = 1/72 인치)
FIG_MIN_SIDE = 30          # 짧은 변이 이보다 작으면 건너뜀 (선·띠 장식). 넓고 납작한 코드 스크린샷은 받음
FIG_MIN_AREA = 0.03        # 페이지 넓이의 3% 미만이면 건너뜀
MAX_FIGURES = 20           # 문서 하나에서 받아쓸 그림 수 상한 (비용·시간)


@dataclass
class PageImage:
    page: int              # 1부터
    png: bytes
    index: int = 0         # 같은 페이지의 그림 번호 (스캔 페이지는 0)
    width: int = 0
    height: int = 0
    dup_of: tuple[int, int] | None = None   # 앞에서 나온 같은 그림 (쪽, 번호) → 받아쓰지 않고 그쪽을 가리킴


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


def _ahash(png: bytes, n: int = 16) -> int:
    """평균 해시: n×n 흑백으로 줄여 평균보다 밝은 칸을 1로. 같은 그림을 다시 인코딩·크기 조정해도 거의 같다."""
    from PIL import Image
    im = Image.open(io.BytesIO(png)).convert("L").resize((n, n))
    px = list(im.getdata())
    avg = sum(px) / len(px)
    return sum(1 << i for i, v in enumerate(px) if v > avg)


DUP_HAMMING = 6     # 평균 해시 256비트 중 이만큼 이하로 다르면 같은 그림


def mark_duplicates(images: list[PageImage]) -> None:
    """같은 그림(바이트가 같거나 평균 해시가 아주 가까움)이 다시 나오면 dup_of에 처음 나온 그림을 적는다.
    슬라이드마다 반복되는 배경·로고·같은 스크린샷을 한 번만 받아쓰기 위해."""
    seen: list[tuple[bytes, int, float, PageImage]] = []
    import hashlib
    for im in images:
        if im.dup_of is not None:
            continue
        h = hashlib.sha1(im.png).digest()
        ah = _ahash(im.png)
        ratio = im.width / max(1, im.height)
        for h0, ah0, r0, first in seen:
            if h == h0 or (bin(ah ^ ah0).count("1") <= DUP_HAMMING and abs(ratio - r0) < 0.05):
                im.dup_of = (first.page, first.index)
                break
        else:
            seen.append((h, ah, ratio, im))


def image_file_pages(raw: bytes) -> list[PageImage]:
    """이미지 파일 → 페이지 하나 (GIF 등 여러 프레임이면 첫 프레임)."""
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(raw))
        im.load()
    except Exception as e:
        raise ValueError(f"이미지를 열 수 없습니다: {type(e).__name__}") from e
    from PIL import ImageOps
    try:   # v2-1: 휴대폰 사진은 EXIF 회전 태그(6·8 등)로 방향을 적는다. 무시하면 옆으로 누운 그림이 된다
        im = ImageOps.exif_transpose(im)
    except Exception:
        pass
    png, w, h = _to_png(im)
    return [PageImage(1, png, 0, w, h)]


# v2-1: 사진 방향 판별용 격자. 같은 조각을 네 방향(반시계 0·90·180·270도)으로 돌려 2×2로 붙인다.
# 실측(실제 촬영 59장): 모델에게 방향을 말로 물으면 바로 선 사진만 맞히고, 격자에서 '바로 선 칸'을 고르게 하면 대부분 맞힌다.
# 한 조각만 보면 수식이 많은 쪽의 0°/180°를 헷갈려서 세 군데(가운데 작게, 왼쪽 위, 오른쪽 아래)를 잘라 다수결한다.
ORIENT_ROTS = (0, 90, 180, 270)
ORIENT_CROPS = ((0.5, 0.5, 0.30), (0.3, 0.3, 0.35), (0.7, 0.7, 0.35))   # (가운데 x, 가운데 y, 짧은 변 대비 크기)
ORIENT_TILE = 512


def orientation_grid(png: bytes, crop: tuple[float, float, float]) -> bytes:
    """페이지 PNG의 한 조각을 네 방향으로 돌려 번호(1~4)를 붙인 격자 JPEG."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(io.BytesIO(png)).convert("RGB")
    cx, cy, frac = crop
    w, h = im.size
    s = max(1, int(min(w, h) * frac))
    x0 = min(max(0, int(cx * w - s / 2)), w - s)
    y0 = min(max(0, int(cy * h - s / 2)), h - s)
    t = ORIENT_TILE
    c = im.crop((x0, y0, x0 + s, y0 + s)).resize((t, t))
    g = Image.new("RGB", (t * 2 + 30, t * 2 + 30), "white")
    d = ImageDraw.Draw(g)
    try:
        font = ImageFont.load_default(size=36)
    except TypeError:   # 오래된 Pillow
        font = ImageFont.load_default()
    for i, r in enumerate(ORIENT_ROTS):
        x, y = (i % 2) * (t + 30), (i // 2) * (t + 30)
        g.paste(c.rotate(r), (x, y))
        d.rectangle((x, y, x + 50, y + 50), fill="black")
        d.text((x + 12, y + 4), str(i + 1), fill="white", font=font)
    buf = io.BytesIO()
    g.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def rotate_png(png: bytes, degrees: int) -> tuple[bytes, int, int]:
    """반시계 degrees도 돌린 PNG (0이면 그대로)."""
    from PIL import Image
    im = Image.open(io.BytesIO(png))
    if degrees % 360 == 0:
        return png, im.size[0], im.size[1]
    return _to_png(im.rotate(degrees, expand=True))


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
        mark_duplicates(out)   # 같은 쪽이 두 번 스캔된 경우
        return out
    finally:
        doc.close()


def pdf_figures(raw: bytes, max_figures: int = MAX_FIGURES, dpi: int = RENDER_DPI) -> list[PageImage]:
    """텍스트 PDF 속 큰 그림(스크린샷·도표) 영역을 잘라 낸다. 페이지를 그린 뒤 그림 상자만 자르므로
    그림 위에 겹친 글자·도형도 함께 담긴다."""
    import pdfplumber
    import pypdfium2 as pdfium
    boxes: list[tuple[int, tuple[float, float, float, float], float, float, tuple]] = []
    with pdfplumber.open(io.BytesIO(raw)) as pdf:
        for pno, page in enumerate(pdf.pages, 1):
            pw, ph = float(page.width), float(page.height)
            for im in page.images:
                x0, top, x1, bottom = (max(0.0, float(im["x0"])), max(0.0, float(im["top"])),
                                       min(pw, float(im["x1"])), min(ph, float(im["bottom"])))
                w, h = x1 - x0, bottom - top
                if (w < FIG_MIN_PT and h < FIG_MIN_PT) or min(w, h) < FIG_MIN_SIDE or w * h < FIG_MIN_AREA * pw * ph:
                    continue
                key = (im.get("name"), tuple(im.get("srcsize") or ()))   # 같은 그림 객체를 여러 번 놓은 것
                boxes.append((pno, (x0, top, x1, bottom), pw, ph, key))
    if not boxes:
        return []
    doc = pdfium.PdfDocument(raw)
    out: list[PageImage] = []
    try:
        rendered: dict[int, object] = {}
        per_page: dict[int, int] = {}
        first_of: dict[tuple, tuple[int, int]] = {}
        for pno, (x0, top, x1, bottom), pw, ph, key in boxes:
            if pno not in rendered:
                rendered[pno] = doc[pno - 1].render(scale=dpi / 72).to_pil()
            pil = rendered[pno]
            sx, sy = pil.size[0] / pw, pil.size[1] / ph
            crop = pil.crop((int(x0 * sx), int(top * sy), int(x1 * sx), int(bottom * sy)))
            per_page[pno] = per_page.get(pno, 0) + 1
            png, w, h = _to_png(crop)
            img = PageImage(pno, png, per_page[pno], w, h)
            if key[0] and key in first_of:   # 같은 그림 객체 → 그림 내용 비교 없이 중복
                img.dup_of = first_of[key]
            elif key[0]:
                first_of[key] = (pno, per_page[pno])
            out.append(img)
    finally:
        doc.close()
    mark_duplicates(out)
    # 상한은 서로 다른 그림 기준 (중복은 받아쓰지 않으므로 세지 않음)
    kept, uniq = [], 0
    for im in out:
        if im.dup_of is None:
            uniq += 1
            if uniq > max_figures:
                continue
        elif im.dup_of not in {(k.page, k.index) for k in kept}:
            continue
        kept.append(im)
    return kept


EMU_PER_PT = 12700


def _cap(out: list[PageImage], max_figures: int) -> list[PageImage]:
    """중복 표시 후 서로 다른 그림 max_figures개까지 (pdf_figures와 같은 규칙)."""
    mark_duplicates(out)
    kept, uniq = [], 0
    for im in out:
        if im.dup_of is None:
            uniq += 1
            if uniq > max_figures:
                continue
        elif im.dup_of not in {(k.page, k.index) for k in kept}:
            continue
        kept.append(im)
    return kept


def _blob_png(blob: bytes) -> tuple[bytes, int, int] | None:
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(blob))
        im.load()
    except Exception:   # EMF·WMF 같은 벡터 그림은 PIL이 못 엶 → 건너뜀
        return None
    return _to_png(im)


def docx_figures(raw: bytes, max_figures: int = MAX_FIGURES) -> list[PageImage]:
    """v2-0-3: Word 본문에 끼운 그림(inline). 문서 순서대로 page=1, index=1… 작은 그림(아이콘)은 건너뜀."""
    import docx
    d = docx.Document(io.BytesIO(raw))
    out: list[PageImage] = []
    for k, sh in enumerate(d.inline_shapes, 1):   # k = 본문 순서 (office.docx_lines의 그림 자리 번호와 같음)
        w, h = (sh.width or 0) / EMU_PER_PT, (sh.height or 0) / EMU_PER_PT
        if (w < FIG_MIN_PT and h < FIG_MIN_PT) or min(w, h) < FIG_MIN_SIDE:
            continue
        try:
            rid = sh._inline.graphic.graphicData.pic.blipFill.blip.embed
            blob = d.part.related_parts[rid].blob
        except Exception:
            continue
        got = _blob_png(blob)
        if got:
            out.append(PageImage(1, got[0], k, got[1], got[2]))
    return _cap(out, max_figures)


def pptx_figures(raw: bytes, max_figures: int = MAX_FIGURES) -> list[PageImage]:
    """v2-0-3: 슬라이드 속 그림. page=슬라이드 번호. 슬라이드 넓이의 3% 미만·작은 그림은 건너뜀(로고·아이콘)."""
    from pptx import Presentation
    prs = Presentation(io.BytesIO(raw))
    sw, shh = (prs.slide_width or 1) / EMU_PER_PT, (prs.slide_height or 1) / EMU_PER_PT
    out: list[PageImage] = []

    def pics(shapes):
        for sh in shapes:
            if sh.shape_type == 6 and hasattr(sh, "shapes"):
                yield from pics(sh.shapes)
            elif sh.shape_type == 13:   # PICTURE
                yield sh

    for no, slide in enumerate(prs.slides, 1):
        k = 0
        for sh in sorted(pics(slide.shapes), key=lambda s: ((s.top or 0) // 20000, s.left or 0)):
            w, h = (sh.width or 0) / EMU_PER_PT, (sh.height or 0) / EMU_PER_PT
            if (w < FIG_MIN_PT and h < FIG_MIN_PT) or min(w, h) < FIG_MIN_SIDE or w * h < FIG_MIN_AREA * sw * shh:
                continue
            got = _blob_png(sh.image.blob)
            if got:
                k += 1
                out.append(PageImage(no, got[0], k, got[1], got[2]))
    return _cap(out, max_figures)


def original_image(raw: bytes, name: str, page: int | None = None, fig: int | None = None) -> bytes | None:
    """v2-1: 원문 뷰어의 '원본 보기'. 받아쓴 글과 나란히 볼 원본 그림(PNG).
    - 이미지 파일: 그 그림 / PDF: page쪽 전체(fig 없을 때) 또는 그 쪽의 fig번째 그림 / docx: fig번째 그림 / pptx: page슬라이드의 fig번째 그림.
    슬라이드 전체 그림은 만들 수 없어(렌더러 없음) None."""
    ext = PurePath(name).suffix.lower()
    if ext in IMAGE_EXTS:
        return image_file_pages(raw)[0].png
    if ext == ".pdf":
        if fig:
            return next((f.png for f in pdf_figures(raw, max_figures=10_000) if (f.page, f.index) == (page, fig)), None)
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(raw)
        try:
            if not page or not 1 <= page <= len(doc):
                return None
            return _to_png(doc[page - 1].render(scale=RENDER_DPI / 72).to_pil())[0]
        finally:
            doc.close()
    if ext == ".docx" and fig:
        return next((f.png for f in docx_figures(raw, max_figures=10_000) if f.index == fig), None)
    if ext == ".pptx" and fig:
        return next((f.png for f in pptx_figures(raw, max_figures=10_000) if (f.page, f.index) == (page, fig)), None)
    return None



# ------------------------------------------------------------------ v2: 사진 여러 장 → PDF 한 개 (사용자 결정 2026-11-21)
PHOTO_PDF_TITLE = "OTP 사진 묶음"     # 이 제목의 PDF는 쪽마다 방향 판별을 한다 (휴대폰 사진이라 옆·거꾸로가 많음)
PHOTO_PDF_SIDE = 2000                 # 합칠 때 긴 변 (받아쓰기는 MAX_SIDE로 다시 줄임; 30장 ≈ 14MB로 PDF 20MB 제한 안)
PHOTO_PDF_DPI = 180                   # 150dpi로 그리면 긴 변 약 1667px → MAX_SIDE


def merge_photos(items: list[tuple[str | None, bytes, bool]]) -> list[tuple[str | None, bytes, bool]]:
    """올린 파일 중 이미지가 2장 이상이면 올린 순서대로 PDF 한 개("사진 N장.pdf")로 합쳐 첫 이미지 자리에 둔다.
    과제 하나의 파일 수 제한에서 사진 묶음은 한 개로 센다. EXIF 방향은 합치기 전에 적용한다.
    열 수 없는 이미지는 합치지 않고 그대로 둔다(뒤의 ingest가 원인 코드로 실패시킴)."""
    from PIL import Image, ImageOps
    idx = [i for i, (n, raw, _) in enumerate(items) if raw is not None and is_image_name(n)]
    if len(idx) < 2:
        return items
    pages, used = [], []
    for i in idx:
        try:
            im = Image.open(io.BytesIO(items[i][1]))
            im.load()
            im = ImageOps.exif_transpose(im).convert("RGB")
        except Exception:
            continue
        im.thumbnail((PHOTO_PDF_SIDE, PHOTO_PDF_SIDE))
        pages.append(im)
        used.append(i)
    if len(pages) < 2:
        return items
    buf = io.BytesIO()
    pages[0].save(buf, "PDF", save_all=True, append_images=pages[1:], resolution=PHOTO_PDF_DPI, quality=80,
                  title=PHOTO_PDF_TITLE)
    merged = (f"사진 {len(pages)}장.pdf", buf.getvalue(), False)
    out = []
    for i, it in enumerate(items):
        if i == used[0]:
            out.append(merged)
        elif i not in used:
            out.append(it)
    return out


def is_photo_pdf(raw: bytes) -> bool:
    try:
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(raw)
        try:
            return (doc.get_metadata_dict() or {}).get("Title") == PHOTO_PDF_TITLE
        finally:
            doc.close()
    except Exception:
        return False
