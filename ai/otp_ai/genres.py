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
    general_max: float = 2 / 3                    # general 포인트 상한 비율 (증명·외국어는 일반 지식이 대부분이라 높음)
    leak_rules: tuple[str, ...] = ()              # 정답 유출 검사: answer_sentence(채점 포인트와 같은 문장) …
    leak_cats: tuple[str, ...] | None = None      # answer_sentence가 비교할 루브릭 범주 (None = requirement 빼고 전부)
    ask_rule: str | None = None                   # 질문 답변 시스템 프롬프트에 붙는 규칙 (prompts의 이름)
    ask_code_leak: bool = False                   # 질문 답변에 코드가 많으면 다시 생성
    grade_note: str = "PLAN_GRADE_NOTE"           # 과제 해결 모드 채점 안내 (prompts의 이름)
    checker: str | None = None                    # 결정적 제출물 점검 (v2-0-4)
    submit_note: str | None = None                # 답안 점검 시스템 프롬프트에 붙는 유형 안내 (prompts의 이름)
    fix_words: int = 0                            # 답안 점검 댓글에 허용하는 '고친 표현' 길이(단어). 0이면 고친 문장 금지
    submit_leak_hits: int = 5                     # 답안 점검 댓글 한 문장에 '답에만 있는 3-gram'이 이만큼 이상이면 뺌
    block_labels: dict[str, str] = field(default_factory=dict)   # 화면의 레슨 블록 제목 (유형마다 다른 것만)
    optional_cats: tuple[str, ...] = ()           # rubric_cats 중 없어도 되는 범주 (D단계: 설계 이유는 문제가 물을 때만)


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
    # A단계: 증명. 레슨 = 보일 명제(requirement) → 쓰는 정의(tools) → 증명 전략(strategy) → 보여야 할 것(goals) → 흔한 실수
    Genre("proof", "증명", "question", "PROOF_TASK_SYSTEM",
          "증명 레슨", ("requirement", "strategy", "goals"), "requirement → tools(정의) → strategy → goals → pitfall",
          ("setup", "steps", "completeness", "conclusion"),
          {"requirement": "setup", "concept": "setup", "io": "setup", "caution": "completeness"},
          ("방향", "전략", "보여야 할 것"), general_basis=True, general_max=0.8,
          leak_rules=("proof_steps", "answer_sentence"), leak_cats=("steps",),
          ask_rule="ASK_PROOF_RULE", grade_note="PROOF_GRADE_NOTE", checker="proof_shape",
          submit_note="PROOF_SUBMIT_NOTE", block_labels={"tools": "쓰는 정의·정리"}),
    # A단계: 외국어 (작문·번역·문법). 설명은 한국어, 예문은 목표 언어의 짧은 구
    Genre("language", "외국어", "question", "LANGUAGE_TASK_SYSTEM",
          "외국어 레슨", ("requirement", "tools", "approach"), "requirement → tools(표현·문법) → approach(구성) → pitfall",
          ("requirement", "concept", "steps", "caution"), {"io": "concept"},
          ("방향", "표현·문법", "구성"), general_basis=True, general_max=0.8,
          leak_rules=("answer_sentence", "target_text"),
          ask_rule="ASK_LANGUAGE_RULE", grade_note="LANGUAGE_GRADE_NOTE", checker="target_lang",
          submit_note="LANGUAGE_SUBMIT_NOTE", fix_words=8, submit_leak_hits=15,   # 번역 루브릭은 원문 구절을 담아 댓글과 겹침 (A1: 댓글 과다 삭제)
          block_labels={"tools": "쓸 표현·문법", "approach": "구성"}),
    # B단계: 데이터 분석. 레슨 = 문항이 원하는 것 → 분석 방법 → 분석 순서 → 흔한 실수. 값은 우리 코드가 계산(rubric.calc)
    Genre("data", "데이터 분석", "question", "DATA_TASK_SYSTEM",
          "데이터 분석 레슨", ("requirement", "tools", "approach"), "requirement → tools(분석 방법) → approach(분석 순서) → pitfall",
          ("method", "assumption", "interpret", "limit"),
          {"requirement": "method", "concept": "method", "io": "method", "steps": "interpret", "caution": "limit",
           "setup": "method", "completeness": "assumption", "conclusion": "interpret"},
          ("방향", "방법", "분석 순서"), general_basis=True, general_max=0.8,
          leak_rules=("data_values", "answer_sentence"), leak_cats=("interpret", "limit"),
          ask_rule="ASK_DATA_RULE", grade_note="DATA_GRADE_NOTE", checker="data_numbers",
          submit_note="DATA_SUBMIT_NOTE", block_labels={"tools": "쓸 분석 방법", "approach": "분석 순서"}),
    # B단계: 실험 보고서. 데이터 분석과 같은 계산 표(error 연산: 측정 평균·표준오차·상대 오차) + 보고서 결정적 점검
    Genre("lab", "실험 보고서", "question", "LAB_TASK_SYSTEM",
          "실험 보고서 레슨", ("requirement", "tools", "approach"), "requirement → tools(식·오차 계산) → approach(보고서 순서) → pitfall",
          ("structure", "result", "error", "conclusion"),
          {"requirement": "structure", "concept": "result", "io": "structure", "steps": "result", "caution": "error",
           "method": "result", "assumption": "error", "interpret": "result", "limit": "error", "setup": "structure",
           "completeness": "structure"},
          ("방향", "식·오차 계산", "보고서 순서"), general_basis=True, general_max=0.8,
          leak_rules=("data_values", "answer_sentence"), leak_cats=("result", "conclusion"),
          ask_rule="ASK_LAB_RULE", grade_note="LAB_GRADE_NOTE", checker="lab_report",
          submit_note="LAB_SUBMIT_NOTE", block_labels={"tools": "쓸 식·오차 계산", "approach": "보고서 순서"}),
    # C단계: 읽기 기반 (요약·비평·리뷰). 원문 대조(grounding): 원문에 없는 수치·인용
    Genre("reading", "읽기(요약·비평)", "question", "READING_TASK_SYSTEM",
          "읽기 레슨", ("requirement", "tools", "approach"), "requirement → tools(볼 것·비평 질문) → approach(쓰는 순서) → pitfall",
          ("claim", "evidence", "accuracy", "evaluation"),
          {"requirement": "claim", "concept": "claim", "io": "claim", "steps": "evidence", "caution": "accuracy",
           "setup": "claim", "completeness": "evaluation", "conclusion": "evaluation"},
          ("방향", "볼 것", "쓰는 순서"), general_basis=True, general_max=0.5,
          leak_rules=("answer_sentence",), leak_cats=("claim", "evidence"),
          ask_rule="ASK_READING_RULE", grade_note="READING_GRADE_NOTE", checker="grounding",
          submit_note="READING_SUBMIT_NOTE", block_labels={"tools": "읽을 때 볼 것", "approach": "쓰는 순서"}),
    # C단계: 사례 분석 (IRAC). 결론은 여러 개가 맞을 수 있음, 원문에 없는 조문 번호 금지
    Genre("case", "사례 분석", "question", "CASE_TASK_SYSTEM",
          "사례 분석 레슨", ("requirement", "tools", "approach"), "requirement → tools(원칙·기준) → approach(분석 순서) → pitfall",
          ("issue", "rule", "application", "conclusion"),
          {"requirement": "issue", "concept": "rule", "io": "issue", "steps": "application", "caution": "application",
           "setup": "issue", "completeness": "application"},
          ("방향", "기준", "분석 순서"), general_basis=True, general_max=0.8,
          leak_rules=("answer_sentence", "law_cite"), leak_cats=("application", "conclusion"),
          ask_rule="ASK_CASE_RULE", grade_note="CASE_GRADE_NOTE", checker="case_facts",
          submit_note="CASE_SUBMIT_NOTE", block_labels={"tools": "쓸 원칙·기준", "approach": "분석 순서"}),
    # D단계: 설계 (DB·회로·시스템). 결정적 점검 = DDL 구조, 문제의 Σm/∏M 명세와 학생 논리식 검산
    Genre("design", "설계", "question", "DESIGN_TASK_SYSTEM",
          "설계 레슨", ("requirement", "tools", "approach"), "requirement → tools(설계 방법) → approach(설계 순서) → pitfall",
          ("requirement", "structure", "constraint", "rationale"),
          {"concept": "structure", "io": "structure", "steps": "structure", "caution": "constraint", "setup": "requirement",
           "completeness": "requirement", "conclusion": "rationale"},
          ("방향", "설계 방법", "설계 순서"), general_basis=True, general_max=0.8,
          leak_rules=("answer_sentence", "full_schema"), leak_cats=("structure", "constraint"),
          ask_rule="ASK_DESIGN_RULE", grade_note="DESIGN_GRADE_NOTE", checker="design_check",
          submit_note="DESIGN_SUBMIT_NOTE", block_labels={"tools": "쓸 설계 방법", "approach": "설계 순서"},
          optional_cats=("rationale",)),
    # D단계: 기획서·제안서·발표. 결정적 점검 = 지침 항목 ↔ 초안 제목 대조
    Genre("proposal", "기획서·발표", "question", "PROPOSAL_TASK_SYSTEM",
          "기획서 레슨", ("requirement", "tools", "approach"), "requirement → tools(구성 요소) → approach(작성 순서) → pitfall",
          ("coverage", "evidence", "feasibility", "clarity"),
          {"requirement": "coverage", "concept": "coverage", "io": "coverage", "steps": "clarity", "caution": "feasibility",
           "setup": "coverage", "completeness": "coverage", "conclusion": "clarity"},
          ("방향", "구성", "작성 순서"), general_basis=True, general_max=0.8,
          leak_rules=("answer_sentence",), leak_cats=("evidence", "feasibility"),
          ask_rule="ASK_PROPOSAL_RULE", grade_note="PROPOSAL_GRADE_NOTE", checker="outline",
          submit_note="PROPOSAL_SUBMIT_NOTE", block_labels={"tools": "쓸 구성 요소", "approach": "작성 순서"}),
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



# ------------------------------------------------------------------ A단계: 외국어 과제의 목표 언어
LANG_NAME = {"en": "영어", "ja": "일본어", "es": "스페인어", "zh": "중국어", "de": "독일어", "fr": "프랑스어", "ko": "한국어"}
_TARGET_PATS: list[tuple[str, re.Pattern]] = [   # "~로 쓰시오/옮기시오" (목표 언어). 앞에서부터 처음 맞는 것
    ("ko", re.compile(r"한국어로|우리말로|into Korean|in Korean", re.I)),
    ("ja", re.compile(r"일본어로|日本語で|in Japanese|into Japanese|일작", re.I)),
    ("es", re.compile(r"스페인어로|in Spanish|into Spanish|en español", re.I)),
    ("zh", re.compile(r"중국어로|in Chinese|into Chinese|用中文", re.I)),
    ("de", re.compile(r"독일어로|in German|into German|auf Deutsch", re.I)),
    ("fr", re.compile(r"프랑스어로|in French|into French|en français", re.I)),
    ("en", re.compile(r"영어로|영작|in English|into English|영문으로", re.I)),
]
_KANA = re.compile(r"[\u3040-\u30ff]")
_HANGUL = re.compile(r"[가-힣]")
_LATIN = re.compile(r"[A-Za-zÀ-ÿñÑ]")
STOPWORDS = {
    "en": {"the", "and", "is", "are", "of", "to", "in", "it", "that", "was", "for", "with", "i", "my", "have", "this", "be", "not"},
    "es": {"el", "la", "los", "las", "de", "que", "y", "en", "es", "un", "una", "por", "con", "para", "no", "se", "del", "mi", "yo", "está"},
    "de": {"der", "die", "das", "und", "ist", "nicht", "ich", "zu", "mit", "ein", "eine", "den", "auf", "für"},
    "fr": {"le", "la", "les", "et", "est", "de", "des", "un", "une", "je", "pas", "que", "pour", "dans", "avec"},
}


def text_lang(text: str) -> str | None:
    """글의 주 언어 (ko·ja·zh·en·es·de·fr). 글자 수 기준, 라틴 문자면 짧은 단어 목록으로 가른다."""
    t = text or ""
    n_ko, n_kana = len(_HANGUL.findall(t)), len(_KANA.findall(t))
    n_han = sum(1 for ch in t if 0x4E00 <= ord(ch) <= 0x9FFF)
    n_lat = len(_LATIN.findall(_LATEX_FREE.sub("", t)))
    best = max((n_ko, "ko"), (n_kana + n_han, "cjk"), (n_lat, "latin"))
    if best[0] == 0:
        return None
    if best[1] == "cjk":
        return "ja" if n_kana else "zh"
    if best[1] == "latin":
        words = re.findall(r"[a-zà-ÿñ]+", t.lower())
        score = {k: sum(w in v for w in words) for k, v in STOPWORDS.items()}
        k = max(score, key=score.get)
        return k if score[k] > score["en"] else "en"
    return best[1]


_LATEX_FREE = re.compile(r"\$[^$]*\$|`[^`]*`")


def target_lang(problem: str) -> str:
    """외국어 과제의 목표 언어. 지시('영어로 쓰시오', '한국어로 옮기시오')가 있으면 그것, 없으면 문제 글이 외국어면 그 언어
    (영어로 쓴 작문 과제), 그래도 없으면 영어."""
    for code, pat in _TARGET_PATS:
        if pat.search(problem or ""):
            return code
    lang = text_lang(problem)
    return lang if lang and lang != "ko" else "en"


TRANSLATE_PAT = re.compile(r"번역|옮기|옮겨|해석하|translate|translation", re.I)
