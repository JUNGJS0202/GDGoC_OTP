"""OTP 펫 학습 서비스 — AI 경계 데이터 모델 (스키마 원본)

앞으로 말하는 모델은 하나의 class를 의미합니다. 모델이 다른 모델 아래에 사용될 수 있으니 참고해주세요.

모델은 서비스 흐름의 단계에 따라 다섯 구역으로 나뉜다.
  1. 입력              : 업로드 시점에 백엔드가 AI에게 넘기는 재료                 GenerationInput, Chunk
  2. LLM 초안          : AI가 업로드 시점에 백엔드로 보내는 것 (설명 + 채점 기준)   GenerationDraft 외
  3. 서버 확정본        : 백엔드가 초안을 검증하고 원문 위치를 채운 결과             GenerationResult 외
  4. 설명 채점          : 유저가 설명할 때마다 오가는 채점 재료·응답·결과            GradeInput, GradeDraft, GradeResult
  5. AI 모듈 인터페이스 : 백엔드가 호출하고 AI가 구현하는 함수                       AIService


"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = "0.1.0"


# ──────────────────────────────────────────────────────────────
# 공통 — 모든 구역이 함께 쓰는 기본 설정과 타입
# ──────────────────────────────────────────────────────────────


class Strict(BaseModel):
    """모든 모델이 상속하는 기본 모델.

    타입 자동 변환(예: "1" → 1)과 정의되지 않은 필드를 거부한다.
    """

    model_config = ConfigDict(strict=True, extra="forbid")


Id = Annotated[str, Field(min_length=1, max_length=64)]  # 각종 id 문자열 (1~64자)
ArtifactKind = Literal["code", "pdf"]  # 과제물 종류: 코드 파일 / PDF 보고서
LearningGoal = Literal["overview", "explain", "exam"]  # 유저가 고른 학습 목표: 흐름만 이해 / 설명할 수 있게 / 시험 대비


class Meta(Strict):
    """결과가 어떤 LLM과 어떤 프롬프트로 만들어졌는지 기록.

    이상한 결과가 나왔을 때 원인을 추적하는 데 쓴다.
    """

    model: str  # 사용한 LLM 모델 이름
    prompt_version: str  # 사용한 프롬프트 버전 (예: "gen-v0.1")
    created_at: datetime  # 생성 시각 (UTC)


# ──────────────────────────────────────────────────────────────
# 1. 입력 — 업로드 시점에 백엔드가 AI에게 넘기는 재료
#
#   GenerationInput                      재료 전체 (과제물 하나 + 유저 입력)
#   └── chunks: Chunk[]                  원문을 나눈 섹션 하나
# ──────────────────────────────────────────────────────────────


class Chunk(Strict):
    """원문을 나눈 섹션 하나.

    코드는 함수·클래스, PDF는 제목 기준 섹션(찾지 못하면 페이지) 단위다.
    따로 나눠 보내는 단위가 아니라, 프롬프트에 섹션 표기를 붙이는 재료이자
    LLM이 가리킨 인용을 원본 파일의 위치로 바꾸는 기준이다.
    """

    chunk_id: Id  # 섹션 id. ② QuoteRef.chunk_id가 이 값을 가리킴
    kind: ArtifactKind  # 이 섹션이 코드인지 PDF인지
    title: str = Field(min_length=1, max_length=200)  # 섹션 이름 (함수 이름 또는 섹션 제목)
    text: str = Field(min_length=1)  # 섹션 원문. 서버가 인용을 찾을 때 이 텍스트에서 찾음
    language: str | None = None  # 프로그래밍 언어 (code 전용, 예: "python")
    start_line: int | None = Field(default=None, ge=1)  # 섹션 시작 줄, 원본 파일 기준 (code 전용)
    end_line: int | None = Field(default=None, ge=1)  # 섹션 끝 줄 (code 전용)
    page_start: int | None = Field(default=None, ge=1)  # 섹션 시작 페이지 (pdf 전용)
    page_end: int | None = Field(default=None, ge=1)  # 섹션 끝 페이지 (pdf 전용)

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
    """업로드 시점에 백엔드가 AI에게 넘기는 재료 전체.

    과제물 하나의 모든 섹션과, 유저가 함께 입력한 정보를 담는다.
    """

    artifact_id: Id  # 업로드한 과제물의 id
    kind: ArtifactKind  # 과제물 종류
    chunks: list[Chunk] = Field(min_length=1)  # 과제물 전체를 나눈 섹션들, 원문 순서대로
    assignment_brief: str | None = Field(default=None, max_length=4000)  # 유저가 붙여넣은 과제 안내문 (선택)
    goal: LearningGoal | None = None  # 유저가 고른 학습 목표 (선택)


# ──────────────────────────────────────────────────────────────
# 2. LLM 초안 — AI가 업로드 시점에 백엔드로 보내는 것 (설명 + 채점 기준)
#
#   GenerationDraft                      응답 전체
#   └── concepts: ConceptDraft[]         개념 하나 (설명 + 채점 기준 묶음)
#       ├── sources: QuoteRef[]          이 개념의 원문 근거들 (아래 둘이 번호로 가리킴)
#       ├── lesson_steps: LessonStep[]   유저에게 설명할 문단 하나
#       └── explain_task: ExplainTask    유저에게 할 설명 요청 + 채점 기준 묶음
#           └── key_points: KeyPoint[]   한 설명의 여러 채점 기준 중 하나
# ──────────────────────────────────────────────────────────────


class QuoteRef(Strict):
    """원문 근거 하나.

    원문의 어느 섹션(chunk_id)에서 어떤 문장(quote)을 근거로 삼았는지 나타낸다.
    위치(줄 번호, 페이지)는 LLM이 아니라 서버가 quote를 찾아서 나중에 채운다.
    """

    chunk_id: Id  # 근거가 있는 섹션의 id (① 입력의 Chunk.chunk_id)
    quote: str = Field(min_length=1, max_length=300)  # 그 섹션 원문을 한 글자도 바꾸지 않은 인용. 서버가 문자열 매칭으로 검증


class LessonStep(Strict):
    """유저에게 설명할 문단 하나.

    펫이 한 번에 말하는 분량이다. 여러 개가 순서대로 이어져 개념 하나의 설명이 된다.
    """

    text: str = Field(min_length=1, max_length=400)  # 펫이 말할 설명 문장
    source_index: int = Field(ge=0)  # 이 문단을 말할 때 하이라이트할 근거. 같은 개념 sources 목록의 몇 번째인지 (0부터)


class KeyPoint(Strict):
    """한 설명의 여러 채점 기준 중 하나.

    유저가 펫에게 한 설명에 이 내용이 들어 있는지를 판정하는 데 쓴다.
    """

    id: Id  # 채점 결과에서 이 기준을 가리킬 때 쓰는 id (같은 개념 안에서 중복 금지)
    statement: str = Field(min_length=1, max_length=300)  # 유저 설명에 들어 있어야 할 내용 한 문장
    weight: int = Field(default=1, ge=1, le=3)  # 이 기준의 비중 1~3 (점수 규칙은 팀 결정 대기)
    source_index: int = Field(ge=0)  # 이 기준의 근거. 같은 개념 sources 목록의 몇 번째인지. 유저가 놓쳤을 때 원문 위치를 보여주는 데 씀


class ExplainTask(Strict):
    """유저에게 할 설명 요청과, 그 설명을 채점할 기준 묶음.

    개념 하나에 하나씩 있다. ④ 설명 채점 때 이 내용이 그대로 채점 입력으로 들어간다.
    """

    prompt: str = Field(min_length=1, max_length=300)  # 펫이 유저에게 하는 설명 요청 문장 (예: "fact(3)이 어떻게 끝나는지 설명해 줄래?")
    key_points: list[KeyPoint] = Field(min_length=3, max_length=5)  # 이 설명의 채점 기준들

    @model_validator(mode="after")
    def _unique_ids(self) -> ExplainTask:
        ids = [kp.id for kp in self.key_points]
        if len(ids) != len(set(ids)):
            raise ValueError("key_points의 id가 중복된다")
        return self


class ConceptDraft(Strict):
    """개념 하나.

    유저에게 설명할 문단들(lesson_steps)과, 유저가 다시 설명할 때 쓸
    설명 요청·채점 기준(explain_task)을 묶은 단위다.
    """

    concept_id: Id  # 개념 id (응답 안에서 중복 금지)
    order: int = Field(ge=1)  # 학습 순서, 1부터 (MVP는 원문 순서)
    title: str = Field(min_length=1, max_length=100)  # 개념 이름 (예: "Recursion")
    summary: str = Field(min_length=1, max_length=200)  # 개념 한 줄 요약. 진행 바, 결과 페이지에 표시
    sources: list[QuoteRef] = Field(min_length=1, max_length=5)  # 이 개념의 원문 근거 목록. lesson_steps와 key_points가 source_index로 가리킴
    lesson_steps: list[LessonStep] = Field(min_length=1, max_length=8)  # 유저에게 설명할 문단들, 순서대로
    explain_task: ExplainTask  # 유저에게 할 설명 요청과 채점 기준

    @model_validator(mode="after")
    def _check_source_index(self) -> ConceptDraft:
        n = len(self.sources)
        indices = [s.source_index for s in self.lesson_steps]
        indices += [kp.source_index for kp in self.explain_task.key_points]
        bad = [i for i in indices if i >= n]
        if bad:
            raise ValueError(f"source_index {bad}가 sources 범위(0~{n - 1})를 벗어난다")
        return self


def _check_concept_list(concepts: list[ConceptDraft]) -> None:
    """응답 전체에서 concept_id와 order가 겹치지 않는지 검사한다 (모델이 아니라 검증 함수)."""
    ids = [c.concept_id for c in concepts]
    orders = [c.order for c in concepts]
    if len(ids) != len(set(ids)):
        raise ValueError("concept_id가 중복된다")
    if len(orders) != len(set(orders)):
        raise ValueError("order가 중복된다")


class GenerationDraft(Strict):
    """AI가 업로드 시점에 백엔드로 보내는 응답 전체.

    개념 목록 하나로 이루어진다. LLM 구조화 출력의 형식을 지정할 때도 이 모델을 쓴다.
    """

    concepts: list[ConceptDraft] = Field(min_length=1, max_length=15)  # 개념 목록

    @model_validator(mode="after")
    def _check_concepts(self) -> GenerationDraft:
        _check_concept_list(self.concepts)
        return self


# ──────────────────────────────────────────────────────────────
# 3. 서버 확정본 — 백엔드가 ② 초안을 검증하고 원문 위치를 채운 결과 (DB 저장, 프론트에 제공)
#
#   GenerationResult                     검증을 마친 생성 결과 전체
#   ├── concepts: Concept[]              검증을 통과한 개념 하나 (② ConceptDraft와 같음)
#   │   ├── sources: SourceRef[]         위치(줄 번호·페이지)가 채워진 원문 근거
#   │   ├── lesson_steps: LessonStep[]   ② 와 동일
#   │   └── explain_task: ExplainTask    ② 와 동일
#   └── meta: Meta                       생성에 쓴 LLM·프롬프트 기록
# ──────────────────────────────────────────────────────────────


class SourceRef(QuoteRef):
    """위치가 채워진 원문 근거 하나.

    ② QuoteRef에 서버가 quote를 원문에서 찾아 줄 번호·페이지를 붙인 것이다.
    프론트는 이 위치로 원문을 하이라이트한다.
    """

    kind: ArtifactKind  # 근거가 코드에 있는지 PDF에 있는지
    start_line: int | None = Field(default=None, ge=1)  # 인용이 시작하는 줄, 원본 파일 기준 (code 전용)
    end_line: int | None = Field(default=None, ge=1)  # 인용이 끝나는 줄 (code 전용)
    page: int | None = Field(default=None, ge=1)  # 인용이 있는 페이지 (pdf 전용)

    @model_validator(mode="after")
    def _check_location(self) -> SourceRef:
        if self.kind == "code" and (self.start_line is None or self.end_line is None):
            raise ValueError("code 근거는 start_line, end_line이 필요하다")
        if self.kind == "pdf" and self.page is None:
            raise ValueError("pdf 근거는 page가 필요하다")
        return self


class Concept(ConceptDraft):
    """검증을 통과한 개념 하나.

    ② ConceptDraft와 같고, sources만 위치가 채워진 SourceRef로 바뀐다.
    """

    sources: list[SourceRef] = Field(min_length=1, max_length=5)  # 위치가 채워진 원문 근거 목록


class GenerationResult(Strict):
    """검증을 마친 생성 결과 전체.

    DB에 저장되고, 프론트가 학습 페이지(설명 문단, 원문 하이라이트, 설명 요청)를 그리는 데 쓴다.
    """

    artifact_id: Id  # 과제물 id
    schema_version: str = SCHEMA_VERSION  # 이 결과를 만든 스키마 버전
    concepts: list[Concept] = Field(min_length=1, max_length=15)  # 검증을 통과한 개념 목록
    meta: Meta  # 생성에 쓴 LLM·프롬프트 기록

    @model_validator(mode="after")
    def _check_concepts(self) -> GenerationResult:
        _check_concept_list(self.concepts)
        return self


# ──────────────────────────────────────────────────────────────
# 4. 설명 채점 — 유저가 설명을 제출할 때마다 오가는 것
#
#   GradeInput                           [백엔드 → AI] 채점 재료 (설명 요청·채점 기준 + 근거 + 유저 설명)
#   GradeDraft                           [AI → 백엔드] AI의 채점 응답
#   └── judgments: PointJudgment[]       채점 기준 하나에 대한 판정
#   GradeResult                          [백엔드 → 프론트] 검증을 마친 최종 채점 결과
#   └── judgments: PointJudgment[]       채점 기준 하나에 대한 판정 (검증 후)
# ──────────────────────────────────────────────────────────────


class GradeInput(Strict):
    """유저가 설명을 제출할 때 백엔드가 AI에게 넘기는 채점 재료.

    개념 하나의 설명 요청·채점 기준(② ExplainTask 그대로)과 원문 근거, 유저의 설명을 담는다.
    """

    concept_id: Id  # 채점할 개념의 id
    explain_task: ExplainTask  # 이 개념의 설명 요청과 채점 기준
    sources: list[SourceRef] = Field(min_length=1)  # 이 개념의 원문 근거 (위치 포함). 채점 기준의 source_index가 가리킴
    user_answer: str = Field(min_length=1, max_length=1500)  # 유저가 펫에게 한 설명. 1500자 상한 (길게 쓸수록 점수가 오르는 편향 완화)
    attempt: int = Field(default=1, ge=1)  # 이 개념에 대한 몇 번째 설명인지 (1부터)
    previous_follow_up: str | None = None  # 2회차 이상일 때, 직전에 펫이 되물었던 질문


JudgmentStatus = Literal["covered", "partial", "missing"]  # 채점 기준 하나에 대한 판정 값: 충족 / 부분 충족 / 누락


class PointJudgment(Strict):
    """채점 기준 하나에 대한 판정.

    유저 설명에 그 채점 기준의 내용이 들어 있는지와, 그렇게 판단한 근거를 담는다.
    """

    point_id: Id  # 판정한 채점 기준의 id (② KeyPoint.id)
    status: JudgmentStatus  # 판정 결과
    evidence: str | None = Field(default=None, max_length=300)  # 판정 근거로 유저 설명에서 그대로 인용한 문장. covered/partial이면 필수, 서버가 문자열 매칭으로 검증

    @model_validator(mode="after")
    def _evidence_required(self) -> PointJudgment:
        if self.status != "missing" and not self.evidence:
            raise ValueError("covered/partial 판정에는 evidence가 필요하다")
        return self


class GradeDraft(Strict):
    """AI가 채점 후 백엔드로 보내는 응답.

    채점 기준별 판정, 펫이 되물을 질문, 피드백을 담는다.
    점수는 없다 (원칙 4번 잠정안, 팀 결정에 따라 변경).
    """

    judgments: list[PointJudgment] = Field(min_length=1)  # 채점 기준별 판정 목록
    follow_up: str | None = Field(default=None, max_length=300)  # 유저가 놓친 채점 기준 하나를 겨냥해 펫이 되물을 질문 (없으면 None)
    feedback: str = Field(min_length=1, max_length=600)  # 유저에게 보여줄 피드백 문장


class GradeResult(Strict):
    """검증을 마친 최종 채점 결과.

    백엔드가 ② 판정을 검증하고 점수를 계산해 만들고, DB에 저장한 뒤 프론트에 보낸다.

    서버 처리 규칙 (원칙 4번 잠정안)
    - evidence가 user_answer에 실제로 없으면 그 판정은 missing으로 내리고 downgraded_point_ids에 기록한다.
    - judgments는 explain_task.key_points와 정확히 1:1이어야 한다. AI가 빠뜨린 기준은 missing으로 채운다.
    - score = Σ weight × (covered 1 / partial 0.5 / missing 0) ÷ Σ weight.
    """

    concept_id: Id  # 채점한 개념의 id
    attempt: int = Field(ge=1)  # 몇 번째 설명이었는지
    judgments: list[PointJudgment] = Field(min_length=1)  # 검증을 마친 채점 기준별 판정 (key_points와 1:1)
    downgraded_point_ids: list[Id] = Field(default_factory=list)  # 근거 인용이 유저 설명에 없어서 missing으로 내린 채점 기준의 id
    score: float = Field(ge=0.0, le=1.0)  # 이해도 점수 0~1
    passed: bool  # 통과 여부 (통과 기준은 팀 결정)
    follow_up: str | None = None  # 펫이 되물을 질문
    feedback: str  # 유저에게 보여줄 피드백
    meta: Meta  # 채점에 쓴 LLM·프롬프트 기록


# ──────────────────────────────────────────────────────────────
# 5. AI 모듈 인터페이스 — 백엔드가 호출하고 AI가 구현하는 함수 (합의 사항 4번)
#
#   AIService
#   ├── generate(GenerationInput) -> GenerationDraft    업로드 시점: 설명 + 채점 기준 생성
#   └── grade(GradeInput) -> GradeDraft                 설명 제출 시점: 유저 설명 채점
# ──────────────────────────────────────────────────────────────


class AIService(Protocol):
    """백엔드와 AI 사이의 창구.

    데이터 양식이 아니라, 백엔드가 호출하고 AI 담당이 구현하는 함수 두 개의 모양이다.
    실패 시 예외를 던진다 (예외 종류는 팀에서 합의: LLMTimeout, InvalidOutput 등).
    """

    # 업로드 시점: 과제물 전체를 받아 설명 + 채점 기준을 생성한다.
    # 백그라운드에서 호출. 목표 시간 문서당 120초 이내.
    def generate(self, inp: GenerationInput) -> GenerationDraft: ...

    # 설명 제출 시점: 유저 설명을 채점한다.
    # 유저가 기다리는 동기 호출. 목표 응답 시간은 팀에서 합의.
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
