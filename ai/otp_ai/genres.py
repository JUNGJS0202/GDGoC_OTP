"""v2-0: 과제 유형(genre) 프로파일. 유형마다 다른 것(레슨 필수 블록, 루브릭 범주, 힌트 단계, 정답 유출 규칙,
질문·채점 프롬프트 추가 문단, 결정적 점검)을 한 표에 모은다. validate·grade·generate·prompts는 kind로 갈라
분기하지 않고 genre_of(concept)의 값을 쓴다.

- 개념 구조(추출 단계의 task 분할·병합)는 지금처럼 kind(todo·question)로 정한다. genre는 그 위에서 가르치고 채점하는 방식.
- concept["genre"]가 없으면 kind로 정한다: question → "question", 나머지 → "code". v1 job은 그대로 동작한다.
- 새 유형(proof, data, …)은 이 표에 한 줄을 더하고, 필요하면 prompts에 시스템 프롬프트를 둔다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Genre:
    name: str
    label: str                                    # 화면·프롬프트에 쓰는 한국어 이름
    task_kind: str                                # 이 유형의 task 개념 kind (추출 구조): todo | question
    task_system: str                              # 과제 해결(task) 번들 시스템 프롬프트 (prompts의 이름)
    lesson_label: str                             # 반려 사유에 쓰는 레슨 이름
    lesson_need: tuple[str, ...]                  # task 레슨 필수 블록 (strict면 tools·pitfall 추가)
    lesson_order: str                             # 반려 사유에 보여 주는 블록 순서
    rubric_cats: tuple[str, ...]                  # task 루브릭 범주 (모두 1개 이상)
    cat_remap: dict[str, str] = field(default_factory=dict)   # 이 유형에 없는 범주 → 가까운 범주 (없으면 steps)
    hint_levels: tuple[str, ...] = ()             # task 힌트 단계 이름
    general_basis: bool = False                   # 원문 밖 일반 지식 포인트(basis=general) 허용
    leak_rules: tuple[str, ...] = ()              # 정답 유출 검사: answer_sentence(채점 포인트와 같은 문장) …
    ask_rule: str | None = None                   # 질문 답변 시스템 프롬프트에 붙는 규칙 (prompts의 이름)
    ask_code_leak: bool = False                   # 질문 답변에 코드가 많으면 다시 생성
    grade_note: str = "PLAN_GRADE_NOTE"           # 과제 해결 모드 채점 안내 (prompts의 이름)
    checker: str | None = None                    # 결정적 제출물 점검 (v2-0-4)


GENRES: dict[str, Genre] = {g.name: g for g in (
    Genre("code", "코드 구현", "todo", "SOLVE_TASK_SYSTEM",
          "과제 해결 레슨", ("requirement", "io", "approach"), "requirement → io → tools → approach → pitfall",
          ("requirement", "io", "steps", "caution"), {"concept": "io"},
          ("방향", "도구", "의사코드"), ask_rule="ASK_TODO_RULE", ask_code_leak=True, checker="code"),
    Genre("question", "글 문제", "question", "QUESTION_TASK_SYSTEM",
          "문제 풀이 레슨", ("requirement", "approach"), "requirement → tools → approach → pitfall",
          ("requirement", "concept", "steps", "caution"), {"io": "concept"},
          ("방향", "개념", "풀이 단계"), general_basis=True, leak_rules=("answer_sentence",),
          ask_rule="ASK_QUESTION_RULE", grade_note="QUESTION_GRADE_NOTE"),
)}


def genre_of(concept: dict | None) -> Genre:
    g = (concept or {}).get("genre")
    if g in GENRES:
        return GENRES[g]
    return GENRES["question" if (concept or {}).get("kind") == "question" else "code"]


# ------------------------------------------------------------------ v2-0-2: 유형 판별
# 추출 호출이 글 문제(task, kind=question)마다 genre를 낸다. 아직 프로파일이 없는 유형(proof 등)은 genre_of가
# kind로 대신 정하지만, 판별 결과는 저장해 두고 정확도를 잰다(eval: valset_genre). 각 유형 프로파일은 A~D 단계에서 채운다.
CATALOG: dict[str, str] = {
    "question": "계산·서술·개념 설명·짧은 코드·질의 작성 등 일반 문제 (아래 어디에도 뚜렷이 속하지 않으면 이것)",
    "proof": "명제·정리를 증명하거나 '…임을 보여라' (수학, 이산수학, 알고리즘 정당성)",
    "lab": "실험 보고서: 측정 데이터로 결과·오차 분석·결론을 쓰는 과제",
    "data": "주어진 데이터(CSV·엑셀·표)로 통계·회귀·검정 등 분석을 하고 해석하는 과제",
    "reading": "글·논문·아티클을 읽고 요약·비평·리뷰를 쓰는 과제",
    "case": "상황(경영·법·윤리 사례)을 주고 쟁점에 대한 판단과 근거를 요구하는 과제",
    "design": "DB 스키마·ERD, 논리회로, 시스템·공학 설계처럼 요구사항에 맞는 설계를 만드는 과제",
    "language": "외국어 작문·번역·문법 연습 (목표 언어로 쓰거나 옮기는 과제)",
    "proposal": "기획서·제안서·발표 자료를 만드는 과제",
}
_ALIAS = {"증명": "proof", "실험": "lab", "실험 보고서": "lab", "데이터": "data", "데이터 분석": "data", "읽기": "reading",
          "요약": "reading", "비평": "reading", "사례": "case", "사례 분석": "case", "설계": "design", "외국어": "language",
          "번역": "language", "작문": "language", "기획": "proposal", "기획서": "proposal", "제안서": "proposal", "발표": "proposal",
          "글 문제": "question", "일반": "question", "calculation": "question", "essay": "question", "writing": "language",
          "translation": "language", "analysis": "data", "report": "lab", "review": "reading", "presentation": "proposal"}

# 규칙 힌트: 모델이 genre를 빠뜨리거나 목록 밖 값을 냈을 때만 쓴다 (앞에서부터 처음 맞는 것)
_RULES: list[tuple[str, re.Pattern]] = [
    ("proof", re.compile(r"증명(하|해|을 쓰)|귀납법으로|임을 보이|임을 보여|\bprove\b|\bshow that\b", re.I)),
    ("lab", re.compile(r"실험 ?보고서|lab report|측정(값|한 값|데이터)|오차 ?(분석|원인|를 논)|실험 (목적|결과)", re.I)),
    ("data", re.compile(r"\.csv\b|\.xlsx?\b|데이터 ?셋|dataset|회귀|regression|상관 ?계수|correlation|t[- ]?검정|t-test|"
                        r"카이제곱|chi-?square|분산 ?분석|anova", re.I)),
    ("design", re.compile(r"\bERD\b|E-R ?다이어그램|스키마를? (설계|작성)|CREATE TABLE|논리 ?회로|회로를? 설계|진리표|카르노|karnaugh|"
                          r"시스템을? 설계|클래스 다이어그램", re.I)),
    ("language", re.compile(r"영어로|영작|in English|\btranslate\b|번역하|작문|JLPT|TOEFL|스페인어|일본어로|in Spanish|in Japanese", re.I)),
    ("reading", re.compile(r"읽고 (요약|비평|리뷰)|요약하(시오|라|세요)|summari[sz]e|비평하|critique|서평|논문을 읽", re.I)),
    ("case", re.compile(r"사례|case study|판례|쟁점|윤리적 (판단|딜레마)", re.I)),
    ("proposal", re.compile(r"기획서|제안서|proposal|발표 자료|프레젠테이션|pitch deck", re.I)),
]


def norm_genre(value) -> str | None:
    """모델이 낸 genre 값 → 목록 이름 (모르면 None)."""
    if not isinstance(value, str):
        return None
    v = value.strip().lower()
    return v if v in CATALOG else _ALIAS.get(value.strip()) or _ALIAS.get(v)


def rule_genre(text: str) -> str | None:
    for name, pat in _RULES:
        if pat.search(text or ""):
            return name
    return None


def catalog_note() -> str:
    return "\n".join(f"  - {k}: {v}" for k, v in CATALOG.items())
