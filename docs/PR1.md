# PR1: 스키마 설명 개선과 LLM 초안 단순화

## 요약

`schemas/models.py`의 주석과 설명 문서를 정리하고, 쓰지 않을 모델 두 개(`Lesson`, `Misconception`)를 뺐습니다. 검증 규칙과 나머지 동작은 그대로입니다.

## 변경 사항

### 1. 모델 정리 (`schemas/models.py`)

- **`Lesson` 제거**: 설명 문단 목록만 감싸던 클래스라 없앴습니다. `ConceptDraft.lesson.steps` → `ConceptDraft.lesson_steps`
- **`Misconception` 제거**: 오해 감점을 쓰지 않기로 해서 관련 항목을 모두 뺐습니다.
  - `ExplainTask.misconceptions`
  - `MisconceptionHit`
  - `GradeDraft.misconceptions_found`, `GradeResult.misconceptions_found`
  - 점수 설명의 "오해 감점" 문구

### 2. 주석 정리 (`schemas/models.py`)

- 구역(공통, ①~⑤)마다 머리 주석에 구조 트리를 넣었습니다.
- 모든 모델 설명을 "그게 무엇인지" 바로 알 수 있게 바꿨습니다. (예: `KeyPoint` = 한 설명의 여러 채점 기준 중 하나)
- 모든 필드에 한 줄 주석을 달았습니다.
- 파일 맨 위 설명을 현재 구조(다섯 구역)에 맞게 고쳤습니다.
- `GradeResult` 설명에 있던 잘못된 필드 이름(`downgraded=True`)을 실제 필드(`downgraded_point_ids`)로 고쳤습니다.

### 3. 설명 문서

- `schemas/AI_스키마.md` → `schemas/README.md`로 이름을 바꿨습니다. GitHub에서 `schemas` 폴더를 열면 바로 보입니다.
- **구역별 구조** 섹션을 추가했습니다. 구역마다 트리와 모델별 역할 표가 있습니다.

## 다른 담당 확인 필요

| 담당 | 영향 |
|---|---|
| AI | LLM 출력 형식 변경: `lesson` → `lesson_steps`, `misconceptions` 없음 |
| 백엔드 | 채점 결과에 `misconceptions_found` 없음 |
| 프론트 | ③ 서버 확정본에서 `lesson` → `lesson_steps` |

## 확인한 것

- `models.py` import와 JSON Schema 생성
- 검증 규칙 동작: 근거 번호 범위, 채점 기준 id 중복, 개념 id 중복, 코드 섹션 줄 번호 누락, PDF 근거 페이지 누락, 판정 근거 누락, 초안의 점수 필드 거부

## 이번 PR 범위 밖 (팀 결정 대기)

- 원칙 4번: 점수를 누가 매기는가
- 원문 하이라이트 여부 (`SourceRef` 위치 정보를 프론트에 보낼지)
- `SourceRef.kind`, `schema_version` 제거 여부
