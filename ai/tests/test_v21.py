"""v2-1: 실제 사진 받아쓰기 — EXIF 방향, 방향 판별(격자 다수결), 교차 확인(지어낸 글·번역 잡기), 원문 뷰어용 정보.
실제 품질은 eval/ocr_gold.py (samples/real_ocr, git 제외)."""
import asyncio
import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("PIL")

from PIL import Image  # noqa: E402

from otp_ai import ocr  # noqa: E402
from otp_ai.ingest import images as IM  # noqa: E402
from otp_ai.ingest.source import ingest_many  # noqa: E402
from otp_ai.llm import LLM, LLMResult  # noqa: E402

VO = ROOT / "samples" / "valset_ocr"


def _jpeg(w: int, h: int, orientation: int | None = None) -> bytes:
    im = Image.new("RGB", (w, h), "white")
    buf = io.BytesIO()
    if orientation:
        ex = Image.Exif()
        ex[274] = orientation
        im.save(buf, "JPEG", exif=ex)
    else:
        im.save(buf, "JPEG")
    return buf.getvalue()


def test_exif_orientation_is_applied():
    """휴대폰 사진의 EXIF 회전 태그(6 = 시계 방향 90도)를 적용해 세운다."""
    pg = IM.image_file_pages(_jpeg(400, 300, 6))[0]
    assert (pg.width, pg.height) == (300, 400)
    pg = IM.image_file_pages(_jpeg(400, 300))[0]
    assert (pg.width, pg.height) == (400, 300)


def test_orientation_grid_and_rotate():
    png = IM.image_file_pages(_jpeg(800, 600))[0].png
    g = Image.open(io.BytesIO(IM.orientation_grid(png, IM.ORIENT_CROPS[0])))
    assert g.size == (IM.ORIENT_TILE * 2 + 30, IM.ORIENT_TILE * 2 + 30)
    out, w, h = IM.rotate_png(png, 90)
    assert (w, h) == (600, 800) and IM.rotate_png(png, 0)[0] == png


class Scripted(LLM):
    """purpose·라벨별로 정해 둔 답을 돌려주는 LLM."""

    def __init__(self, orient: list[str], full: list[str], band: str):
        super().__init__(None)
        self.orient, self.full, self.band, self.calls = list(orient), list(full), band, []

    async def chat(self, messages, *, purpose, **kw):
        self.calls.append(purpose)
        if purpose == "ocr_orient":
            out = self.orient.pop(0)
        else:
            text = messages[-1]["content"][0]["text"]
            out = self.band if "가운데 부분" in text else self.full.pop(0)
        return LLMResult(out, "", 1, 1, "stop", 0)


def _run(llm, name="p.jpg", raw=None):
    return asyncio.run(ocr.transcribe_inputs(llm, [(name, raw or _jpeg(800, 600), False)]))[name]


GOOD = "\n".join(f"Problem {i}. Find the limit of the sequence a_n = n/(n+{i}) as n goes to infinity." for i in range(1, 9))


def test_rotation_majority_vote():
    """세 조각 중 둘이 같은 방향이면 그 방향 (둘이 같으면 셋째는 묻지 않음), 셋이 다르면 돌리지 않음."""
    llm = Scripted(["3", "3"], [GOOD], GOOD)
    d = _run(llm)
    assert d.rotations == [180] and llm.calls.count("ocr_orient") == 2
    llm = Scripted(["1", "2", "4"], [GOOD], GOOD)
    d = _run(llm)
    assert d.rotations == [0] and llm.calls.count("ocr_orient") == 3
    llm = Scripted(["2", "모르겠어요", "2"], [GOOD], GOOD)
    assert _run(llm).rotations == [90]


def test_agreement_and_script():
    assert ocr.agreement(GOOD[100:400], GOOD) == 1.0
    assert ocr.agreement("짧음", GOOD) is None   # 띠에 글자가 거의 없으면 판단하지 않음
    assert ocr.agreement("日本の木造の家は30年ぐらいで建てかえられるのが普通です。勿論100年以上前の建物もたくさん保存されています。",
                         "일본의 목조 주택은 보통 30년 정도면 새로 지어집니다. 100년 이상 된 건물도 많이 남아 있습니다.") < 0.2
    assert ocr.main_script("日本の木造の家は30年ぐらいで建てかえられるのが普通です。") == "kana"
    assert ocr.main_script("일본의 목조 주택은 보통 30년 정도면 새로 지어집니다.") == "hangul"
    assert ocr.main_script("Find the limit of the sequence.") == "latin"


def test_cross_check_passes_good_page():
    llm = Scripted(["1", "1"], [GOOD], GOOD[150:500])
    d = _run(llm)
    assert d.suspect == [] and d.retried == 0 and d.agreement[0] >= ocr.XCHECK_MIN
    assert d.pages[0][0].startswith("Problem 1.")


JA = "日本の木造の家は30年ぐらいで建てかえられるのが普通です。勿論100年以上前の建物もたくさん保存されています。しかしそれらの建物はそれ自体に歴史的な価値があるものがほとんどです。"
KO = "일본의 목조 주택은 보통 30년 정도면 새로 지어집니다. 100년 이상 된 건물도 많이 남아 있습니다. 그러나 그 건물들은 대부분 역사적 가치가 있는 것들입니다."


def test_cross_check_retries_translated_page_with_language_hint():
    """일본어 쪽을 한국어로 번역해 옮기면 띠(일본어)와 겹치지 않음 → '일본어 글' 안내를 붙여 다시 받아쓰고 나은 쪽을 쓴다."""
    llm = Scripted(["1", "1"], [KO, JA], JA[10:60])
    d = _run(llm)
    assert d.retried == 1 and d.suspect == [] and d.pages[0] == [JA]
    assert d.agreement[0] >= ocr.XCHECK_MIN


def test_cross_check_marks_fabricated_page():
    """흐린 사진에서 지어낸 글: 다시 받아써도 띠와 겹치지 않으면 [확인 필요] 줄을 붙이고 쪽 번호를 남긴다."""
    fake1 = "\n".join(f"Concept {i}: Genomics uses microarrays to detect specific genes in a sample." for i in range(6))
    fake2 = "\n".join(f"Question {i}: Discuss the ethical implications of gene therapy for disorders." for i in range(6))
    band = "Recombinant plasmids are returned to host cells, each of which divides to form a clone of cells."
    llm = Scripted(["1", "1"], [fake1, fake2], band)
    d = _run(llm)
    assert d.retried == 1 and d.suspect == [1] and d.pages[0][0] == ocr.SUSPECT_LINE
    src = ingest_many([("p.jpg", _jpeg(800, 600), False)], ocr={"p.jpg": d})
    meta = src.meta["documents"][0]
    assert meta["ocr_suspect"] == [1] and meta["ocr_retried"] == 1 and meta["ocr_rotations"] == [0]
    assert ocr.SUSPECT_LINE in src.lines


def test_switches_off(monkeypatch):
    from otp_ai.config import settings
    monkeypatch.setattr(settings, "ocr_orient", False)
    monkeypatch.setattr(settings, "ocr_xcheck", False)
    llm = Scripted([], [GOOD], GOOD)
    d = _run(llm)
    assert llm.calls == ["ocr"] and d.rotations == [] and d.agreement == []


def test_merge_photos_into_one_pdf():
    """사진 여러 장은 올린 순서대로 PDF 한 개로 합쳐 파일 하나로 센다 (한 장이면 그대로)."""
    one = [("p.jpg", _jpeg(400, 300, 6), False)]
    assert IM.merge_photos(one) == one
    items = [("안내.md", b"# hw", False), ("a.jpg", _jpeg(400, 300, 6), False), ("b.png", IM.image_file_pages(_jpeg(300, 400))[0].png, False),
             ("code.py", b"x = 1", False), ("c.jpg", _jpeg(500, 500), False)]
    out = IM.merge_photos(items)
    assert [n for n, _, _ in out] == ["안내.md", "사진 3장.pdf", "code.py"]
    pdf = out[1][1]
    assert IM.is_photo_pdf(pdf) and not IM.is_photo_pdf(b"%PDF-1.4 broken")
    pages = IM.pdf_page_images(pdf, 70)
    assert len(pages) == 3 and pages[0].height > pages[0].width   # EXIF 회전 적용됨 (400×300 → 세로)


def test_photo_pdf_pages_get_orientation():
    pdf = IM.merge_photos([("a.jpg", _jpeg(400, 300), False), ("b.jpg", _jpeg(300, 500), False)])[0][1]   # 같은 쪽이면 한 번만 받아씀
    llm = Scripted(["2", "2", "1", "1"], [GOOD, GOOD], GOOD[100:400])
    d = asyncio.run(ocr.transcribe_inputs(llm, [("사진 2장.pdf", pdf, False)]))["사진 2장.pdf"]
    assert d.kind == "scan" and d.photo and d.rotations == [90, 0]
