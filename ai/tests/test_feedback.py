"""v3-0 학생 요청: 번들 재생성(이유 버튼), 질문 답 재검토, 채점·점검 이의 제기 — 규칙 시험 (LLM 없이).
API 흐름(판 관리·횟수·이의 반영) 시험은 목업 tests/test_feedback.py에 있다."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai import feedback as FB  # noqa: E402
from otp_ai.validate import validate_bundle  # noqa: E402



# ------------------------------------------------------------------ 규칙 (LLM 없음)

def test_clean_reasons_and_plan_parts():
    assert FB.clean_reasons([], "3번 설명이 틀렸어요") == ["wrong"]          # 자유 입력만 → wrong
    assert FB.clean_reasons(["too_long", "zzz", "too_long"], "") == ["too_long"]
    assert FB.plan_parts(["too_hard"], False, None) == {"lesson"}
    assert FB.plan_parts(["off_topic"], False, None) == {"lesson", "rubric", "hints"}
    # 기준 쇼핑 막기: 채점 기록이 있으면 off_topic으로 루브릭을 못 바꿈
    assert FB.plan_parts(["off_topic"], True, None) == {"lesson"}
    # wrong: 판정이 rejected면 아무것도, confirmed + rubric이면 기록이 있어도 루브릭
    assert FB.plan_parts(["wrong"], True, {"verdict": "rejected", "target": "rubric"}) == set()
    assert FB.plan_parts(["wrong"], True, {"verdict": "confirmed", "target": "rubric"}) == {"rubric", "hints"}
    assert FB.plan_parts(["leak"], True, None) == {"lesson", "hints"}
    assert FB.plan_parts([FB.RETRY_FAILED], True, None) == {"lesson", "rubric", "hints"}


def _b(text, hints=("힌트 하나",)):
    return {"lesson": {"blocks": [{"type": "explain", "text": text}]},
            "rubric": {"task": "t", "points": [{"id": "p1", "text": "입력 행렬과 가중치를 곱해 출력을 만든다", "lines": [1, 2]}]},
            "hints": list(hints)}


def test_reason_checks():
    old = _b("이 함수는 입력을 받아 가중치와 곱하고 편향을 더한 뒤 결과를 돌려주는데, 이때 형상을 반드시 맞춰야 합니다. " * 3)
    short = _b("입력에 가중치를 곱해요. 편향을 더해요.")
    ck = FB.reason_checks(["too_long", "too_hard", "different"], old, short)
    assert ck == {"too_long": True, "too_hard": True, "different": True}
    assert FB.reason_checks(["too_long"], old, old) == {"too_long": False}
    leaky = _b("입력 행렬과 가중치를 곱해 출력을 만든다.")
    assert FB.leak_score(leaky) > FB.leak_score(short)
    assert FB.reason_checks(["leak"], leaky, short)["leak"]
    assert not FB.reason_checks(["hint_bad"], old, old)["hint_bad"]
    two = _b("입력 행렬과 가중치를 곱해 출력을 만든다. 오늘은 날씨가 맑아요.")
    assert FB.leak_sentences(two) == ["입력 행렬과 가중치를 곱해 출력을 만든다."]   # 새는 문장만 집어서 재생성 지시에 넣음


def test_validate_hints_only_keep():
    """v3-0: 레슨·루브릭을 남기고 힌트만 새로 받는 부분 재생성."""
    c = {"id": "c1", "name": "x", "summary": "", "kind": "todo", "ranges": [[1, 10]]}
    lesson = {"blocks": [{"type": "explain", "text": "설명"}, {"type": "code_ref", "lines": [1, 10]}]}
    rubric = {"task": "t", "points": [{"id": f"p{i}", "text": f"포인트 {i}", "lines": [1, 10]} for i in (1, 2, 3)]}
    v = validate_bundle({"hints": ["새 힌트 1", "새 힌트 2"]}, c, 20, "normal", keep={"lesson": lesson, "rubric": rubric})
    assert v.ok and v.bundle["hints"] == ["새 힌트 1", "새 힌트 2"] and v.bundle["rubric"] is rubric
    v2 = validate_bundle({"lesson": lesson}, c, 20, "normal", keep={"rubric": rubric, "hints": ["원래 힌트"]})   # 기존 경로는 그대로
    assert v2.ok and v2.bundle["hints"] == ["원래 힌트"]


def test_apply_appeal_explain_and_check():
    rec = {"points": [{"id": "p1", "result": "met", "reason": ""}, {"id": "p2", "result": "missing", "reason": "없음"}], "score": 50.0}
    assert FB.appeal_target("explain", rec, {"id": "p1"}) is None                      # 이미 맞은 포인트
    after = FB.apply_appeal("explain", rec, {"id": "p2"}, "overturned", "답에 있어요", hints_used=0)
    assert after["points"][1]["result"] == "met" and after["score"] == 100.0 and rec["points"][1]["result"] == "missing"
    assert FB.apply_appeal("explain", rec, {"id": "p2"}, "upheld", "")["points"][1]["result"] == "missing"
    chk = {"checker": "question", "deterministic": [{"id": "length", "ok": True, "text": ""}], "verdict": "needs_work", "steps": [],
           "items": [{"id": "p1", "status": "ok", "comment": ""}], "issues": [{"quote": None, "text": "근거가 약해요", "severity": "major"}]}
    a1 = FB.apply_appeal("check", chk, {"type": "issue", "index": 0}, "overturned", "")
    assert a1["issues"] == [] and a1["verdict"] == "looks_correct"
    a2 = FB.apply_appeal("check", chk, {"type": "issue", "index": 0}, "downgraded", "")
    assert a2["issues"][0]["severity"] == "minor" and a2["verdict"] == "looks_correct"
    det_bad = {**chk, "deterministic": [{"id": "length_min", "ok": False, "text": "짧음"}]}
    assert FB.apply_appeal("check", det_bad, {"type": "issue", "index": 0}, "overturned", "")["verdict"] == "needs_work"   # 결정적 미달은 그대로
    impl = {"syntax_ok": True, "imports": {"undefined": []}, "items": [{"id": "p1", "status": "ok"}], "verdict": "needs_work",
            "issues": [{"line": None, "text": "원문 파일과 제출 코드 어디에도 정의·import되지 않은 이름이 있어요: np"}]}
    assert FB.appeal_target("impl", impl, {"type": "issue", "index": 0}) is None        # 코드로 확인한 지적은 이의 대상 아님
