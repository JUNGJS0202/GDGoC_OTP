"""ai-1.5.0 핵심(core)/디테일 배점: 루브릭 core 표시 정리, 채점 결과에 core 옮기기, 점수, 추가 질문 순서."""
from otp_ai.config import CORE_SHARE, PASS_THRESHOLD
from otp_ai.grading import base_score, compute_score, passed, pick_followup_point
from otp_ai.validate import fix_core, max_core, normalize_grade


def pts(*spec):
    """("met", True), ("missing", False) … → 채점 포인트 목록."""
    return [{"id": f"p{i}", "result": r, "reason": "", "core": c} for i, (r, c) in enumerate(spec, 1)]


def test_thresholds():
    assert PASS_THRESHOLD == {"flow": 50, "explain": 65, "exam": 80}
    assert 0.5 < CORE_SHARE < 1


def test_max_core():
    assert [max_core(n) for n in (2, 3, 4, 5, 6)] == [1, 1, 2, 2, 2]


def test_fix_core_default_and_trim():
    p = [{"text": "a"}, {"text": "b"}, {"text": "c"}]
    ab: list[str] = []
    fix_core(p, ab)
    assert [x["core"] for x in p] == [True, False, False] and ab == ["default_core"]
    p = [{"text": t, "core": True} for t in "abcde"]
    ab = []
    fix_core(p, ab)
    assert [x["core"] for x in p] == [True, True, False, False, False] and ab == ["trim_core:5"]


def test_normalize_grade_copies_core():
    rubric = {"points": [{"id": "p1", "text": "a", "core": True}, {"id": "p2", "text": "b", "core": False}]}
    out, _, _ = normalize_grade({"points": [{"id": "p1", "result": "met", "reason": "r"},
                                            {"id": "p2", "result": "partial", "reason": "r"}]}, rubric)
    assert [p["core"] for p in out] == [True, False]
    old = {"points": [{"id": "p1", "text": "a"}, {"id": "p2", "text": "b"}]}   # 예전 루브릭: core 없음
    out, _, _ = normalize_grade({"points": [{"id": "p1", "result": "met", "reason": "r"},
                                            {"id": "p2", "result": "met", "reason": "r"}]}, old)
    assert all("core" not in p for p in out)


def test_base_score_weights():
    core_only = pts(("met", True), ("missing", False), ("missing", False), ("missing", False))
    assert base_score(core_only, 0.8) == 80.0
    detail_only = pts(("missing", True), ("met", False), ("met", False), ("met", False))
    assert round(base_score(detail_only, 0.8), 6) == 20.0
    # 핵심 2개 중 하나 부분, 디테일 3개 중 2개
    mix = pts(("met", True), ("partial", True), ("met", False), ("met", False), ("missing", False))
    assert round(base_score(mix, 0.8), 6) == round(100 * (0.8 * 0.75 + 0.2 * 2 / 3), 6)


def test_base_score_fallback_equal():
    old = [{"id": "p1", "result": "met", "reason": ""}, {"id": "p2", "result": "missing", "reason": ""}]
    assert base_score(old, 0.9) == 50.0                       # core 표시 없음 → 동등 배점
    all_core = pts(("met", True), ("partial", True))
    assert base_score(all_core, 0.9) == 75.0                  # 디테일 묶음이 비면 평균


def test_compute_score_hint_penalty_and_pass():
    p = pts(("met", True), ("missing", False), ("missing", False))
    s = compute_score(p, 1)
    assert s == round(100 * CORE_SHARE - 10, 1)
    assert passed(compute_score(pts(("met", True), ("met", False)), 0), "exam")


def test_followup_prefers_core():
    p = pts(("met", True), ("missing", False), ("partial", True))
    assert pick_followup_point(p)["id"] == "p3"               # 핵심의 부분이 디테일의 빠짐보다 먼저
    p = pts(("met", True), ("partial", False), ("missing", False))
    assert pick_followup_point(p)["id"] == "p3"               # 디테일끼리는 빠짐 먼저
    old = [{"id": "p1", "result": "partial", "reason": ""}, {"id": "p2", "result": "missing", "reason": ""}]
    assert pick_followup_point(old)["id"] == "p2"             # 예전 루브릭: 예전 순서 그대로
