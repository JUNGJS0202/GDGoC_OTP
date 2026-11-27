# OTP 프로젝트: 스키마 구역별 역할

## AI ↔ 백엔드 규약: `ai_backend.py` (2026-11-19 추가)

팀 합의(2026-11-17)로 백엔드·프론트가 AI 모듈의 출력 모양에 맞추기로 해서, AI 경계는 **`ai_backend.py`가 기준**입니다. 아래 `models.py` 설명은 그 전의 초안입니다.

- `ai_backend.py`는 `ai/otp_ai` 함수가 실제로 돌려주는 dict 모양을 pydantic 모델로 적은 것입니다. 예시 JSON과 필드 설명은 [ai/README.md "데이터 규약"](../ai/README.md#데이터-규약)에 있습니다.
- 가짜 LLM 출력으로 매번 검증합니다(`ai/tests/test_schema_contract.py`). 목업에서 실제 LLM이 만든 출력(job 33개, 번들 578개)도 모두 통과했습니다.
- JSON Schema 내보내기: `python schemas/ai_backend.py` → `schemas/jsonschema/ai_backend/*.json`

| 구역 | 모델 | 언제 |
|---|---|---|
| 0. 공통 | 상태 값(`JobStatus`, `BundleStatus`), 원인 코드(`ErrorCode`), 줄 범위(`Range`) | |
| 1. 원문 | `Source` (`Cell`, `Chunk`) | 업로드 직후 `ingest()`. 원문 뷰어와 모든 줄 번호의 기준 |
| 2. 개념 목록 | `ExtractResult` (`Concept`, `TodoSite`) | 업로드 후 백그라운드 |
| 3. 번들 | `Bundle` (`Lesson`, 블록 12종, `Rubric`), `BundleState`, `AttemptRecord`, `JobResult` | 개념마다 순서대로. `ok`가 되면 바로 공개 |
| 4. 채점 | `GradeOutput` (`PointGrade`) | 설명 제출 시. 점수 0~100, 피드백·추가 질문은 문자열 |
| 5. 구현 점검 | `ImplCheck` | solve 모드 구현 점검 |
| 6. LLM 호출 기록 | `LLMCallRecord` | `LLM(log_hook=...)`이 호출마다 넘김. 저장은 백엔드 |
| 7. AI 모듈 인터페이스 | `AIModule` | 백엔드가 부르는 함수 모양 |

### v0 → v1에서 바뀐 것 (ai-0.2.0 → ai-0.8.0, 브랜치 `ai_v1`)

v1은 입력 범위를 넓힌 단계입니다(공급자 선택, 다른 코드 언어, 지시문·여러 파일, PDF, 이미지·스캔). **필드 추가만 있고 지운 필드는 없어서** v0 데이터는 그대로 통과합니다. 자세한 설명과 백엔드·프론트 할 일은 [ai/README.md](../ai/README.md)의 "v1 변경 사항" 절마다 있습니다.

| 버전 | 구역 | 바뀐 것 |
|---|---|---|
| 0.3.0 | 0·3·6 | `Provider`(`local`·`gpt`·`claude`·`fake`) 추가. `JobResult.provider`·`model`. `LLMCallRecord.model`이 `"공급자:모델"`, `finish_reason`은 `stop`·`length`·`refusal`로 통일. `run_job(provider=)` |
| 0.3.0 | 1 | `Source.documents: Document[]`(문서 → `Segment[]` 구역). `cells`는 호환용으로 남김 |
| 0.4.0 | 1·5 | 다른 코드 언어: `Source.kind`에 `code`, `Document.lang`(java·c·cpp·javascript·typescript·tsx·go·rust). `ImplCheck.syntax_ok`가 `None` 가능(문법 검사 안 하는 언어), `ImplCheck.imports: ImplImports`(파이썬 import·이름 검사) |
| 0.5.0 | 1·2·3 | 지시문·여러 파일: `run_job(files=)`, `Source.kind`에 `text`·`multi`, `Document.kind`에 `text`, `Segment.subtype` `doc_head`·`problem`, `Chunk.kind` `text`. 글 문제: `ConceptKind`·`TodoSite.kind`에 `question`(task는 `todo` 또는 `question`), 루브릭 범주 `concept`, `RubricPoint.basis`(`source`·`general`) |
| 0.6.0 | 0·1 | PDF: `ErrorCode`에 `E_PDF_NO_TEXT`·`E_PDF_INVALID`, `Source.meta.pages`(쪽 → 줄 범위, 쪽마다 머리줄 `[p.N]`) |
| 0.7.0 | 0·1·6 | 이미지·스캔 받아쓰기: `ErrorCode`에 `E_OCR_REQUIRED`, `meta.documents[].source == "ocr"`, PDF 속 그림은 `[그림 p.N-k]` 줄, `LLMCallRecord.purpose`에 `ocr`·`ocr_figure` |
| 0.8.0 | 3 | `JobResult.input_note`: 긴 입력(30쪽·약 30k토큰 초과)을 외부 API 대신 로컬로 처리했다는 안내(이때 `provider`·`model`도 `local`). 70쪽·약 120k토큰을 넘으면 `E_TOO_LARGE`. 같은 그림 중복은 `meta.documents[].ocr_duplicates` |

### v1 → v2에서 바뀐 것 (ai-0.8.0 → ai-1.0.0, 브랜치 `ai_v2`, 완료)

v2는 과제 유형을 넓히는 단계였고 ai-1.0.0으로 마무리했습니다. v0부터 **필드 추가만** 있었고 지운 필드는 없습니다. `JobResult.input_note`는 v2부터 항상 `None`(필드만 호환용).

| 버전 | 구역 | 바뀐 것 |
|---|---|---|
| 0.9.0 | 0·1·2·5·7 | `Genre`(code·question·proof·lab·data·reading·case·design·language·proposal), `Concept.genre`(solve 모드 task). `Document.kind`에 `data`(csv·tsv·xlsx), `.docx`·`.pptx`·`.tex`는 `text`(슬라이드 `meta.pages[].unit == "slide"`). 오류 `E_DATA_INVALID`·`E_DATA_TOO_LARGE`·`E_OFFICE_INVALID`. `SubmissionCheck`(+`CheckItem`, `SubmissionIssue`)와 `AIModule.check_submission`. `JobResult.input_note`는 로컬 전환이 없어져 항상 `None` |
| 0.10.0 | 0·3·5 | 증명·외국어(A단계). `Category`에 `setup`·`completeness`·`conclusion`(증명 루브릭), 레슨 블록 `strategy`(글)·`goals`(`ApproachBlock`과 같은 모양). `SubmissionCheck.steps`(+`ProofStep{n, quote, status: gap\|wrong, comment}`, 증명만), `SubmissionIssue.type`(grammar·vocabulary·spelling·meaning·style·logic). `CheckItem.id`에 `proof_*`·`target_lang` |
| 0.11.0 | 1·6 | 실제 사진 받아쓰기(v2-1). 필드는 그대로이고 값만 늘어남: 받아쓴 쪽의 첫 줄이 `"[확인 필요] …"`일 수 있음(교차 확인에 걸린 쪽), `Source.meta.documents[]`에 `ocr_rotations`·`ocr_agreement`·`ocr_retried`·`ocr_suspect`. `LLMCallRecord.purpose`에 `ocr_orient` |
| 0.12.0 | 0·2·3·5 | 데이터 분석·실험 보고서(B단계). `Concept.ops`(문항이 요구하는 계산), `Rubric.calc`(+`CalcResult`, `CalcValue`: 우리 코드가 데이터로 계산한 결과, 학생에게 보여 주지 않음). `Category`에 `method`·`assumption`·`interpret`·`limit`(data), `structure`·`result`·`error`(lab, + `conclusion`). `SubmissionIssue.type`에 `number`·`interpretation`·`method`·`assumption`·`structure`·`error`·`unit`·`conclusion`. `CheckItem.id`에 `data_numbers`·`lab_*` |
| 0.13.0 | 0·5 | 읽기·사례 분석(C단계). `Category`에 `claim`·`evidence`·`accuracy`·`evaluation`(reading), `issue`·`rule`·`application`(case, + `conclusion`). `SubmissionIssue.type`에 `distortion`·`omission`·`citation`·`evidence`·`issue`·`rule`. `CheckItem.id`에 `grounding_*`·`case_facts` |
| 0.14.0 | 0·5 | 설계·기획서(D단계). `Category`에 `constraint`·`rationale`(design, + `requirement`·`structure`), `coverage`·`feasibility`·`clarity`(proposal, + `evidence`). `SubmissionIssue.type`에 `requirement`·`constraint`·`normalization`·`coverage`·`feasibility`·`clarity`. `CheckItem.id`에 `ddl_parse`·`ddl_pk`·`ddl_fk`·`logic_expr`·`logic_seq`·`logic_selfstart`·`fsm_reset`·`outline_items` |
| 0.15.0 | 0·5 | 글 답안 점검 판정을 한 규칙으로: `ImplItem.severity`(글 답안 점검의 issue 항목), `SubmissionIssue.severity`, `ProofStep.severity` = major·minor. major가 없으면 looks_correct (유형별 예외 규칙 없앰). `CheckItem.id` `logic_selfstart`는 문제가 '자가 시작인지 판단'을 물으면 학생 결론과 식의 실제 동작이 맞는지를 봄 |
| **1.0.0** | 전체 | v2 마무리. 0.15.0과 필드가 같고 버전만 고정. JSON Schema 내보내기에 `SubmissionCheck` 추가. 이후 v3는 1.x.0으로 필드 추가만 |

### v2 → v3에서 바뀐 것 (ai-1.0.0 → ai-1.5.0, 브랜치 `ai_v3` · `ai_patch`)

| 버전 | 구역 | 바뀐 것 |
|---|---|---|
| 1.1.0 | 5-2·6 | 학생 요청(v3-0). `RegenResult`·`ReviewResult`·`AppealResult`, `RegenReason`·`ReviewReason`·`AppealReason`, `AIModule.regenerate_bundle`·`review_answer`·`appeal`. `LLMCallRecord.purpose`에 `bundle_request`·`regen_judge`·`review`·`appeal`. 저장·횟수·판 관리는 백엔드(ai/README "v3 변경 사항 1") |
| 1.2.0 | 2·5·5-2·6 | 중립 판정(v3-0b)과 격리 실행·검산(v3-1). `RegenResult`·`ReviewResult`·`AppealResult`에 `claims`(`ClaimJudgement`, `Evidence`). `Rubric.verify`(`VerifyResult`, `VerifyValue`, `VerifyRun`; 학생에게 보여 주지 않음). `CheckItem.id`에 `calc_verify`. `SandboxResult`, `AIModule.run_python`. `LLMCallRecord.purpose`에 `claim_extract`·`adjudicate`·`verify_code`·`calc_extract`(`regen_judge`·`appeal`은 더 안 나옴). 배포·화면 할 일은 ai/README "v3 변경 사항 2" |
| 1.3.0 | 0·1·5·5-2·7 | 폴더·압축 입력(v3-2). `Document.path`, `Source.meta.skipped`·`n_skipped`·`instructions_doc`. `ErrorCode`에 `E_ARCHIVE_INVALID`·`E_ARCHIVE_TOO_LARGE`·`E_ARCHIVE_ENCRYPTED`. `ImplCheck.files`(`ImplFile`, 폴더로 낸 구현 점검). `AppealResult.verdict`에 `rechecked`(빈 지적 다시 점검, 횟수에 안 셈). `AIModule.run_job(instructions_path=)`, `check_implementation(files=)`. 1.4.0과 한 커밋 |
| 1.4.0 | 3 | 검색(RAG, v3-3). `BundleContext`, `Bundle.context`·`BundleState.context`(번들에 함께 넣은 원문 조각의 경로·줄 범위, 화면 "참고한 곳"). 배포·화면 할 일은 ai/README "v3 변경 사항 3" |
| 1.5.0 | 3·4 | 핵심/디테일 배점(ai_patch). `RubricPoint.core`, `PointGrade.core`(없으면 예전처럼 동등 배점). 통과 기준 50/70/85 → 50/65/80. 점수 공식은 ai/README "ai_patch" |

`models.py`와 이름이 다른 곳 (프론트 `mock.js`도 `models.py` 이름을 씀):

| `models.py` | `ai_backend.py` |
|---|---|
| `ConceptDraft.concept_id`, `title` | `Concept.id`, `name` |
| `lesson_steps[{text, source_index}]` | `Lesson.blocks` (블록 12종, 줄 범위로 원문 가리킴) |
| `QuoteRef{chunk_id, quote}` (문자열 인용) | `Range` `[시작, 끝]` 줄 범위 (LLM은 코드를 옮겨 쓰지 않음) |
| `ExplainTask.prompt`, `key_points` | `Rubric.task`, `points` |
| `PointJudgment.status` `covered/partial/missing`, `evidence` | `PointGrade.result` `met/partial/missing`, `reason` |
| `GradeResult.score` 0~1, 백엔드가 계산 | `compute_score()` 0~100, AI가 계산 (힌트 감점 포함) |
| `GradeDraft.feedback`, `follow_up` | `make_feedback()`, `make_followup()` → 문자열 |
| `LearningGoal` `overview/explain/exam` | `Goal` `flow/explain/exam` |
| `AIService.generate`, `grade` | `AIModule.run_job`, `grade` 외 (힌트·질문·구현 점검 포함) |

---

> 작성: 2026-11-11 · 스키마 원본: `schemas/models.py` (이전 초안)

`models.py`는 서비스 흐름에서 데이터가 거쳐 가는 **단계별로** 구역을 나눴다. 맨 위의 "공통"은 모든 모델이 쓰는 기본 설정(엄격 모드, ID 형식, `meta`)이라 번호가 없다.

## 큰 흐름에서의 위치

누가 누구에게 어떤 구역의 양식으로 보내는지만 적었어요.

```
[업로드 시점 — 한 번]
 프론트 ──── 파일 업로드 ──────> 백엔드
 백엔드 ──── ① 입력 ───────────> AI
 AI     ──── ② LLM 초안 ───────> 백엔드   (백엔드가 검증하고 원문 위치를 채움)
 백엔드 ──── ③ 서버 확정본 ─────> 프론트

[설명 제출 시점 — 사용자가 설명할 때마다]
 프론트 ──── 사용자 설명 ───────> 백엔드
 백엔드 ──── ④ 채점 입력 ───────> AI
 AI     ──── ④ 채점 초안 ───────> 백엔드   (백엔드가 근거를 검증하고 결과를 만듦)
 백엔드 ──── ④ 채점 결과 ───────> 프론트
```

- 백엔드 ↔ AI 사이의 주고받기는 전부 ⑤ AI 모듈 인터페이스를 통해 이뤄진다.
- 프론트 → 백엔드의 "파일 업로드", "사용자 설명" 요청 양식은 `models.py`에 아직 없다. API 요청 형식이라 합의 사항 6번(엔드포인트와 필드)에서 정한다.

## 구역별 역할

| 구역 | 활용 방안 |
|---|---|
| **① 입력** | 업로드한 파일을 학습 단위(코드는 함수·클래스, PDF는 섹션)로 자른 청크와, 사용자가 함께 입력한 과제 안내문·학습 목표를 묶어 AI에게 넘기는 양식. AI가 무엇을 읽고 설명을 만들지 정하는 재료다. |
| **② LLM 초안** | AI가 LLM으로 생성한 개념·레슨·설명 과제를 백엔드에 돌려주는 양식. LLM 구조화 출력의 형식을 지정하고 응답을 검증하는 데 쓴다. 원문 인용만 있고 위치 정보는 없으며, 검증 전이라 DB나 프론트로 그대로 가지 않는다. |
| **③ 서버 확정본** | 백엔드가 초안을 검증하고 원문 위치(줄 번호, 페이지)를 채운 최종 결과. DB에 저장되고, 프론트가 학습 페이지에서 레슨을 보여주고, 원문을 하이라이트하고, 설명 과제를 띄우는 데 쓴다. |
| **④ 설명 채점** | 사용자가 설명을 제출할 때마다 오가는 양식 세 가지. 채점 입력(설명 과제 + 사용자 설명)은 AI에게, 채점 초안(핵심 포인트별 판정)은 백엔드에게, 채점 결과는 프론트에게 간다. 결과는 피드백 화면, 펫 반응, 결과 페이지의 이해도 표시에 쓰인다. |
| **⑤ AI 모듈 인터페이스** | 데이터 양식이 아니라 백엔드와 AI가 주고받는 창구(함수 시그니처). 백엔드는 이걸 보고 호출 코드를 짜고, AI는 이 모양대로 구현한다. |

## 구역별 구조

### 공통

모든 구역이 함께 쓰는 기본 설정과 타입이다.

| 모델 / 타입 | 역할 |
|---|---|
| `Strict` | 모든 모델이 상속하는 기본 모델. 타입 자동 변환(예: `"1"` → `1`)과 정의되지 않은 필드를 거부한다 |
| `Id` | 각종 id 문자열 (1~64자) |
| `ArtifactKind` | 과제물 종류: 코드 파일 / PDF 보고서 |
| `LearningGoal` | 유저가 고른 학습 목표: 흐름만 이해 / 설명할 수 있게 / 시험 대비 |
| `Meta` | 결과가 어떤 LLM과 어떤 프롬프트로 만들어졌는지 기록. 이상한 결과의 원인을 추적하는 데 쓴다 |

### ① 입력

업로드 시점에 백엔드가 AI에게 넘기는 재료다.

```
GenerationInput                      재료 전체 (과제물 하나 + 유저 입력)
└── chunks: Chunk[]                  원문을 나눈 섹션 하나
```

| 모델 | 역할 |
|---|---|
| `GenerationInput` | 업로드 시점에 백엔드가 AI에게 넘기는 재료 전체. 과제물 하나의 모든 섹션과, 유저가 함께 입력한 과제 안내문·학습 목표를 담는다 |
| `Chunk` | 원문을 나눈 섹션 하나. 따로 나눠 보내는 단위가 아니라, 프롬프트에 섹션 표기를 붙이는 재료이자 LLM이 가리킨 인용을 원본 파일의 위치로 바꾸는 기준이다 |

### ② LLM 초안

AI가 업로드 시점에 백엔드로 보내는 것은 **유저에게 설명할 문단들**과 **나중에 채점할 때 쓸 기준** 두 가지다. 이걸 개념 단위로 묶어서 보낸다.

```
GenerationDraft                      응답 전체
└── concepts: ConceptDraft[]         개념 하나 (설명 + 채점 기준 묶음)
    ├── sources: QuoteRef[]          이 개념의 원문 근거들 (아래 둘이 번호로 가리킴)
    ├── lesson_steps: LessonStep[]   유저에게 설명할 문단 하나                ┐ 설명
    └── explain_task: ExplainTask    유저에게 할 설명 요청 + 채점 기준 묶음     ┐
        └── key_points: KeyPoint[]   한 설명의 여러 채점 기준 중 하나          ┘ 채점 기준
```

| 모델 | 역할 |
|---|---|
| `GenerationDraft` | AI가 업로드 시점에 백엔드로 보내는 응답 전체. 개념 목록 하나로 이루어진다 |
| `ConceptDraft` | 개념 하나. 유저에게 설명할 문단들과, 유저가 다시 설명할 때 쓸 설명 요청·채점 기준을 묶은 단위 |
| `QuoteRef` | 원문 근거 하나. 어느 섹션의 어떤 문장을 근거로 삼았는지. 위치는 서버가 나중에 채운다 |
| `LessonStep` | 유저에게 설명할 문단 하나. 펫이 한 번에 말하는 분량이고, 이때 하이라이트할 근거를 번호로 가리킨다 |
| `ExplainTask` | 유저에게 할 설명 요청과, 그 설명을 채점할 기준 묶음. 개념 하나에 하나씩 있다 |
| `KeyPoint` | 한 설명의 여러 채점 기준 중 하나. 유저 설명에 이 내용이 들어 있는지 판정하는 데 쓴다 |

채점 **기준**은 ②에 들어 있고, 실제 채점 **과정**은 ④에서 일어난다. ④ 채점 입력에 ②의 `ExplainTask`가 그대로 들어간다.

### ③ 서버 확정본

백엔드가 ② 초안을 검증하고 원문 위치를 채운 결과다. DB에 저장되고 프론트에 제공된다.

```
GenerationResult                     검증을 마친 생성 결과 전체
├── concepts: Concept[]              검증을 통과한 개념 하나 (② ConceptDraft와 같음)
│   ├── sources: SourceRef[]         위치(줄 번호·페이지)가 채워진 원문 근거
│   ├── lesson_steps: LessonStep[]   ② 와 동일
│   └── explain_task: ExplainTask    ② 와 동일
└── meta: Meta                       생성에 쓴 LLM·프롬프트 기록
```

| 모델 | 역할 |
|---|---|
| `GenerationResult` | 검증을 마친 생성 결과 전체. 프론트가 학습 페이지(설명 문단, 원문 하이라이트, 설명 요청)를 그리는 데 쓴다 |
| `Concept` | 검증을 통과한 개념 하나. ② `ConceptDraft`와 같고, 근거만 위치가 채워진 `SourceRef`로 바뀐다 |
| `SourceRef` | 위치가 채워진 원문 근거 하나. ② `QuoteRef`에 서버가 줄 번호·페이지를 붙인 것. 프론트는 이 위치로 원문을 하이라이트한다 |

### ④ 설명 채점

유저가 설명을 제출할 때마다 오가는 세 가지 양식이다.

```
GradeInput                           [백엔드 → AI] 채점 재료 (설명 요청·채점 기준 + 근거 + 유저 설명)
GradeDraft                           [AI → 백엔드] AI의 채점 응답
└── judgments: PointJudgment[]       채점 기준 하나에 대한 판정
GradeResult                          [백엔드 → 프론트] 검증을 마친 최종 채점 결과
└── judgments: PointJudgment[]       채점 기준 하나에 대한 판정 (검증 후)
```

| 모델 | 역할 |
|---|---|
| `GradeInput` | 유저가 설명을 제출할 때 백엔드가 AI에게 넘기는 채점 재료. ② `ExplainTask` 그대로 + 원문 근거 + 유저 설명 |
| `GradeDraft` | AI가 채점 후 백엔드로 보내는 응답. 채점 기준별 판정, 펫이 되물을 질문, 피드백을 담는다. 점수는 없다 (원칙 4번 잠정안) |
| `PointJudgment` | 채점 기준 하나에 대한 판정. 유저 설명에 그 기준의 내용이 들어 있는지(충족 / 부분 충족 / 누락)와, 근거로 인용한 유저 설명 문장을 담는다 |
| `GradeResult` | 검증을 마친 최종 채점 결과. 백엔드가 판정을 검증하고 점수를 계산해 만든다. 피드백 화면, 펫 반응, 결과 페이지에 쓰인다 |

### ⑤ AI 모듈 인터페이스

데이터 양식이 아니라, 백엔드가 호출하고 AI 담당이 구현하는 함수 두 개의 모양이다.

```
AIService
├── generate(GenerationInput) -> GenerationDraft    업로드 시점: 설명 + 채점 기준 생성
└── grade(GradeInput) -> GradeDraft                 설명 제출 시점: 유저 설명 채점
```

## 구역별 합의 담당

구역의 양식을 바꾸려면 아래 담당끼리 합의해야 한다.

| 구역 | 합의 담당 | 이유 |
|---|---|---|
| **① 입력** | 백엔드 + AI | 백엔드가 만들고 AI가 읽는다 |
| **② LLM 초안** | 백엔드 + AI | AI가 만들고 백엔드가 검증한다 |
| **③ 서버 확정본** | 백엔드 + 프론트 | 백엔드가 만들고 프론트가 화면에 쓴다. 단 개념·레슨·설명 과제 내용은 ②에서 오므로, 그 부분을 바꿀 때는 AI도 함께 |
| **④ 설명 채점** | 백엔드 + AI + 프론트 | 채점 입력·초안은 백엔드 + AI, 채점 결과는 백엔드 + 프론트 |
| **⑤ AI 모듈 인터페이스** | 백엔드 + AI | 백엔드가 호출하고 AI가 구현한다 |
