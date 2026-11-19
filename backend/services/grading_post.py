
"""[3] 채점 후처리 — AI 채점 결과 검증 및 점수 계산
포인트별 채점 결과가 루브릭과 일치하는지 확인 후 점수·통과 여부·피드백을 포함한 최종 결과를 반환
"""

from otp_ai import compute_score, make_feedback, passed
from schemas.ai_backend import GradeOutput, Goal


def process_grading(
    points: list[dict],
    rubric: dict,
    goal: Goal,
    *,
    hints_used: int = 0,
    absorbed: list[str] | None = None,
    misconceptions: list[str] | None = None,
) -> dict:
    """채점 결과 → 최종 결과 dict (점수 0~100)"""

    if goal not in ("flow", "explain", "exam"):
        raise ValueError("invalid learning goal")

    if not isinstance(hints_used, int) or isinstance(hints_used, bool) or hints_used < 0:
        raise ValueError("hints_used must be a nonnegative integer")

    if not isinstance(rubric, dict) or not isinstance(rubric.get("points"), list):
        raise ValueError("rubric.points must be a list")

    expected = [p["id"] for p in rubric["points"]]

    if not expected or len(expected) != len(set(expected)):
        raise ValueError("rubric point IDs must be nonempty and unique")

    # AI 채점 결과 스키마 검증
    grade = GradeOutput.model_validate({
        "points": points,
        "absorbed": absorbed or [],
        "misconceptions": misconceptions or [],
    })

    actual = [p.id for p in grade.points]

    # 루브릭에 있는 모든 포인트가 정확히 한 번씩 채점되었는지 확인
    if len(actual) != len(set(actual)) or set(actual) != set(expected):
        raise ValueError("grade points must match rubric IDs exactly once")

    # 채점 결과를 루브릭 순서대로 정렬
    by_id = {p.id: p.model_dump() for p in grade.points}
    ordered = [by_id[pid] for pid in expected]

    # 기존 AI 모듈의 점수·통과 기준·피드백 함수 사용
    score = compute_score(ordered, hints_used)
    is_passed = passed(score, goal)
    feedback = make_feedback(ordered, rubric, is_passed, grade.absorbed)

    return {
        "points": ordered,
        "absorbed": grade.absorbed,
        "misconceptions": grade.misconceptions,
        "score": score,
        "passed": is_passed,
        "feedback": feedback,
        "goal": goal,
        "hints_used": hints_used,
    }