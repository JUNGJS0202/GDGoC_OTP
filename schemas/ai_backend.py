"""OTP 펫 학습 서비스 — AI ↔ 백엔드 데이터 규약 (otp_ai 패키지의 실제 입출력)

팀 합의(2026-11-17): 백엔드·프론트가 AI 모듈의 출력 모양에 맞춘다.
이 파일은 ai/otp_ai 가 백엔드에 돌려주는 dict 의 모양을 pydantic 모델로 적은 것이다.
같은 폴더의 models.py 는 그 전의 초안이고, AI 경계는 이 파일이 기준이다.

  - 설명 문서: ai/README.md "데이터 규약" (예시 JSON 포함)
  - 검증: ai/tests/test_schema_contract.py 가 가짜 LLM 으로 만든 실제 출력을 이 모델로 검증한다.
  - 백엔드는 AI 출력을 그대로 DB(JSON 열)에 저장하고, 필요하면 Model.model_validate(dict) 로 검사한다.

모델은 흐름에 따라 일곱 구역으로 나뉜다.
  0. 공통              : 상태 값, 원인 코드, 줄 범위
  1. 원문 (ingest)     : 업로드 파일을 정규화한 원문                       Source
  2. 개념 목록         : extract_concepts / run_job 의 개념                  ExtractResult, Concept
  3. 번들              : 개념 하나의 레슨·루브릭·힌트와 생성 상태             Bundle, BundleState, JobResult
  4. 채점              : grade / make_followup / make_feedback              PointGrade, GradeOutput
  5. 구현 점검         : check_implementation                              ImplCheck
  6. LLM 호출 기록     : LLM(log_hook=...) 이 넘기는 기록                    LLMCallRecord
  7. AI 모듈 인터페이스 : 백엔드가 부르는 함수 모양                          AIModule
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, Protocol, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = "ai-1.5.0"   # ai-1.5.0 루브릭 포인트 core(핵심/디테일), 통과 기준 50/65/80 + ai-1.3.0 v3-2 폴더·압축 입력(Document.path, meta.skipped) + ai-1.4.0 v3-3 검색(BundleState.context) (필드 추가만)


# ──────────────────────────────────────────────────────────────
# 0. 공통 — 상태 값, 원인 코드, 줄 범위
# ──────────────────────────────────────────────────────────────


class Model(BaseModel):
    """모든 모델의 기본. 정의되지 않은 필드를 거부한다(AI 출력이 바뀌면 바로 드러나게).

    AI 출력은 Python dict 이라 줄 범위가 tuple 일 때가 있어 타입 자동 변환은 허용한다(strict 아님).
    """

    model_config = ConfigDict(extra="forbid")


Id = Annotated[str, Field(min_length=1, max_length=64)]   # 각종 id (job 12자리 16진수, 개념 c1.., 포인트 p1..)
Line = Annotated[int, Field(ge=1)]                           # 줄 번호, 1부터. 정규화된 원문(Source.lines) 기준
Range = Annotated[list[Line], Field(min_length=2, max_length=2)]   # [시작, 끝] 양 끝 포함

JobStatus = Literal["queued", "validating", "parsing", "chunking", "extracting", "generating", "ready", "failed"]
BundleStatus = Literal["pending", "generating", "regenerating", "ok", "failed"]
Goal = Literal["flow", "explain", "exam"]               # 학습 목표: 흐름만 이해(50점) / 설명할 수 있게(65점) / 시험 대비(80점)  (ai-1.5.0 전: 50/70/85)
Scope = Literal["solve", "full"]                        # 학습 범위: 과제 해결에 필요한 것만 / 파일 전체
ConceptKind = Literal["todo", "done", "theory", "question"]   # 구현 필요 / 구현됨 / 이론(마크다운 등) / 글 문제 (ai-0.5.0)
Genre = Literal["code", "question", "proof", "lab", "data", "reading", "case", "design", "language", "proposal"]
# ai-0.9.0 과제 유형 (task 개념만): 코드 TODO / 글 문제 일반 / 증명 / 실험 보고서 / 데이터 분석 / 읽기(요약·비평) / 사례 분석 /
# 설계(DB·논리회로·시스템) / 외국어 / 기획서·발표. 가르치는 방식(레슨·루브릭·힌트·점검)이 유형마다 다르다 (otp_ai/genres.py)
Provider = Literal["local", "gpt", "claude", "fake"]   # LLM 공급자: 로컬(OpenAI 호환 서버) / OpenAI / Anthropic / 가짜(테스트)
Role = Literal["task", "prereq"]                        # solve 모드만: 풀어야 할 TODO / 선행 개념
Category = Literal["requirement", "io", "steps", "caution", "concept",
                   "setup", "completeness", "conclusion",
                   "method", "assumption", "interpret", "limit",     # ai-0.12.0 데이터 분석(genre=data): 분석 방법 / 가정 확인 / 결과 해석 / 한계
                   "structure", "result", "error",                   # ai-0.12.0 실험 보고서(genre=lab): 보고서 구성 / 결과·비교 / 오차 분석 (+ conclusion)
                   "claim", "evidence", "accuracy", "evaluation",    # ai-0.13.0 읽기(genre=reading): 핵심 주장 / 근거 / 정확성(왜곡 없음) / 평가
                   "constraint", "rationale",                        # ai-0.14.0 설계(genre=design): 제약·최소화 / 설계 이유 (+ requirement, structure)
                   "coverage", "feasibility", "clarity",             # ai-0.14.0 기획서·발표(genre=proposal): 지침 항목 / 실현 가능성 / 구성·메시지 (+ evidence)
                   "issue", "rule", "application"]                   # ai-0.13.0 사례 분석(genre=case): 쟁점 / 기준 / 적용 (+ conclusion: 근거와 일관된 결론, 방향 무관)   # ai-0.10.0 증명(genre=proof): 가정·기호 / 빠짐없음(기저·모든 경우) / 결론   # task 루브릭 범주: 요구사항 / 입출력 / 핵심 단계 / 주의점
                                                                         # 글 문제(question)는 requirement / concept(핵심 개념) / steps / caution (ai-0.5.0)
PointResult = Literal["met", "partial", "missing"]      # 채점 결과: 1 / 0.5 / 0점
ErrorCode = Literal[
    "E_EMPTY", "E_UNSUPPORTED_TYPE", "E_TOO_LARGE", "E_BINARY", "E_DECODE", "E_IPYNB_INVALID",   # 검증
    "E_PDF_NO_TEXT", "E_PDF_INVALID",                                                       # 검증: PDF (ai-0.6.0)
    "E_OCR_REQUIRED",                                                                       # 검증: 이미지인데 받아쓰기 결과 없음 (ai-0.7.0)
    "E_DATA_INVALID", "E_DATA_TOO_LARGE", "E_OFFICE_INVALID",                               # 검증: 데이터(csv·xlsx)·오피스(docx·pptx) (ai-0.9.0)
    "E_ARCHIVE_INVALID", "E_ARCHIVE_TOO_LARGE", "E_ARCHIVE_ENCRYPTED",                      # 검증: 압축 파일 (ai-1.3.0) — 깨짐·형식 / 폭탄·크기 / 암호
    "E_LLM_UNAVAILABLE", "E_NO_CONCEPTS", "E_NO_BUNDLES",                                         # 생성
    "E_GRADE_FAILED",                                                                             # 채점 (GradeError → 백엔드가 이 코드로 응답)
    "E_INTERNAL",                                                                                 # 예상 못 한 오류
]


def _check_range(r: list[int]) -> None:
    if r[0] > r[1]:
        raise ValueError(f"줄 범위가 뒤집혔다: {r}")


# ──────────────────────────────────────────────────────────────
# 1. 원문 — ingest(raw, filename) 결과. 원문 뷰어와 모든 줄 번호의 기준
#
#   Source
#   ├── documents: Document[]    입력 문서 목록 (지금은 항상 1개). 새 코드는 이것을 쓴다 (ai-0.3.0)
#   │   └── segments: Segment[]  문서 안의 구역 (ipynb 셀, 나중에 PDF 페이지·문제 번호)
#   ├── cells: Cell[] | None     ipynb 셀 → 줄 범위 (호환용, documents와 같은 정보)
#   └── chunks: Chunk[]          함수·클래스·셀 단위 조각
# ──────────────────────────────────────────────────────────────


class Cell(Model):
    """ipynb 셀 하나의 줄 범위. 셀 머리줄(`# %% [cell N: code|markdown]`)부터 셀 끝까지."""

    index: int = Field(ge=1)                     # 셀 번호, 1부터
    type: Literal["code", "markdown"]            # 셀 종류
    start: Line                                  # 머리줄 줄 번호
    end: Line                                    # 셀 마지막 줄


class Chunk(Model):
    """원문을 나눈 조각 하나. 긴 파일의 개념 추출 분할과 번들 원문 범위 계산에 쓴다."""

    kind: Literal["function", "class", "method", "module", "markdown", "window", "text"]   # 조각 종류 (window: 큰 조각을 고정 크기로 자른 것, text: 글 문서의 구역 ai-0.5.0)
    name: str                                    # 함수·클래스 이름 등
    start: Line                                  # 시작 줄
    end: Line                                    # 끝 줄


class Segment(Model):
    """문서 안의 한 구역. 줄 번호는 Source 전체의 전역 번호(양 끝 포함)."""

    type: Literal["code", "text"]                # 코드 / 글 (ipynb 마크다운·raw 셀은 text)
    start: Line                                  # 시작 줄. head 이면 머리줄
    end: Line                                    # 끝 줄
    label: str = ""                              # 표시 이름 ("cell 3", 나중에 "p.4", "문제 1" …)
    index: int | None = None                     # ipynb 셀 번호 (아니면 None)
    head: bool = False                           # start 줄이 머리줄(`# %% [cell N: ...]`)인지. 내용은 start+1부터
    subtype: str = ""                            # 원래 형식의 구역 종류 (ipynb: code | markdown | raw, py: code,
                                                 #  ai-0.5.0: doc_head = 여러 문서의 머리줄 `# === 문서 N: 이름 ===`, problem = 글 문서의 문제 하나)


class Document(Model):
    """입력 문서 하나. 지금은 업로드 파일 하나가 문서 하나다. 여러 문서를 받게 되면 줄 번호를 이어 붙인다."""

    id: Id                                       # "d1", "d2", …
    name: str                                    # 파일 이름
    kind: Literal["code", "text", "data"]        # 코드 파일(.py · .ipynb · 다른 코드 언어) / 글(붙여 넣은 안내문 · .txt · .md ai-0.5.0, .pdf ai-0.6.0,
                                                 #  ai-0.7.0: 이미지·스캔 PDF 받아쓰기 — meta.documents[].source == "ocr", 텍스트 PDF 속 그림은 "[그림 p.N-k]" 줄,
                                                 #  ai-0.9.0: .docx .pptx .tex — source "docx"·"pptx", 슬라이드 머리줄 "[s.N]", 그림 "[그림 k]"·"[그림 s.N-k]")
                                                 #  ai-0.11.0: 받아쓴 쪽(스캔 PDF·이미지)의 교차 확인 — 다시 받아써도 원본과 다를 수 있는 쪽은
                                                 #  "[p.N]" 다음 첫 줄이 "[확인 필요] …" 안내. meta.documents[] 에 ocr_rotations(쪽마다 돌린 각도, 반시계 0·90·180·270),
                                                 #  ocr_agreement(쪽마다 교차 확인 일치율 0~1 또는 null), ocr_retried(다시 받아쓴 쪽 수), ocr_suspect(확인 필요 쪽 번호)
                                                 # / data (ai-0.9.0): .csv .tsv .xlsx(시트마다 문서). 줄은 요약(열·형식·결측·통계)과 앞 20행만.
                                                 #  meta.documents[] 에 source "data", rows, cols, columns[{name, type 수|글|-, missing}], sheet
    lang: str | None = None                      # "python" | "java" | "c" | "cpp" | "javascript" | "typescript" | "tsx" | "go" | "rust" (ai-0.4.0). text면 None
    start: Line                                  # 이 문서의 첫 줄 (전역 번호)
    end: Line                                    # 마지막 줄
    segments: list[Segment] = Field(default_factory=list)
    path: str | None = None                      # ai-1.3.0 폴더·압축 안 상대 경로 ("hw/src/main.c"). 낱개 파일이면 None. 머리줄에도 이 경로


class Source(Model):
    """업로드 파일을 정규화한 원문. 탭→공백 4칸, 줄 끝 공백·제어문자 제거, 2000자 넘는 줄 자름."""

    filename: str                                # 파일 이름 (붙여넣기면 pasted.py, 다른 언어로 추측되면 pasted.java 등)
    kind: Literal["py", "ipynb", "code", "text", "multi"]   # 원문 종류 (호환용). "code" = 파이썬 밖의 코드 언어 (ai-0.4.0, 언어는 documents[].lang)
                                                 # ai-0.5.0: "text" = 글 문서 하나, "multi" = 여러 문서 (documents에서만 되살릴 수 있음)
    lines: list[str]                             # 정규화된 줄 목록. 줄 번호 n = lines[n-1]
    cells: list[Cell] | None = None              # ipynb 셀 매핑 (py면 None, 호환용)
    chunks: list[Chunk] = Field(default_factory=list)   # 조각 목록
    meta: dict[str, Any] = Field(default_factory=dict)  # 디코딩 정보 등 (encoding, nbformat …).
    # ai-1.3.0 폴더·압축 입력이면: skipped[{path, reason}] (reason: skipped_dir hidden system_file binary gitignore too_large unsafe_path
    #  link_or_device nested_archive duplicate too_many_images unsupported_type empty …, 500개까지), n_skipped,
    #  instructions_doc {paths[], confident, candidates[{path, score}], chosen_by?: "student"} (지시문으로 본 문서, 맨 앞에 둠)
                                                 # ai-0.6.0 PDF: meta.pages = [{doc, page, start, end}] (전역 줄 번호, 각 쪽 첫 줄은 머리줄 "[p.N]")
    documents: list[Document] = Field(default_factory=list)   # ai-0.3.0. 예전에 저장한 원문엔 없을 수 있음
                                                 # (otp_ai.Source 로 되살리면 kind·cells 에서 다시 계산)


# ──────────────────────────────────────────────────────────────
# 2. 개념 목록 — extract_concepts(...) 결과 (run_job 에서는 job.extract, job.concepts)
#
#   ExtractResult
#   ├── concepts: Concept[]       학습 순서대로
#   └── todo_sites: TodoSite[]    규칙으로 찾은 TODO 위치
# ──────────────────────────────────────────────────────────────


class TodoSite(Model):
    """규칙으로 찾은 TODO 위치 하나 (solve 모드의 누락 검사 기준)."""

    start: Line                                  # 시작 줄
    end: Line                                    # 끝 줄
    kind: Literal["region", "marker", "stub", "question"]   # START/END 구역 / TODO 주석 / 빈 함수 / 글 문제 (ai-0.5.0, where="문제 N")
    where: str                                   # 감싸는 함수 이름 (예: "FCLayer.backward"), 없으면 "module code"


class Concept(Model):
    """학습 단위 하나. 목록 순서 = 학습 순서 = order."""

    id: Id                                       # "c1", "c2", …
    order: int = Field(ge=1)                     # 학습 순서, 1부터
    name: str = Field(min_length=1, max_length=120)   # 개념 이름 (프론트 표시 이름)
    summary: str = Field(max_length=200)         # 한 줄 요약
    kind: ConceptKind                            # todo / done / theory
    ranges: list[Range] = Field(min_length=1, max_length=4)   # 원문 줄 범위 (최대 4개)
    role: Role | None = None                     # solve 모드만. full 이면 None
    needs: list[Id] = Field(default_factory=list)     # (task) 필요한 선행 개념 id
    used_by: list[Id] = Field(default_factory=list)   # (prereq) 이 개념을 쓰는 task id
    origin: Literal["rule", "split"] | None = None    # 규칙으로 추가된 TODO 개념 / 함수별로 나뉜 개념
    genre: Genre | None = None                   # ai-0.9.0. solve 모드의 task만: todo → "code", 글 문제 → 추출 호출이 판별(없으면 규칙, 그래도 없으면 "question")
    ops: list[str] | None = None                 # ai-0.12.0. genre data·lab만: 이 문항이 요구하는 계산 (예: "ols(y=score, x=[hours])",
                                                 #  "error(col=4*pi^2*L/T^2, true=9.80)"). 우리 코드가 계산해 Rubric.calc로 붙인다

    @model_validator(mode="after")
    def _check(self) -> Concept:
        for r in self.ranges:
            _check_range(r)
        if self.role == "task" and self.kind not in ("todo", "question"):
            raise ValueError("task 개념의 kind는 todo 또는 question이어야 한다")
        return self


class ExtractResult(Model):
    """개념 추출 결과 전체."""

    concepts: list[Concept] = Field(min_length=1)     # 개념 목록, 학습 순서대로
    title: str | None = None                     # 과제 제목 (LLM이 지은 것). 없으면 파일명을 쓴다
    scope: Scope                                 # 실제로 적용된 범위 (solve 요청이어도 TODO가 없으면 full)
    note: str | None = None                      # 범위가 바뀐 이유 등 화면 안내 문구
    todo_sites: list[TodoSite] = Field(default_factory=list)   # 규칙으로 찾은 TODO 위치
    rule_added: int = Field(default=0, ge=0)     # LLM이 놓쳐 규칙으로 추가한 TODO 개념 수

    @model_validator(mode="after")
    def _check(self) -> ExtractResult:
        ids = [c.id for c in self.concepts]
        if len(ids) != len(set(ids)):
            raise ValueError("개념 id가 중복된다")
        if [c.order for c in self.concepts] != list(range(1, len(ids) + 1)):
            raise ValueError("order가 목록 순서(1부터)와 다르다")
        known = set(ids)
        bad = [x for c in self.concepts for x in c.needs + c.used_by if x not in known]
        if bad:
            raise ValueError(f"needs/used_by가 없는 개념을 가리킨다: {bad}")
        return self


# ──────────────────────────────────────────────────────────────
# 3. 번들 — generate_bundle(...) 결과와 개념별 생성 상태 (run_job 에서는 job.bundles[cid])
#
#   Bundle
#   ├── lesson: Lesson
#   │   └── blocks: Block[]          블록 타입별 모양은 아래 12종 (ai-0.10.0: strategy·goals 추가)
#   ├── rubric: Rubric
#   │   └── points: RubricPoint[]    채점 기준 (채점 전까지 화면에 숨김)
#   └── hints: str[]
# ──────────────────────────────────────────────────────────────


class TextBlock(Model):
    """글 하나로 된 블록. LLM이 만든 글이므로 화면에는 textContent(마크다운은 정화 후)로 넣는다."""

    type: Literal["explain", "pitfall", "check", "requirement", "link", "strategy"]
    # explain: 설명 문단(마크다운, 수식 $…$) / pitfall: 주의할 점 / check: 스스로 확인할 질문
    # requirement: (task) TODO가 요구하는 것 / link: (prereq) 어느 TODO에서 어떻게 쓰이는지
    # strategy (ai-0.10.0, 증명): 어떤 증명법을 왜 쓰는지
    text: str


class CodeRefBlock(Model):
    """원문 줄을 강조해 보여 주는 블록. 코드 텍스트는 LLM이 쓰지 않고 화면이 원문에서 가져온다."""

    type: Literal["code_ref"]
    file: str | None = None                      # 파일 이름 (단일 파일이면 None)
    lines: Range                                 # 강조할 줄 범위
    note: str = ""                               # 설명 한 줄


class MathBlock(Model):
    """수식 블록."""

    type: Literal["math"]
    latex: str                                   # LaTeX (앞뒤 $ 없음)


class IoRow(Model):
    """입출력 표의 한 행. 값이 없으면 빈 문자열."""

    name: str = ""
    type: str = ""
    shape: str = ""
    desc: str = ""


class IoBlock(Model):
    """(task) 입출력 표."""

    type: Literal["io"]
    inputs: list[IoRow] = Field(default_factory=list, max_length=8)
    outputs: list[IoRow] = Field(default_factory=list, max_length=8)
    note: str = ""                               # 경계 조건 등


class ToolItem(Model):
    """쓸 수 있는 함수·선행 개념 하나."""

    name: str
    why: str = ""


class ToolsBlock(Model):
    """(task) 쓸 수 있는 도구 목록."""

    type: Literal["tools"]
    items: list[ToolItem] = Field(default_factory=list, max_length=8)
    text: str = ""


class ApproachBlock(Model):
    """(task) 풀이 방향 단계 (자연어, 코드 없음). goals (ai-0.10.0, 증명): '무엇을' 보여야 하는지 목록 (식 변형 없음)."""

    type: Literal["approach", "goals"]
    steps: list[str] = Field(min_length=1, max_length=8)


Block = Annotated[Union[TextBlock, CodeRefBlock, MathBlock, IoBlock, ToolsBlock, ApproachBlock],
                  Field(discriminator="type")]


class Lesson(Model):
    """개념 하나의 레슨."""

    concept_id: Id                               # 개념 id
    title: str                                   # 레슨 제목
    blocks: list[Block] = Field(min_length=1)    # 레슨 본문, 순서대로


class RubricPoint(Model):
    """채점 기준 하나."""

    id: Id                                       # "p1", "p2", … (개념 안에서)
    text: str                                    # 학생 설명에 들어 있어야 할 내용 한 문장
    lines: Range                                 # 근거 원문 줄 (누락 시 원문 위치를 보여 주는 데 씀)
    category: Category | None = None             # task 루브릭만
    basis: Literal["source", "general"] | None = None   # ai-0.5.0 글 문제만: source = 원문 줄이 근거, general = 원문 밖 일반 지식
                                                 # (general이면 lines는 문제 진술 범위에 묶어 둔 값. 화면은 "일반 지식"으로 표시)
    core: bool | None = None                     # ai-1.5.0 핵심(true) / 디테일(false). 루브릭마다 1~2개(절반 이하)가 true.
                                                 # None = 예전 루브릭 → 동등 배점


class CalcValue(Model):
    label: str                                   # 값 이름 (예: "계수 hours", "R²", "p (Welch)", "상대 오차(%)")
    value: float


class CalcResult(Model):
    """ai-0.12.0: 데이터 분석·실험 보고서 문항의 계산 결과 하나 (otp_ai.stats). 채점·답안 점검에만 쓰고 레슨에는 쓰지 않는다."""

    op: str                                      # describe | group_mean | pearson | spearman | ols | ttest | paired_t | chi2 | error (계산 실패면 원래 연산 문자열)
    args: dict[str, Any] = Field(default_factory=dict)
    values: list[CalcValue] = Field(default_factory=list)
    text: str | None = None                      # 사람이 읽는 요약 (채점 프롬프트에 들어감)
    table: str | None = None                     # 계산에 쓴 데이터 문서 이름
    error: str | None = None                     # 계산하지 못한 이유 (열 이름이 없음 등)


class VerifyValue(Model):
    label: str                                   # 영어 이름 (distance_m, prob, roots …)
    value: float


class VerifyRun(Model):
    ok: bool
    stage: str | None = None                     # 실패 단계: static | sandbox | timeout | memory | output | crash | unavailable
    error: str | None = None
    ms: int = 0


class VerifyResult(Model):
    """ai-1.2.0 (v3-1): 계산 글 문제의 검산. LLM이 문제 글만 보고 쓴 코드 둘을 격리 실행기에서 돌려 값이 맞을 때만 ok.
    학생에게 보여 주지 않음(정답). ok가 False면 점검에 쓰지 않음(기록만)."""

    ok: bool
    values: list[VerifyValue] = Field(default_factory=list)
    labels: dict[str, str] = Field(default_factory=dict)    # 이름 → 뜻(단위), 학생 값 뽑기에 씀
    code: str | None = None
    code2: str | None = None
    runs: list[VerifyRun] = Field(default_factory=list)


class Rubric(Model):
    """개념 하나의 설명 과제와 채점 기준."""

    concept_id: Id                               # 개념 id
    task: str                                    # 설명하기 화면에 보여 줄 과제 문구 (프론트의 explain_task.prompt)
    points: list[RubricPoint] = Field(min_length=2, max_length=7)   # full 2~6개, task 3~7개, prereq 2~6개 (검증 강도 normal)
    misconceptions: list[str] = Field(default_factory=list, max_length=3)   # 흔한 오해
    calc: list[CalcResult] | None = None         # ai-0.12.0 genre data·lab: 우리 코드가 데이터로 계산한 결과 (학생에게 보여 주지 않음)
    verify: VerifyResult | None = None           # ai-1.2.0 genre question: 검산 (학생에게 보여 주지 않음)

    @model_validator(mode="after")
    def _check(self) -> Rubric:
        ids = [p.id for p in self.points]
        if len(ids) != len(set(ids)):
            raise ValueError("루브릭 포인트 id가 중복된다")
        for p in self.points:
            _check_range(p.lines)
        return self


class BundleContext(Model):
    """ai-1.4.0 번들을 만들 때 검색(RAG)으로 함께 넣은 원문 조각 하나."""

    path: str                                    # 문서 경로(또는 이름)
    lines: Range                                 # 전역 줄 범위


class Bundle(Model):
    """generate_bundle 이 돌려주는 번들 (성공 시)."""

    lesson: Lesson
    rubric: Rubric
    hints: list[str] = Field(default_factory=list, max_length=3)   # todo 개념의 단계별 힌트 (task는 방향/도구/의사코드 3개)
    context: list[BundleContext] = Field(default_factory=list)     # ai-1.4.0 검색으로 함께 본 원문 조각 (검색을 안 쓰면 키가 없음)


class BundleState(Model):
    """개념 하나의 번들 생성 상태 (run_job 의 job.bundles[cid], on_bundle 콜백)."""

    concept_id: Id
    status: BundleStatus                         # pending → generating → ok / regenerating → ok / failed
    lesson: Lesson | None = None                 # ok일 때만
    rubric: Rubric | None = None                 # ok일 때만
    hints: list[str] = Field(default_factory=list)
    attempts: int = Field(default=0, ge=0)       # 생성 시도 횟수 (첫 생성 포함, 최대 1 + OTP_MAX_REGEN)
    fail_reason: list[str] | None = None         # failed일 때 마지막 반려 사유
    ready_at: float | None = None                # ok가 된 시각 (유닉스 초)
    context: list[BundleContext] = Field(default_factory=list)   # ai-1.4.0 검색으로 함께 본 원문 조각 (화면 "참고한 곳"). 검색을 안 쓴 입력이면 []

    @model_validator(mode="after")
    def _check(self) -> BundleState:
        if self.status == "ok" and (self.lesson is None or self.rubric is None):
            raise ValueError("ok 번들에는 lesson과 rubric이 있어야 한다")
        return self


class AttemptRecord(Model):
    """번들 생성 시도 하나 (on_attempt 콜백, job.attempt_log). 디버깅·평가용."""

    concept_id: Id
    attempt: int = Field(ge=1)                   # 몇 번째 시도인지
    verdict: Literal["ok", "reject"]             # 통과 / 반려
    reasons: list[str]                           # 반려 사유
    absorbed: list[str]                          # 흡수(자동 보정) 내역
    raw: str                                     # LLM 출력 원문


class JobResult(Model):
    """run_job 결과 전체. dataclasses.asdict(job) 를 검증한다."""

    job_id: Id
    status: JobStatus
    error_code: ErrorCode | None = None
    error_message: str | None = None
    title: str | None = None                     # 과제 제목 (프론트 표시). 없으면 filename
    provider: Provider | None = None             # ai-0.3.0. 이 job을 처리한 LLM 공급자. 채점·질문도 같은 공급자로 부른다
    model: str | None = None                     # ai-0.3.0. 그 공급자의 모델 이름 (예: "strata", "claude-opus-5-5")
    source: Source | None = None
    extract: ExtractResult | None = None
    concepts: list[Concept] = Field(default_factory=list)
    bundles: dict[str, BundleState] = Field(default_factory=dict)
    attempt_log: list[AttemptRecord] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)   # 개념 추출 중 안내
    input_note: str | None = None                # ai-0.8.0. 긴 입력을 외부 API 대신 로컬로 바꿔 처리했다는 안내였으나,
                                                 #  v2(ai_v2)에서 로컬 전환을 없애 항상 None. 호환 때문에 남김
    started_at: float
    finished_at: float | None = None

    @model_validator(mode="after")
    def _check(self) -> JobResult:
        if self.status == "failed" and not self.error_code:
            raise ValueError("failed job에는 error_code가 있어야 한다")
        if self.status == "ready" and not any(b.status == "ok" for b in self.bundles.values()):
            raise ValueError("ready job에는 ok 번들이 하나 이상 있어야 한다")
        return self


# ──────────────────────────────────────────────────────────────
# 4. 채점 — grade(...) → (points, absorbed, misconceptions)
#    점수 compute_score(points, hints_used): 0~100, (핵심 묶음 평균 × CORE_SHARE + 디테일 묶음 평균 × (1 − CORE_SHARE)) × 100 − 힌트당 10점
#      (ai-1.5.0. core 표시가 없거나 한쪽 묶음이 비면 포인트 평균 × 100 — 예전과 같음)
#    통과 passed(score, goal) · 추가 질문 make_followup(...) → str · 피드백 make_feedback(...) → str
# ──────────────────────────────────────────────────────────────


class PointGrade(Model):
    """루브릭 포인트 하나의 판정. 루브릭 포인트와 1:1 (빠진 포인트는 missing으로 채움)."""

    id: Id                                       # 루브릭 포인트 id
    result: PointResult                          # met / partial / missing
    core: bool | None = None                     # ai-1.5.0 루브릭 포인트의 core를 그대로 옮긴 값 (compute_score 배점용)
    reason: str = Field(max_length=400)          # 판정 근거 한 문장 (merge_rounds·코드만 상한이 꼬리말을 붙일 수 있음)


class GradeOutput(Model):
    """grade() 의 세 반환값을 묶은 모양 (백엔드 저장용)."""

    points: list[PointGrade] = Field(min_length=1)
    absorbed: list[str] = Field(default_factory=list)       # 채점 출력 보정 내역 (id_by_position, code_only_cap 등)
    misconceptions: list[str] = Field(default_factory=list, max_length=3)   # 학생이 말한 흔한 오해


# ──────────────────────────────────────────────────────────────
# 5. 구현 점검 — check_implementation(...) 결과 (solve 모드, 점수 없음)
# ──────────────────────────────────────────────────────────────


class ImplItem(Model):
    """루브릭 포인트를 체크리스트로 본 항목 하나."""

    id: Id
    category: Category | None = None
    text: str                                    # 루브릭 포인트 문장
    status: Literal["ok", "issue", "unknown"]
    comment: str = ""
    severity: Literal["major", "minor"] | None = None   # ai-0.15.0 글 답안 점검의 issue 항목만: major(핵심)·minor(사소). 구현 점검은 None


class ImplIssue(Model):
    """체크리스트 밖 문제 하나."""

    line: int | None = None                      # 제출 코드 기준 줄 (모르면 None)
    text: str


class ImplImports(Model):
    """구현 점검의 import·이름 검사 (ai-0.4.0). 원문 파일의 import는 AI 점검 프롬프트에도 들어간다."""

    checked: bool                                # 이름 검사를 했는지 (파이썬만. 문법 오류·`import *`·다른 언어면 False)
    file_imports: list[str] = Field(default_factory=list)   # 원문 파일의 import/#include/use 문
    used_imports: list[str] = Field(default_factory=list)   # 그중 제출 코드가 실제로 쓰는 것
    undefined: list[str] = Field(default_factory=list)      # 원문·제출 코드·내장 어디에도 없는 이름 (실행하면 NameError)
    note: str | None = None                      # checked=False 인 이유


class ImplCheck(Model):
    """구현 점검 결과."""

    syntax_ok: bool | None                       # 로컬 문법 검사 (실행 안 함). None = 이 언어는 문법 검사를 하지 않음 (ai-0.4.0)
    syntax: str                                  # 문법 검사 설명
    imports: ImplImports | None = None           # ai-0.4.0. undefined가 있으면 issues 맨 앞에 안내가 들어가고 looks_correct는 needs_work로
    items: list[ImplItem]
    issues: list[ImplIssue] = Field(default_factory=list, max_length=5)
    verdict: Literal["looks_correct", "needs_work", "incomplete"]
    next_step: str = ""                          # 다음에 할 일 (코드 없음)
    llm_ok: bool                                 # False면 LLM 점검 실패, 문법 검사만 유효
    files: list[ImplFile] = Field(default_factory=list)   # ai-1.3.0 폴더로 낸 제출 (check_implementation(files=))의 파일별 짝


class ImplFile(Model):
    """ai-1.3.0 폴더 제출 파일 하나와 원문의 짝: todo = TODO가 있는 원문 파일(점검 대상), changed = 원문에 있는 다른 파일,
    new = 원문에 없는 새 파일(근거로만)."""

    path: str
    status: Literal["todo", "changed", "new"]


class CheckItem(Model):
    """제출물의 결정적 점검 하나 (LLM 없이, ai-0.9.0). 예: 분량 요구, 증명 형식·목표 언어 (ai-0.10.0), (예정) DDL 파싱·데이터 수치."""

    id: str                                      # nonempty, length_chars, length_words, length_sentences, … / ai-0.10.0: proof_method,
                                                 # proof_base, proof_hyp, proof_step, proof_contra, proof_contrapos, proof_conclusion, target_lang
                                                 # ai-0.12.0: data_numbers(학생 수치 ↔ 계산 결과, 값 이름만 알려 줌), lab_sections, lab_sigfigs,
                                                 #  lab_units, lab_error_source
                                                 # ai-0.13.0: grounding_numbers(원문에 없는 수), grounding_quotes(원문에 없는 인용),
                                                 #  grounding_sentences(원문과 겹치지 않는 문장, ok=None), case_facts(사례 사실 인용, ok=True|None)
                                                 # ai-0.14.0: ddl_parse, ddl_pk(기본 키 없음), ddl_fk(없는 테이블·열 참조), logic_expr(Σm/∏M 명세와 식 검산), logic_seq·logic_selfstart(카운터 세는 순서·자가 시작), fsm_reset(요구한 리셋 상태),
                                                 #  outline_items(지침 항목 ↔ 초안 제목)
                                                 # ai-1.2.0: calc_verify(학생 최종 값 ↔ 검산 값, 값 이름만 알려 줌. ok=None이면 값을 못 찾음)
    ok: bool | None                              # None = 확인할 수 없음
    text: str


class SubmissionIssue(Model):
    quote: str | None = None                     # 학생 답안에서 문제가 있는 부분 (답안에 실제로 있는 글만)
    text: str
    type: Literal["grammar", "vocabulary", "spelling", "meaning", "style", "logic",   # ai-0.10.0 (외국어 오류 종류 등)
                  "number", "interpretation", "method", "assumption",               # ai-0.12.0 데이터 분석
                  "structure", "error", "unit", "conclusion",                        # ai-0.12.0 실험 보고서
                  "distortion", "omission", "citation", "evidence", "issue", "rule",   # ai-0.13.0 읽기·사례
                  "requirement", "constraint", "normalization", "coverage", "feasibility", "clarity"] | None = None   # ai-0.14.0 설계·기획서
    severity: Literal["major", "minor"] = "major"   # ai-0.15.0 핵심(답이 틀리거나 요구가 빠짐) / 사소(더 낫게 할 점). 모르면 major


class ProofStep(Model):
    """(ai-0.10.0, 증명) 문제가 있는 단계 하나. 학생 답안을 줄(줄이 2개 이하면 문장)로 나눈 번호."""

    n: int = Field(ge=1)                         # 단계 번호 (1부터)
    quote: str                                   # 그 단계의 학생 글 (앞 60자)
    status: Literal["gap", "wrong"]              # 비약(근거 없이 넘어감) / 틀린 추론
    comment: str
    severity: Literal["major", "minor"] = "major"   # ai-0.15.0 wrong은 항상 major, gap은 모델이 매김


class SubmissionCheck(Model):
    """글 답안(초안) 점검 결과 (ai-0.9.0). 코드 과제(genre=code)는 ImplCheck. 점수 없음, 정답을 주지 않음."""

    checker: Genre                               # 점검한 유형 (프로파일이 아직 없는 유형은 question으로 점검)
    deterministic: list[CheckItem] = Field(default_factory=list)   # 결정적 점검. ok=False가 있으면 verdict는 looks_correct가 될 수 없음
    items: list[ImplItem]                        # 루브릭 포인트별 판정 (구현 점검과 같은 모양). text는 포인트 문장이 아니라 "핵심 개념 2" 같은 이름
                                                 #  (루브릭 = 답의 핵심이라 보여 주지 않음). 못 갖춘 항목의 comment·issues·next_step은 답을 옮긴 문장을 걸러 냄
    issues: list[SubmissionIssue] = Field(default_factory=list, max_length=5)
    steps: list[ProofStep] = Field(default_factory=list, max_length=5)   # ai-0.10.0 증명만. 있으면 verdict는 looks_correct가 될 수 없음
    verdict: Literal["looks_correct", "needs_work", "incomplete"]       # ai-0.15.0 한 규칙: major(결정적 점검 미달·major 항목·이슈·단계)가 없으면
                                                 #  looks_correct, 있으면 needs_work(모델이 incomplete라 하면 incomplete). 외국어 목표 언어 미달·빈 답은 incomplete
    next_step: str | None = None
    llm_ok: bool


# ──────────────────────────────────────────────────────────────
# 5-2. 학생 요청 (ai-1.1.0, v3-0) — 번들 다시 만들기 · 질문 답 다시 보기 · 채점·점검 이의 제기
#      공통: 학생 지적이 틀리면 바꾸지 않는다. 횟수 제한·판 저장·기록은 백엔드가 한다 (ai/README "v3 변경 사항 1").
# ──────────────────────────────────────────────────────────────

RegenReason = Literal["too_hard", "too_long", "off_topic", "wrong", "leak", "different", "hint_bad", "retry_failed"]
ReviewReason = Literal["wrong", "unclear", "not_answered"]
AppealReason = Literal["covered", "not_required", "wrong_claim"]


class Evidence(Model):
    """판정 근거 하나 (ai-1.2.0). ref: 원문 줄 "L12" · 학생 답안 줄 "A3" · "general"(일반 지식). verified: 인용이 실제 글에 있음(우리 코드가 대조)."""

    ref: str
    quote: str
    verified: bool


class ClaimJudgement(Model):
    """학생 주장 하나의 중립 판정 (ai-1.2.0, v3-0b). 말투를 걷어 낸 주장을 누가 썼는지 숨기고 근거 먼저 판정한 결과.
    favors: material(지금 내용이 맞음) · student(학생 지적이 맞음) · both(둘 다 맞거나 일부만) · neither(둘 다 틀림) · unclear(정할 수 없음 → 바꾸지 않음)"""

    claim: str                                   # 중립 평서문으로 바꾼 학생 주장
    target: str | None = None                    # 주장과 어긋나는 자료 문장 (없으면 None → 주장 하나만 판정)
    part: str | None = None                      # lesson | rubric | hints | answer | finding
    favors: Literal["material", "student", "both", "neither", "unclear"]
    evidence: list[Evidence] = Field(default_factory=list)
    correct: str = ""                            # 맞는 내용 한 문장
    why: str = ""                                # 학생에게 보여 줄 이유 ('진술 1·2'는 '말씀하신 내용·지금 내용'으로 바꿈)


class RegenResult(Model):
    """regenerate_bundle 결과. kept_previous면 bundle은 이전 판 그대로 (요청대로 안 바뀌었거나 '틀림' 지적이 인정되지 않음)."""

    bundle: dict[str, Any] | None                # 새 판 또는 이전 판 {lesson, rubric, hints} (retry_failed 실패면 None)
    changed: list[Literal["lesson", "rubric", "hints"]] = Field(default_factory=list)
    kept_previous: bool
    verdict: Literal["confirmed", "rejected"] | None = None   # 'wrong'일 때 판정 (원문과 대조해 실제로 틀렸는가)
    reason: str | None = None                    # 판정 이유 (rejected면 학생에게 보여 줄 설명)
    checks: dict[str, bool] = Field(default_factory=dict)     # 이유별 결정적 비교 (too_long: 글자 수 ≤ 75% 등)
    attempts: int = 0
    reasons: list[RegenReason] = Field(default_factory=list)
    message: str | None = None
    claims: list[ClaimJudgement] = Field(default_factory=list)   # ai-1.2.0 주장별 판정 (근거·이유)


class ReviewResult(Model):
    """review_answer 결과. verdict None = 재검토 실패 (횟수에 세지 않음)."""

    verdict: Literal["kept", "corrected", "clarified"] | None
    answer: str
    changed: list[str] = Field(default_factory=list)          # corrected일 때 바뀐 점
    claims: list[ClaimJudgement] = Field(default_factory=list)   # ai-1.2.0 주장별 판정 (근거·이유)


class AppealResult(Model):
    """appeal 결과. after는 다시 판정해 반영한 기록 (explain: {points, score} / check: SubmissionCheck / impl: ImplCheck 모양).
    원래 기록은 바꾸지 않는다. 결정적 점검·이미 맞은 포인트는 appealable=False."""

    verdict: Literal["upheld", "overturned", "downgraded", "rechecked"] | None   # ai-1.3.0 rechecked: 지적 글이 비어 있어(예시를 지운 뒤)
    reason: str                                                                  #  같은 답안을 다시 점검한 결과 (횟수에 세지 않음)
    after: dict[str, Any]
    appealable: bool
    claims: list[ClaimJudgement] = Field(default_factory=list)   # ai-1.2.0 주장별 판정 (근거·이유)



class SandboxResult(Model):
    """ai-1.2.0 run_python 결과 (격리 실행기 Deno + Pyodide). 실행기가 없으면 ok=False, stage="unavailable" (job을 실패시키지 않음)."""

    ok: bool
    result: Any = None                           # 코드 마지막 식의 값 (json.dumps 문자열이면 JSON으로 풂)
    stdout: str = ""
    error: str | None = None
    stage: Literal["static", "sandbox", "timeout", "memory", "output", "crash", "unavailable"] | None = None
    ms: int = 0

# ──────────────────────────────────────────────────────────────
# 6. LLM 호출 기록 — LLM(log_hook=f) 이면 호출마다 f(record). 저장은 백엔드가 맡는다
# ──────────────────────────────────────────────────────────────


class LLMCallRecord(Model):
    """LLM 호출 하나의 기록."""

    purpose: str                                 # extract, extract_merge, bundle, bundle_regen, lang_fix, grade1, grade2,
                                                 # followup, ask, ask_retry, submit, impl_check (two_stage면 :free / :to_json),
                                                 # ocr, ocr_figure (ai-0.7.0, 받아쓰기), submission_check (ai-0.9.0, 글 답안 점검)
                                                 # ocr_orient (ai-0.11.0, 사진 방향 판별)
                                                 # bundle_request·regen_judge·review·appeal (ai-1.1.0, 학생 요청)
                                                 # claim_extract·adjudicate (ai-1.2.0, 중립 판정 — regen_judge·appeal은 더 안 씀), verify_code·calc_extract (ai-1.2.0, 검산)
    job_id: str | None = None
    concept_id: str | None = None
    attempt: int | None = None
    model: str                                   # "공급자:모델" (예: "local:strata", "claude:claude-opus-5-5"). ai-0.2.0까지는 모델 이름만
    request: dict[str, Any]                      # 요청 본문 전체 (메시지 원문 포함)
    output: str | None = None                    # 출력 원문
    reasoning: str | None = None                 # 생각 과정 원문 (모델이 주는 경우)
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    finish_reason: str | None = None             # stop / length / refusal (공급자와 상관없이 이 셋으로 맞춤)
    latency_ms: int = Field(ge=0)
    error: str | None = None                     # 실패 시 "코드: 메시지"
    created_at: float                            # 유닉스 초


# ──────────────────────────────────────────────────────────────
# 7. AI 모듈 인터페이스 — 백엔드가 부르는 otp_ai 함수의 모양 (구현은 ai/otp_ai)
#    LLM 을 부르는 함수는 모두 async. LLM 객체 하나를 앱 전체가 같이 쓴다.
# ──────────────────────────────────────────────────────────────


class AIModule(Protocol):
    """from otp_ai import ... 로 쓰는 함수들. 인자 이름은 실제 함수와 같다."""

    # 업로드 시점 (백그라운드): 원문 처리 → 개념 → 번들. 콜백으로 상태를 알리고 예외를 던지지 않는다.
    async def run_job(self, llm: Any, raw: bytes, filename: str | None, *, pasted: bool = False,
                      instructions: str | None = None, goal: Goal = "explain", scope: Scope = "full",
                      job_id: str | None = None, source: Any = None, concepts: list[dict] | None = None,
                      done: dict | None = None, on_stage: Any = None, on_concepts: Any = None,
                      on_bundle: Any = None, on_attempt: Any = None,
                      provider: Provider | None = None,
                      files: list[tuple[str, bytes]] | None = None,
                      instructions_path: str | None = None) -> Any: ...   # → JobResult. provider 없으면 설정 기본값.
    # ai-1.3.0: files에 압축 파일이나 상대 경로 이름("hw/src/main.c")을 넘기면 폴더 과제. instructions_path = 학생이 고른 지시문 경로
                      # files (ai-0.5.0): 함께 올린 파일 [(이름, 바이트)] (지시문·코드·PDF·이미지, 최대 5개). raw=None이면 files만

    # 설명 제출 시점 (사용자가 기다림)
    async def grade(self, llm: Any, src: Any, concept: dict, rubric: dict, goal: Goal, explanation: str, *,
                    job_id: str, followup: dict | None = None,
                    answer: str | None = None) -> tuple[list[dict], list[str], list[str]]: ...   # → GradeOutput 세 값
    def compute_score(self, points: list[dict], hints_used: int) -> float: ...              # 0~100
    def passed(self, score: float, goal: Goal) -> bool: ...
    def make_feedback(self, points: list[dict], rubric: dict, passed: bool, notes: list[str] | None = None) -> str: ...
    def pick_followup_point(self, points: list[dict]) -> dict | None: ...
    async def make_followup(self, llm: Any, concept: dict, rubric: dict, point: dict, explanation: str, *,
                            job_id: str) -> str: ...
    def merge_rounds(self, r1: list[dict], r2: list[dict]) -> list[dict]: ...

    # 학습 화면
    def next_hint(self, concept: dict, bundle: dict, used: int) -> str | None: ...          # LLM 호출 없음
    async def ask(self, llm: Any, src: Any, concept: dict, lesson: dict, question: str, *, job_id: str) -> str: ...
    async def check_implementation(self, llm: Any, src: Any, concept: dict, rubric: dict, code: str, *,
                                   job_id: str, files: list[tuple[str, str]] | None = None) -> dict: ...
    # → ImplCheck. ai-1.3.0 files = 폴더로 낸 제출 [(경로, 글)] (결과 ImplCheck.files)
    async def check_submission(self, llm: Any, src: Any, concept: dict, rubric: dict, text: str, *,
                               job_id: str) -> dict: ...                                    # → SubmissionCheck (ai-0.9.0, genre가 code가 아닌 task)

    # 학생 요청 (ai-1.1.0, v3-0). has_history: 그 개념에 채점·점검 기록이 있음 → 루브릭은 'wrong'이 인정될 때만 바뀜
    async def regenerate_bundle(self, llm: Any, src: Any, concept: dict, all_concepts: list[dict], bundle: dict | None,
                                reasons: list[str], note: str = "", *, has_history: bool, goal: Goal, instructions: str | None,
                                ok_bundles: list[dict], job_id: str) -> dict: ...         # → RegenResult
    async def review_answer(self, llm: Any, src: Any, concept: dict, lesson: dict, question: str, answer: str, reason: str,
                            note: str = "", *, job_id: str) -> dict: ...                 # → ReviewResult
    async def appeal(self, llm: Any, src: Any, concept: dict, rubric: dict, kind: Literal["explain", "check", "impl"], record: dict,
                     item: dict, answer: str, reason: str, note: str = "", *, hints_used: int = 0, job_id: str) -> dict: ...   # → AppealResult

    # 격리 실행 (ai-1.2.0, v3-1). 검산(Rubric.verify)은 generate_bundle·check_submission 안에서 저절로 쓰임
    async def run_python(self, code: str, *, timeout: float | None = None, memory_mb: int | None = None) -> dict: ...   # → SandboxResult


# ──────────────────────────────────────────────────────────────
# JSON Schema 내보내기:  python schemas/ai_backend.py  →  schemas/jsonschema/ai_backend/*.json
# (다른 언어 쪽에서 참고하거나 프론트 타입을 만들 때 사용. 생성물은 .gitignore)
# ──────────────────────────────────────────────────────────────

EXPORTS = (Source, ExtractResult, Concept, Bundle, BundleState, JobResult, GradeOutput, ImplCheck, SubmissionCheck,
           RegenResult, ReviewResult, AppealResult, ClaimJudgement, VerifyResult, SandboxResult, LLMCallRecord)

if __name__ == "__main__":
    import json
    from pathlib import Path

    out = Path(__file__).parent / "jsonschema" / "ai_backend"
    out.mkdir(parents=True, exist_ok=True)
    for model in EXPORTS:
        path = out / f"{model.__name__}.json"
        path.write_text(json.dumps(model.model_json_schema(), ensure_ascii=False, indent=2), encoding="utf-8")
        print("wrote", path)
