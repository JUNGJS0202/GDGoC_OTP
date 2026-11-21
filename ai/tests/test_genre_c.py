"""C단계: 읽기(요약·비평)와 사례 분석 — 프로파일, 원문 대조(grounding), 사례 사실(case_facts), 조문 번호 규칙."""
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai.checkers import case_facts, grounding  # noqa: E402
from otp_ai.genres import genre_of  # noqa: E402
from otp_ai.validate import law_cites  # noqa: E402
from otp_ai.ingest.source import ingest_many  # noqa: E402

ARTICLE = ("# 주 4.5일제 해설\n\n보스턴대 연구팀이 6개국 약 140개 기업 2,800여 명을 대상으로 6개월간 주 4일제를 실험했다. "
           "참여 기업의 90% 이상이 제도를 유지하기로 했다.\n반대 측은 한국의 노동생산성이 OECD 평균의 77.4%에 그친다며 비용 증가를 우려한다.\n\n"
           "## 문항 1\n위 글을 300자 안팎으로 요약하시오.\n")
CASE = ("# 사례: 김 교사의 지도\n\n중학교 2학년 박○○ 학생이 수업 중 휴대전화로 친구를 촬영해 단체 채팅방에 올렸다. 김 교사는 휴대전화를 압수하고 "
        "복도에 20분간 서 있게 했다. 학부모는 이를 체벌이라며 민원을 냈다.\n\n## 문항 1\n김 교사의 조치가 정당한지 판단하시오.\n")


def _src(t, name="a.md"):
    return ingest_many([(name, t.encode(), False)])


def test_profiles():
    r, c = genre_of({"genre": "reading"}), genre_of({"genre": "case"})
    assert r.rubric_cats == ("claim", "evidence", "accuracy", "evaluation") and r.checker == "grounding"
    assert c.rubric_cats == ("issue", "rule", "application", "conclusion") and "law_cite" in c.leak_rules


def test_grounding_numbers_quotes():
    src = _src(ARTICLE)
    ok = {d["id"]: d["ok"] for d in grounding(src, {}, "연구팀은 6개국 140개 기업을 6개월간 실험했고 90% 이상이 제도를 유지했다.")}
    assert ok["grounding_numbers"] is True
    bad = {d["id"]: d["ok"] for d in grounding(src, {}, "참여 기업의 95%가 유지했고 노동생산성은 OECD 평균의 70%다.")}
    assert bad["grounding_numbers"] is False
    q = {d["id"]: d["ok"] for d in grounding(src, {}, "글은 \"모든 기업이 생산성이 두 배로 늘었다\"고 한다.")}
    assert q["grounding_quotes"] is False


def test_case_facts():
    src = _src(CASE)
    rich = "박○○ 학생이 휴대전화로 친구를 촬영해 단체 채팅방에 올린 것은 사생활 침해이고, 복도에 20분 서 있게 한 것은 신체적 고통이 크지 않아 비례 원칙에 맞는다."
    assert case_facts(src, {}, rich)[0]["ok"] is True
    assert case_facts(src, {}, "체벌은 어떤 경우에도 나쁘다. 교사는 학생을 존중해야 한다.")[0]["ok"] is None


def test_law_cites():
    assert law_cites(["유엔 헌장 제27조에 따르면", "형법 제9조가 적용돼요"], "유엔 헌장 제 27조는 표결권을 다룬다") == ["제9조"]
    assert law_cites(["비례 원칙을 적용해요"], "") == []


def test_bundles_and_check():
    from otp_ai.generate import generate_bundle
    from otp_ai.grading import check_submission
    from otp_ai.llm import LLM, use_provider
    for text, genre in ((ARTICLE, "reading"), (CASE, "case")):
        src = _src(text)
        i = next(k for k, ln in enumerate(src.lines, 1) if ln == "## 문항 1")
        c = {"id": "c1", "name": "문항", "summary": "s", "kind": "question", "role": "task", "ranges": [[i, i + 1]],
             "genre": genre, "needs": [], "used_by": []}
        with use_provider("fake"):
            b, reasons, _ = asyncio.run(generate_bundle(LLM(None), src, c, [c], "explain", None, [], "t"))
            assert b is not None, reasons
            assert {p["category"] for p in b["rubric"]["points"]} == set(genre_of(c).rubric_cats)
            r = asyncio.run(check_submission(LLM(None), src, c, b["rubric"], "참여 기업의 95%가 제도를 유지했다는 내용이다. 이 글은 주 4일제를 다룬다.",
                                             job_id="t"))
        if genre == "reading":
            assert any(d["id"] == "grounding_numbers" and d["ok"] is False for d in r["deterministic"]) and r["verdict"] != "looks_correct"
