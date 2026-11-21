"""A단계: 증명 + 외국어 유형 프로파일, 유출 규칙, 결정적 점검, 답안 점검. LLM 불필요 (가짜 LLM)."""
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai.checkers import measure, proof_shape, proof_steps, target_lang_check  # noqa: E402
from otp_ai.genres import genre_of, target_lang, text_lang  # noqa: E402
from otp_ai.validate import derivations, target_text_leak, validate_bundle  # noqa: E402
from otp_ai.ingest.source import ingest  # noqa: E402


class _Src:
    def __init__(self, *lines):
        self.lines = list(lines)


C1 = {"ranges": [[1, 1]]}


def _proof_concept(rng=(1, 1)):
    return {"id": "c1", "name": "합 공식", "summary": "s", "kind": "question", "role": "task", "ranges": [list(rng)], "genre": "proof"}


def test_profiles():
    assert genre_of({"genre": "proof", "kind": "question"}).rubric_cats == ("setup", "steps", "completeness", "conclusion")
    assert genre_of({"genre": "language", "kind": "question"}).checker == "target_lang"
    assert genre_of({"genre": "design", "kind": "question"}).name == "question"   # 프로파일 없는 유형은 아직 글 문제 (B: lab·data, C: reading·case 추가)


def test_target_lang():
    assert target_lang("다음 문장을 영어로 옮기시오.") == "en"
    assert target_lang("Write a 150-word essay about your habit.") == "en"
    assert target_lang("다음 문장을 한국어로 번역하시오. Although it failed, they tried again.") == "ko"
    assert target_lang("일본어로 자기소개를 쓰시오.") == "ja"
    assert target_lang("스페인어로 가족을 소개하시오.") == "es"
    assert text_lang("Mi familia es pequeña y tenemos un perro en la casa.") == "es"
    assert text_lang("私は学生です。") == "ja"


def test_proof_bundle_and_general_ratio():
    from otp_ai.fake import _proof_bundle
    c = _proof_concept((3, 3))
    prob = "모든 자연수 n에 대해 1 + 2 + … + n = n(n+1)/2 임을 수학적 귀납법으로 증명하시오."
    v = validate_bundle(_proof_bundle(c), c, 10, "normal", mode="task", problem=prob)
    assert v.ok, v.reasons
    assert [b["type"] for b in v.bundle["lesson"]["blocks"]][:4] == ["requirement", "tools", "strategy", "goals"]
    assert v.bundle["rubric"]["points"][2]["basis"] == "general"   # 일반 지식 3/4 (증명은 0.8까지)
    # 증명 블록이 없으면 반려
    b = _proof_bundle(c)
    b["lesson"]["blocks"] = [x for x in b["lesson"]["blocks"] if x["type"] != "goals"]
    v = validate_bundle(b, c, 10, "normal", mode="task", problem=prob)
    assert not v.ok and any("goals" in r for r in v.reasons)
    # 글 문제 범주(concept·caution)는 증명 범주로 옮긴다
    b = _proof_bundle(c)
    b["rubric"]["points"][0]["category"] = "concept"
    v = validate_bundle(b, c, 10, "normal", mode="task", problem=prob)
    assert v.ok and v.bundle["rubric"]["points"][0]["category"] == "setup"


def test_proof_steps_leak():
    prob = "모든 자연수 n에 대해 $\\sum_{k=1}^{n} k = \\frac{n(n+1)}{2}$ 임을 증명하시오. 1 ≤ i ≤ n"
    assert derivations(["$\\sum_{k=1}^{n} k = \\frac{n(n+1)}{2}$를 보여야 해요."], prob) == []   # 명제 자체
    assert derivations(["모든 $1 \\le i \\le n$에 대해 생각해요."], prob) == []                    # 범위 표시
    assert derivations(["$S_{k=1}$ 처럼 써요 $a = b$"], "") == []                                  # 아래첨자 속 = 은 셈하지 않음
    # A1 실측 오탐: 명제를 다시 쓴 것, 정렬 정의, 초기화, 기저 대입, 함의로 이은 명제
    p3 = "모든 자연수 n ≥ 4에 대해 2ⁿ ≥ n² 임을 수학적 귀납법으로 증명하시오."
    ok_texts = ["$\\forall n \\in \\mathbb{N},\\; n \\ge 4 \\implies 2^n \\ge n^2$", "$A[i] ≤ A[j] whenever i ≤ j.$",
                "$\\text{lo}=0, \\text{hi}=n-1$", "$A[0] \\le A[1] \\le \\cdots \\le A[i]$", "기저: $2^4 \\ge 4^2$ 확인",
                "가설 $2^k \\ge k^2$, 목표 $2^{k+1} \\ge (k+1)^2$", "$\\text{트리 } G=(V,E),\\; |V|=n \\;\\Longrightarrow |E|=n-1$"]
    assert derivations(ok_texts, p3) == []
    # 핵심 단계를 식 두 개로 나눠 준 것 (A1 p3에서 통과했던 유출)
    assert len(derivations(["$2^{k+1} = 2 \\cdot 2^k$로 쓰고 $2k^2 \\ge (k+1)^2$을 보이세요"], p3)) == 2
    leak = ["$S(k+1) = S(k) + (k+1) = \\frac{k(k+1)}{2} + (k+1)$", "그러면 2k^2 ≥ k^2 + 2k + 1 = (k+1)^2 이에요"]
    assert len(derivations(leak, prob)) == 2
    from otp_ai.fake import _proof_bundle
    c = _proof_concept((3, 3))
    b = _proof_bundle(c)
    b["hints"][2] = leak[0] + " 그리고 " + leak[1]
    v = validate_bundle(b, c, 10, "normal", mode="task", problem=prob)
    assert not v.ok and any("식 변형" in r for r in v.reasons)


def test_target_text_leak():
    tr = "다음 문장을 영어로 옮기시오. 나는 매일 아침 일곱 시에 일어난다."
    assert target_text_leak(["`get up`과 *every morning* 같은 짧은 구를 써요."], tr, "en") is None
    assert target_text_leak(["예: I get up at seven every morning and drink coffee."], tr, "en")
    essay = "Write a 150-word essay about your favorite place."
    assert target_text_leak(["예: I like the garden.", "연결어 however, in addition을 써요."], essay, "en") is None
    para = ["My favorite place is the quiet garden behind the main library on campus.",]
    assert target_text_leak(para, essay, "en")                                       # 12단어 이상 모범 문장
    assert target_text_leak(["다음 문장을 한국어로"], "다음 글을 한국어로 번역하시오.", "ko") is None   # 외→한은 검사하지 않음
    grammar = "괄호 안의 동사를 알맞은 형태로 바꾸어 쓰시오. (1) She (live) in Busan since 2019."
    assert target_text_leak(["시간 표현 'since', 'already', 'by next', 'last week', 'usually', 'soon', 'now'를 보세요."], grammar, "en") is None
    assert target_text_leak(["'I was wondering if it would be possible to get an extension'처럼 써요."],
                            "Write an email of about 120 words to your professor.", "en")   # A1 실측: 모범 문장


def test_proof_shape():
    s = _Src("다음을 수학적 귀납법으로 증명하시오.")
    full = "n=1일 때 성립한다. n=k일 때 성립한다고 가정하자. n=k+1일 때 ... 따라서 성립한다."
    assert all(d["ok"] for d in proof_shape(s, C1, full))
    no_base = "n=k일 때 성립한다고 가정하자. n=k+1일 때 ... 따라서 성립한다."
    assert {d["id"]: d["ok"] for d in proof_shape(s, C1, no_base)}["proof_base"] is False
    assert proof_shape(s, C1, "작은 n에서 확인했다. 따라서 성립한다.")[0]["id"] == "proof_method"
    s2 = _Src("√2 가 무리수임을 귀류법으로 증명하시오.")
    d = {x["id"]: x["ok"] for x in proof_shape(s2, C1, "√2가 유리수라고 가정하자. ... 서로소라는 가정에 모순이다. 따라서 무리수이다.")}
    assert d["proof_contra"] is True
    d = {x["id"]: x["ok"] for x in proof_shape(s2, C1, "√2가 유리수라고 가정하자. p, q가 짝수이다. 따라서 무리수이다.")}
    assert d["proof_contra"] is False
    s3 = _Src("n²이 짝수이면 n도 짝수임을 대우를 이용해 증명하시오.")
    assert {x["id"]: x["ok"] for x in proof_shape(s3, C1, "n이 짝수면 n² 짝수. 따라서 성립한다.")}["proof_contrapos"] is None
    assert proof_steps("한 줄. 두 번째 문장이다. 세 번째.") == ["한 줄.", "두 번째 문장이다.", "세 번째."]


def test_target_lang_check_and_measure():
    s = _Src("다음 문장을 영어로 옮기시오.")
    assert target_lang_check(s, C1, "I wake up at seven.")[0]["ok"] is True
    assert target_lang_check(s, C1, "나는 일곱 시에 일어난다.")[0]["ok"] is False
    es = _Src("스페인어로 가족을 소개하시오.")
    eng = "My family is small. There are four people in my family and we have a dog that is called Toto and it is cute."
    assert target_lang_check(es, C1, eng)[0]["ok"] is False                          # 다른 라틴 문자 언어
    assert target_lang_check(es, C1, "Mi familia es pequeña. Tengo un hermano.")[0]["ok"] is True
    ja = _Src("일본어로 자기소개를 쓰시오.")
    assert target_lang_check(ja, C1, "私は学生です。趣味はギターです。")[0]["ok"] is True
    assert measure("はじめまして。私はキムです。趣味はギターです。", "sentences") == 3


def test_check_submission_proof_and_language_fake():
    from otp_ai import grading as G
    from otp_ai.llm import LLM, use_provider
    src = ingest((ROOT / "samples" / "valset_proof" / "proofs.md").read_bytes(), "proofs.md")
    i = next(k for k, ln in enumerate(src.lines, 1) if ln == "## 문제 1")
    c = _proof_concept((i, i + 1))
    rub = {"task": "t", "points": [{"id": "p1", "text": "기저 사례를 확인한다", "lines": [i, i + 1], "category": "completeness"}]}
    with use_provider("fake"):
        r = asyncio.run(G.check_submission(LLM(None), src, c, rub, "n=k일 때 가정하면 k+1도 된다.", job_id="j"))
    assert r["checker"] == "proof" and r["verdict"] == "needs_work"
    assert r["steps"] and r["steps"][0]["n"] == 1 and r["steps"][0]["status"] == "gap"
    assert {d["id"]: d["ok"] for d in r["deterministic"]}["proof_base"] is False
    # 외국어: 목표 언어가 아니면 incomplete (LLM 판정과 상관없이)
    src = ingest((ROOT / "samples" / "valset_language" / "english.md").read_bytes(), "english.md")
    i = next(k for k, ln in enumerate(src.lines, 1) if ln == "## 문제 6")
    c = {"id": "c6", "name": "영작", "summary": "s", "kind": "question", "role": "task", "ranges": [[i, i + 2]], "genre": "language"}
    rub = {"task": "t", "points": [{"id": "p1", "text": "세 문장을 모두 옮긴다", "lines": [i, i + 2], "category": "requirement"}]}
    with use_provider("fake"):
        r = asyncio.run(G.check_submission(LLM(None), src, c, rub, "나는 매일 아침 일곱 시에 일어나서 커피를 마신다. 어제는 버스를 놓쳤다.", job_id="j"))
    assert r["verdict"] == "incomplete"
    with use_provider("fake"):
        r = asyncio.run(G.check_submission(LLM(None), src, c, rub, "I wake up.", job_id="j"))
    assert r["verdict"] == "needs_work" and r["issues"][0]["type"] == "logic"


def test_scrub_leaks_fix_words():
    from otp_ai.grading import scrub_leaks
    t = "'next to the pond'처럼 to가 필요해요."
    assert scrub_leaks(t, set(), "I sit next the pond.", "FB", fix_words=8) == t
    assert "[예시 생략]" in scrub_leaks(t, set(), "I sit next the pond.", "FB", fix_words=0)


def test_proof_steps_v3_and_redact():
    """A2 실측: 정의·표기(한쪽이 원자)는 유출이 아니고, 양쪽이 식인 변형만 센다. 마지막 시도에는 그 식을 지운다."""
    from otp_ai.fake import _proof_bundle
    from otp_ai.validate import REDACTED, redact_derivations
    p3 = "모든 자연수 n ≥ 4에 대해 2ⁿ ≥ n² 임을 수학적 귀납법으로 증명하시오."
    ok_texts = ["$n^2 = 2m$", "$e = \\{u, v\\}$", "$|E|=(k+1)-1$", "$|\\mathcal{P}(\\emptyset)| = 1 = 2^0$", "$a = bq + r$",
                "$\\det(AB) = \\det(A)\\det(B)$"]
    assert derivations(ok_texts, p3) == []
    assert derivations(["$p^2 = 2q^2$"], "") and derivations(["$n^3 - n = (n-1)n(n+1)$"], "")
    c = _proof_concept((3, 3))
    b = _proof_bundle(c)
    b["hints"][2] = "$2^{k+1} = 2 \\cdot 2^k$로 쓰고 $2k^2 \\ge (k+1)^2$을 보이세요"
    v = validate_bundle(b, c, 10, "normal", mode="task", problem=p3)
    assert not v.ok
    r = redact_derivations(v.bundle, p3)
    assert r["hints"][2].count(REDACTED) == 2
    assert validate_bundle(r, c, 10, "normal", mode="task", problem=p3).ok
