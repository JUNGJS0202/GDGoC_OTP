import math

# 기본값
BASE_REWARD = 500
GOAL_COEF = {"flow": 1.0, "explain": 1.2, "exam": 1.2}
KIND_COEF = {"prereq": 0.6,"todo": 1.0,}
STREAK_ALPHA = 0.2
STREAK_TAU = 4.7
ATTEMPT_BETA = 0.1
ATTEMPT_TAU = 2.17
COMPLETION_RATIO = 0.4
REPORT_RATIO = 0.2

def kind_class(concept: dict) -> str:
    """개념이 TODO인지 선행 개념인지 구분 - TODO 1.0 / 선행 0.6"""
    if concept.get("role") == "task":
        return "todo"

    if concept.get("kind") in ("todo", "question"):
        return "todo"

    return "prereq"

def streak_coef(days: int) -> float:
    """연속 출석에 따른 보상"""
    days = max(0, days)

    return 1 + STREAK_ALPHA * (
        1 - math.exp(-days / STREAK_TAU)
    )

def attempt_coef(try_no: int) -> float:
    """설명 시도 횟수에 따른 보상"""
    try_no = max(1, try_no)

    if try_no <= 2:
        return 1.0

    return 1 - ATTEMPT_BETA * (
        1 - math.exp(-(try_no - 2) / ATTEMPT_TAU)
    )

def bundle_reward(goal: str, concept: dict, streak_days: int, try_no: int) -> dict:
    """번들 하나를 통과했을 때 받을 보상을 계산한다."""

    factors = {
        "base": BASE_REWARD,
        "goal": GOAL_COEF.get(goal, 1.0),
        "kind": KIND_COEF[kind_class(concept)],
        "streak": streak_coef(streak_days),
        "attempt": attempt_coef(try_no),
    }

    points = math.floor(factors["base"] * factors["goal"] * factors["kind"] * factors["streak"] * factors["attempt"] + 0.5)

    return {
        "points": points,
        "factors": factors,
    }

def completion_bonus(bundle_points: list[int]) -> int:
    """모든 번들을 완료했을 때 추가 보상"""
    total = sum(bundle_points)
    return math.floor(total * COMPLETION_RATIO + 0.5)

def report_bonus(bundle_points: int) -> int:
    """오류 신고 보너스 계산"""
    return math.floor(bundle_points * REPORT_RATIO + 0.5)