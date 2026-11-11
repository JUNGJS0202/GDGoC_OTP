"""OTP 펫 학습 서비스 — AI 경계 데이터 모델 (스키마 원본)

앞으로 말하는 모델은 하나의 class를 의미합니다. 모델이 다른 모델 아래에 사용될 수 있으니 참고해주세요.

모델은 "누가 채우는가"에 따라 세 묶음으로 나뉜다.
  1. 입력        : 백엔드(파일 처리)가 만들어 AI에게 넘기는 것          Chunk, GenerationInput, GradeInput
  2. LLM 초안    : AI 모듈이 LLM에게 생성시키는 것 (위치 정보 없음)       GenerationDraft, GradeDraft
  3. 서버 확정본  : 서버가 초안을 검증하고 위치·점수를 채운 것            GenerationResult, GradeResult


"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = "0.1.0"


# ──────────────────────────────────────────────────────────────
# 공통
# ──────────────────────────────────────────────────────────────


class Strict(BaseModel):
    """모든 모델의 기반. 타입 자동 변환 금지, 정의되지 않은 필드 금지."""

    model_config = ConfigDict(strict=True, extra="forbid")


Id = Annotated[str, Field(min_length=1, max_length=64)]
ArtifactKind = Literal["code", "pdf"]
LearningGoal = Literal["overview", "explain", "exam"]  # 흐름만 이해 / 설명할 수 있게 / 시험 대비


class Meta(Strict):
    """어떤 모델·프롬프트로 만든 결과인지 추적용."""

    model: str
    prompt_version: str
    created_at: datetime


# ──────────────────────────────────────────────────────────────
# 1. 입력 (파일 처리 → AI)
# ──────────────────────────────────────────────────────────────


class Chunk(Strict):
    """파일을 학습 단위로 자른 조각. 코드는 함수·클래스, PDF는 섹션(실패 시 페이지)."""

    chunk_id: Id
    kind: ArtifactKind
    title: str = Field(min_length=1, max_length=200)  # 함수 이름 또는 섹션 제목
    text: str = Field(min_length=1)
    language: str | None = None  # code 전용 (예: "python")
    start_line: int | None = Field(default=None, ge=1)  # code 전용, 원본 파일 기준
    end_line: int | None = Field(default=None, ge=1)
    page_start: int | None = Field(default=None, ge=1)  # pdf 전용
    page_end: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _check_location(self) -> Chunk:
        if self.kind == "code":
            if self.start_line is None or self.end_line is None:
                raise ValueError("code 청크는 start_line, end_line이 필요하다")
            if self.start_line > self.end_line:
                raise ValueError("start_line > end_line")
        else:
            if self.page_start is None or self.page_end is None:
                raise ValueError("pdf 청크는 page_start, page_end가 필요하다")
            if self.page_start > self.page_end:
                raise ValueError("page_start > page_end")
        return self


class GenerationInput(Strict):
    """AI 생성 함수의 입력."""

    artifact_id: Id
    kind: ArtifactKind
    chunks: list[Chunk] = Field(min_length=1)
    assignment_brief: str | None = Field(default=None, max_length=4000)  # 과제 안내문 (선택)
    goal: LearningGoal | None = None  # 학습 목표 (선택)


# ──────────────────────────────────────────────────────────────
# 2. LLM 초안 — 개념·레슨·설명 과제
# ──────────────────────────────────────────────────────────────


class QuoteRef(Strict):
    """LLM이 채우는 원문 근거. 위치 정보는 없다."""

    chunk_id: Id
    quote: str = Field(min_length=1, max_length=300)  # 원문 그대로. 서버가 문자열 매칭으로 검증


class LessonStep(Strict):
    """펫이 한 번에 말하는 설명 한 단계."""

    text: str = Field(min_length=1, max_length=400)
    source_index: int = Field(ge=0)  # 이 단계에서 하이라이트할 sources의 인덱스


class Lesson(Strict):
    steps: list[LessonStep] = Field(min_length=1, max_length=8)


class KeyPoint(Strict):
    """채점 루브릭의 핵심 포인트 하나."""

    id: Id
    statement: str = Field(min_length=1, max_length=300)
    weight: int = Field(default=1, ge=1, le=3)
    source_index: int = Field(ge=0)


class Misconception(Strict):
    """사용자가 흔히 할 법한 오해. 답변에서 발견되면 감점."""

    id: Id
    statement: str = Field(min_length=1, max_length=300)


class ExplainTask(Strict):
    """사용자가 펫에게 설명할 과제와 채점 기준."""

    prompt: str = Field(min_length=1, max_length=300)  # 펫의 요청 문장
    key_points: list[KeyPoint] = Field(min_length=3, max_length=5)
    misconceptions: list[Misconception] = Field(default_factory=list, max_length=3)

    @model_validator(mode="after")
    def _unique_ids(self) -> ExplainTask:
        ids = [kp.id for kp in self.key_points] + [m.id for m in self.misconceptions]
        if len(ids) != len(set(ids)):
            raise ValueError("key_points / misconceptions의 id가 중복된다")
        return self


class ConceptDraft(Strict):
    """LLM이 생성하는 개념 하나."""

    concept_id: Id
    order: int = Field(ge=1)  # 학습 순서 (MVP: 원문 순서)
    title: str = Field(min_length=1, max_length=100)
    summary: str = Field(min_length=1, max_length=200)  # 진행 바, 결과 페이지용 한 줄
    sources: list[QuoteRef] = Field(min_length=1, max_length=5)
    lesson: Lesson
    explain_task: ExplainTask

    @model_validator(mode="after")
    def _check_source_index(self) -> ConceptDraft:
        n = len(self.sources)
        indices = [s.source_index for s in self.lesson.steps]
        indices += [kp.source_index for kp in self.explain_task.key_points]
        bad = [i for i in indices if i >= n]
        if bad:
            raise ValueError(f"source_index {bad}가 sources 범위(0~{n - 1})를 벗어난다")
        return self


def _check_concept_list(concepts: list[ConceptDraft]) -> None:
    ids = [c.concept_id for c in concepts]
    orders = [c.order for c in concepts]
    if len(ids) != len(set(ids)):
        raise ValueError("concept_id가 중복된다")
    if len(orders) != len(set(orders)):
        raise ValueError("order가 중복된다")


class GenerationDraft(Strict):
    """AI 생성 함수의 출력. LLM 구조화 출력 스키마로도 쓴다."""

    concepts: list[ConceptDraft] = Field(min_length=1, max_length=15)

    @model_validator(mode="after")
    def _check_concepts(self) -> GenerationDraft:
        _check_concept_list(self.concepts)
        return self


# ──────────────────────────────────────────────────────────────
# 3. 서버 확정본 — 생성 결과 (DB 저장, API 응답의 원본)
# ──────────────────────────────────────────────────────────────


class SourceRef(QuoteRef):
    """서버가 quote를 원문에서 찾은 뒤 위치를 채운 근거."""

    kind: ArtifactKind
    start_line: int | None = Field(default=None, ge=1)  # code
    end_line: int | None = Field(default=None, ge=1)
    page: int | None = Field(default=None, ge=1)  # pdf

    @model_validator(mode="after")
    def _check_location(self) -> SourceRef:
        if self.kind == "code" and (self.start_line is None or self.end_line is None):
            raise ValueError("code 근거는 start_line, end_line이 필요하다")
        if self.kind == "pdf" and self.page is None:
            raise ValueError("pdf 근거는 page가 필요하다")
        return self


class Concept(ConceptDraft):
    """검증을 통과한 개념. sources에 위치가 채워져 있다."""

    sources: list[SourceRef] = Field(min_length=1, max_length=5)


class GenerationResult(Strict):
    artifact_id: Id
    schema_version: str = SCHEMA_VERSION
    concepts: list[Concept] = Field(min_length=1, max_length=15)
    meta: Meta

    @model_validator(mode="after")
    def _check_concepts(self) -> GenerationResult:
        _check_concept_list(self.concepts)
        return self


# ──────────────────────────────────────────────────────────────
# 4. 설명 채점
# ──────────────────────────────────────────────────────────────


class GradeInput(Strict):
    """AI 채점 함수의 입력."""

    concept_id: Id
    explain_task: ExplainTask
    sources: list[SourceRef] = Field(min_length=1)
    user_answer: str = Field(min_length=1, max_length=1500)  # 글자 수 상한 = 길이 편향 완화
    attempt: int = Field(default=1, ge=1)
    previous_follow_up: str | None = None  # 2회차 이상일 때 직전에 펫이 되물은 질문


JudgmentStatus = Literal["covered", "partial", "missing"]


class PointJudgment(Strict):
    """핵심 포인트 하나에 대한 판정."""

    point_id: Id
    status: JudgmentStatus
    evidence: str | None = Field(default=None, max_length=300)  # 사용자 답변에서 그대로 인용

    @model_validator(mode="after")
    def _evidence_required(self) -> PointJudgment:
        if self.status != "missing" and not self.evidence:
            raise ValueError("covered/partial 판정에는 evidence가 필요하다")
        return self


class MisconceptionHit(Strict):
    misconception_id: Id | None = None  # 루브릭에 없는 새 오해면 None
    evidence: str = Field(min_length=1, max_length=300)


class GradeDraft(Strict):
    """AI 채점 함수의 출력. 점수는 없다 (원칙 4번 잠정안, 팀 결정에 따라 변경)."""

    judgments: list[PointJudgment] = Field(min_length=1)
    misconceptions_found: list[MisconceptionHit] = Field(default_factory=list)
    follow_up: str | None = Field(default=None, max_length=300)  # 누락 포인트 하나를 겨냥한 되묻기
    feedback: str = Field(min_length=1, max_length=600)


class GradeResult(Strict):
    """서버가 evidence를 검증하고 점수를 계산한 최종 결과.

    서버 처리 규칙
    - evidence가 user_answer에 실제로 없으면 그 판정은 missing으로 내린다 (downgraded=True).
    - judgments는 explain_task.key_points와 정확히 1:1이어야 한다. 빠진 포인트는 missing.
    - score = Σ weight × (covered 1 / partial 0.5 / missing 0) ÷ Σ weight − 오해 1개당 감점, 0~1로 자름.
    """

    concept_id: Id
    attempt: int = Field(ge=1)
    judgments: list[PointJudgment] = Field(min_length=1)
    downgraded_point_ids: list[Id] = Field(default_factory=list)
    misconceptions_found: list[MisconceptionHit] = Field(default_factory=list)
    score: float = Field(ge=0.0, le=1.0)
    passed: bool
    follow_up: str | None = None
    feedback: str
    meta: Meta


# ──────────────────────────────────────────────────────────────
# 5. AI 모듈 인터페이스 (합의 사항 4번)
# ──────────────────────────────────────────────────────────────


class AIService(Protocol):
    """백엔드가 호출하는 AI 모듈의 함수 시그니처.

    - generate: 업로드 후 백그라운드에서 호출. 목표 시간 문서당 120초 이내.
    - grade   : 사용자가 설명을 제출할 때 동기 호출. 목표 응답 시간은 팀에서 합의.
    - 실패 시 예외를 던진다 (예외 종류는 팀에서 합의: LLMTimeout, InvalidOutput 등).
    """

    def generate(self, inp: GenerationInput) -> GenerationDraft: ...

    def grade(self, inp: GradeInput) -> GradeDraft: ...


# ──────────────────────────────────────────────────────────────
# JSON Schema 내보내기:  python models.py  →  jsonschema/*.json
# (LLM 구조화 출력에 넘기거나, 다른 언어 쪽에서 참고할 때 사용)
# ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json
    from pathlib import Path

    out = Path(__file__).parent / "jsonschema"
    out.mkdir(exist_ok=True)
    for model in (GenerationInput, GenerationDraft, GenerationResult, GradeInput, GradeDraft, GradeResult):
        path = out / f"{model.__name__}.json"
        path.write_text(json.dumps(model.model_json_schema(), ensure_ascii=False, indent=2), encoding="utf-8")
        print("wrote", path)
