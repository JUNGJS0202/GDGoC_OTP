"""D단계: 설계(DDL 구조·논리식 검산)와 기획서·발표(지침 항목 대조) — 프로파일과 결정적 점검 (LLM 불필요)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai.checkers import design_check, grounding, outline, proposal_items  # noqa: E402
from otp_ai.design import check_expressions, ddl_problems, parse_ddl, spec_functions  # noqa: E402
from otp_ai.genres import genre_of  # noqa: E402
from otp_ai.ingest.source import ingest_many  # noqa: E402

DDL_OK = """CREATE TABLE member (member_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL);
CREATE TABLE book (isbn CHAR(13) PRIMARY KEY, title VARCHAR(200));
CREATE TABLE loan (member_id INT REFERENCES member(member_id), isbn CHAR(13), loaned_at DATE,
  PRIMARY KEY (member_id, isbn, loaned_at), FOREIGN KEY (isbn) REFERENCES book(isbn));"""


def _src(t, name="a.md"):
    return ingest_many([(name, t.encode(), False)])


def _concept(src, find):
    i = next(n for n, ln in enumerate(src.lines, 1) if find in ln)
    return {"ranges": [[i, min(len(src.lines), i + 1)]]}


def test_profiles():
    d, p = genre_of({"genre": "design"}), genre_of({"genre": "proposal"})
    assert d.rubric_cats == ("requirement", "structure", "constraint", "rationale") and d.checker == "design_check"
    assert "full_schema" in d.leak_rules
    assert p.rubric_cats == ("coverage", "evidence", "feasibility", "clarity") and p.checker == "outline"


def test_ddl_parse_and_problems():
    t = parse_ddl(DDL_OK)
    assert set(t) == {"member", "book", "loan"} and t["loan"].pk and len(t["loan"].fks) == 2
    assert ddl_problems(t) == []
    bad = parse_ddl(DDL_OK.replace("REFERENCES book(isbn)", "REFERENCES books(isbn)")
                    .replace("member_id INT PRIMARY KEY", "member_id INT"))
    ids = [i for i, _ in ddl_problems(bad)]
    assert "ddl_fk" in ids and "ddl_pk" in ids


def test_spec_and_expression_check():
    prob = r"(a) $f(W,X,Y,Z) = \Sigma m(0,2,8,9) + \Sigma d(1,3)$ (b) g(A,B) = ∏M(0)"
    sp = spec_functions(prob)
    assert [(s.name, s.on, s.dc) for s in sp] == [("f", {0, 2, 8, 9}, {1, 3}), ("g", {1, 2, 3}, set())]
    # 무관 조건을 쓴 최소형도, 쓰지 않은 형태도 명세와 같으면 맞음. 같은 줄에 f와 g가 같이 있어도 둘 다 읽음
    assert check_expressions(prob, "f = W'X' + X'Y' 이고 g = A + B 이다.") == [(True, "f의 식이 명세와 같아요"), (True, "g의 식이 명세와 같아요")]
    assert check_expressions(prob, "처음엔 f = W'X'Z' + WX'Y' 로 잡았다가 다시 묶어 f = W'X' 로 정리했다.")[0][0] is False


def test_design_check_items():
    src = _src("# DB 과제\n\n## 문항 1\n도서관 대출 스키마를 설계하시오.\n")
    c = _concept(src, "## 문항 1")
    r = {d["id"]: d["ok"] for d in design_check(src, c, DDL_OK)}
    assert r == {"ddl_parse": True, "ddl_pk": True, "ddl_fk": True}
    r = {d["id"]: d["ok"] for d in design_check(src, c, DDL_OK.replace("book(isbn))", "books(isbn))"))}
    assert r["ddl_fk"] is False
    assert design_check(src, c, "엔터티는 회원, 책, 대출이다.") == []   # DDL·식이 없으면 결정적 점검 없음 (LLM만)


def test_proposal_items_and_outline():
    guide = "# 발표\n\n## 문항 1\n슬라이드 개요를 쓰시오. 포함할 항목: 문제 제기, 현황 근거, 정책 제안, 결론. 슬라이드마다 제목을 쓰시오.\n"
    assert proposal_items(guide) == ["문제 제기", "현황 근거", "정책 제안", "결론"]
    assert proposal_items("기획서를 쓰시오.")[0] == "문제 정의"   # 지침이 없으면 기본 틀
    src = _src(guide)
    c = _concept(src, "## 문항 1")
    full = "슬라이드 1. 문제 제기\n내용\n슬라이드 2. 현황 근거\n내용\n슬라이드 3. 정책 제안\n내용\n슬라이드 4. 결론\n내용"
    assert outline(src, c, full)[0]["ok"] is True
    miss = outline(src, c, full.replace("슬라이드 3. 정책 제안", "슬라이드 3. 다음 장"))[0]
    assert miss["ok"] is False and "정책 제안" in miss["text"]


def test_grounding_cross_language_skips_overlap_warning():
    """영어 논문을 한국어로 요약하면 글자 겹침 경고(grounding_sentences)는 띄우지 않는다. 수치·인용 대조는 그대로."""
    paper = ("# Paper\n\nWe propose a new model based solely on attention mechanisms. Our model achieves 28.4 BLEU on the "
             "English-to-German translation task, improving over the existing best results by over 2 BLEU.\n" * 3)
    src = ingest_many([("task.md", "## 문항 1\n논문을 요약하시오.\n".encode(), False), ("paper.md", paper.encode(), False)])
    ans = ("이 논문은 attention만으로 된 새 모델을 제안한다. 영어-독일어 번역에서 28.4 BLEU를 얻어 기존 최고 결과를 앞섰다. "
           "저자들은 이 구조가 병렬화에 유리하다고 설명한다. 실험은 번역 과제를 중심으로 이루어졌다.")
    r = {d["id"]: d["ok"] for d in grounding(src, {}, ans)}
    assert r["grounding_numbers"] is True and "grounding_sentences" not in r
    r = {d["id"]: d["ok"] for d in grounding(src, {}, ans.replace("28.4", "32.4") + ' 저자들은 "attention is all that matters"라고 썼다.')}
    assert r["grounding_numbers"] is False and r["grounding_quotes"] is False


def test_design_rationale_category_optional():
    """교재 연습문제처럼 이유를 묻지 않는 설계 문제: rationale 포인트가 없어도 루브릭 통과 (D2 실측: lg1 반려)."""
    assert genre_of({"genre": "design"}).optional_cats == ("rationale",)
    assert genre_of({"genre": "proposal"}).optional_cats == ()


COUNTER = ("## 문항 2\nDesign a three flip-flop counter (state bits Q2 Q1 Q0) that counts in the following sequence: 000, 010, 111, 100, 110, "
           "011, 001, and repeat. Give the next-state equations N2, N1, N0 and verify that your implementation is self-starting.\n")


def test_counter_sequence_and_self_start():
    from otp_ai.design import check_sequence, sequence_spec
    sp = sequence_spec(COUNTER)
    assert sp.state == ["Q2", "Q1", "Q0"] and sp.seq[:3] == ["000", "010", "111"] and sp.self_start
    eqs = "N2 = Q2Q1' + Q2Q0 + Q2'Q1Q0', N1 = Q0', N0 = Q1Q0' + Q2'Q1이다. 101을 넣으면 N2 = 1, N1 = 0, N0 = 0이 되어 100으로 간다."
    assert [(i, ok) for i, ok, _ in check_sequence(COUNTER, eqs)] == [("logic_seq", True), ("logic_selfstart", True)]   # 상수 검산 줄은 식으로 안 봄
    bad = check_sequence(COUNTER, eqs.replace("N1 = Q0'", "N1 = Q0"))
    assert bad[0][:2] == ("logic_seq", False) and len(bad) == 1
    # 무관 조건 101을 1로 잘못 묶으면 순서는 맞지만 101 → 101에 갇힘
    stuck = check_sequence(COUNTER, "N2 = Q2Q1' + Q2Q0 + Q2'Q1Q0', N1 = Q0', N0 = Q1Q0' + Q2'Q1 + Q2Q1'Q0")
    assert [(i, ok) for i, ok, _ in stuck] == [("logic_seq", True), ("logic_selfstart", False)] and "101" in stuck[1][2]
    src = ingest_many([("a.md", COUNTER.encode(), False)])
    r = {d["id"]: d["ok"] for d in design_check(src, {"ranges": [[1, len(src.lines)]]}, eqs)}
    assert r == {"logic_seq": True, "logic_selfstart": True}


def test_required_reset_and_self_start_mentions():
    """문제가 요구한 리셋 상태·자가 시작 확인이 답에 아예 없으면 결정적으로 표시 (D4 실측: LLM이 가끔 통과). 식이 자가 시작하는지는 알려 주지 않음."""
    fsm = "## 문항 1\nRedesign the parity checker FSM. Show your state diagram, including the reset state, and use a D flip-flop.\n"
    s1 = ingest_many([("a.md", fsm.encode(), False)])
    c1 = {"ranges": [[1, len(s1.lines)]]}
    assert {d["id"]: d["ok"] for d in design_check(s1, c1, "EVEN에서 시작하고 리셋하면 EVEN이다. D = Q ⊕ X")}["fsm_reset"] is True
    assert {d["id"]: d["ok"] for d in design_check(s1, c1, "상태 EVEN, ODD. D = Q ⊕ X")}["fsm_reset"] is False
    s2 = ingest_many([("a.md", COUNTER.encode(), False)])
    c2 = {"ranges": [[1, len(s2.lines)]]}
    r = design_check(s2, c2, "N2 = Q2Q1' + Q2Q0 + Q2'Q1Q0', N1 = Q0', N0 = Q1Q0' + Q2'Q1이다.")
    ss = [d for d in r if d["id"] == "logic_selfstart"]
    assert len(ss) == 1 and ss[0]["ok"] is False and "안 보여요" in ss[0]["text"]


def test_self_start_analyze_mode_compares_student_claim():
    """'자가 시작인지 판단하라'(whether or not, worry about)는 문제: 학생 결론이 학생 식의 실제 동작과 맞는지만 본다 (v2 최종 교재 7.5·7.6)."""
    from otp_ai.design import check_sequence, self_start_claim, sequence_spec
    john = ("The 4-bit Johnson counter (state bits Q3 Q2 Q1 Q0) advances through the sequence 0000, 1000, 1100, 1110, 1111, 0111, 0011, 0001, "
            "and repeats. Derive the next-state equations and check whether or not it is self-starting.")
    assert sequence_spec(john).self_start_mode == "analyze" and sequence_spec(COUNTER).self_start_mode == "require"
    eqs = "D3 = Q0', D2 = Q3, D1 = Q2, D0 = Q1. 쓰지 않는 상태 0100은 1010 → … → 0100으로 돌아 "
    assert check_sequence(john, eqs + "정상 순서로 들어가지 않으므로 자가 시작하지 않는다.")[1][:2] == ("logic_selfstart", True)
    assert check_sequence(john, eqs + "결국 정상 순서로 들어가므로 자가 시작한다.")[1][:2] == ("logic_selfstart", False)
    assert self_start_claim("16개 상태를 모두 쓰므로 자가 시작을 걱정할 필요가 없다.") is True and self_start_claim("식은 위와 같다.") is None
