# AI 모듈 (`otp_ai`)

과제 파일(`.py`, `.ipynb`)을 받아 **개념 → 레슨·루브릭·힌트(번들)** 를 만들고, 학생의 설명을 **채점 → 추가 질문 → 재채점** 하는 파이썬 패키지입니다.
백엔드는 이 패키지의 함수를 직접 import해서 부릅니다. HTTP API, DB, 화면은 이 디렉터리에 없습니다.

- 개인 목업에서 AI 부분만 옮겼습니다(v1: 2026-11-19 저녁, 공급자 선택·문서 리스트·0.5단계 품질 보강까지). 목업과 같은 동작이며, 바뀐 점은 [목업에서 바뀐 점](#목업에서-바뀐-점), v0 이후 변경은 [v1 변경 사항](#v1-변경-사항-ai-030)에 있습니다.
- 데이터 모양은 [`schemas/ai_backend.py`](../schemas/ai_backend.py)(pydantic 모델)와 이 문서의 [데이터 규약](#데이터-규약)(예시 JSON)이 기준입니다. 팀 합의로 백엔드·프론트가 이 규약에 맞추기로 했습니다. `schemas/models.py`는 그 전의 초안입니다.
- LLM 공급자는 job마다 고릅니다: `local`(OpenAI 호환 `/v1/chat/completions` 서버, 기본. 평가는 Qwen3.8-Flash-Next UD-Q4_K_XL) / `gpt`(OpenAI) / `claude`(Anthropic) / `fake`(테스트). GPT·Claude는 실제 키로 아직 돌려 보지 않았습니다(가짜 전송 계층 테스트만).

---

## 빠른 시작

```bash
cd ai
pip install -e .            # 백엔드에서 쓸 때: pip install -e ai  (의존성은 httpx 하나)
pip install -e ".[api]"     # Claude 공급자를 쓸 때만 (anthropic SDK). 없으면 Claude 테스트 2개는 건너뜀
pip install pytest

# 테스트 (LLM 불필요, 1초 이내). 규약 테스트는 pydantic이 있을 때만 돈다
pip install pydantic
python -m pytest

# 가짜 LLM으로 파일 하나 처리
OTP_LLM_PROVIDER=fake python -m eval.one_job samples/valset/03_text_stats.py explain solve

# 실제 LLM으로 처리 (주소·키는 환경 변수로만). GPT·Claude는 OTP_LLM_PROVIDER=gpt|claude + OPENAI_API_KEY / ANTHROPIC_API_KEY
OTP_LLM_BASE_URL=http://127.0.0.1:8100/v1 OTP_LLM_API_KEY=... python -m eval.one_job samples/valset/03_text_stats.py

# 평가 (LLM 필요)
python -m eval.run_eval --set all
```

**LLM 없이 개발하기**: `OTP_LLM_PROVIDER=fake`로 두면 [가짜 LLM](otp_ai/fake.py)이 원문 청크를 보고 그럴듯한 JSON을 즉시 돌려줍니다. 백엔드·프론트 연동은 이걸로 하면 됩니다. 일부러 두 번째 개념의 첫 시도를 반려해서 재생성 흐름도 확인할 수 있습니다.

## Directory

```
ai/
├── otp_ai/
│   ├── __init__.py        백엔드가 import할 공개 함수
│   ├── runner.py          run_job: 업로드 한 건을 처음부터 끝까지 (DB 없음, 콜백으로 상태 전달)
│   ├── ingest/source.py   [1] 검증 [2] 파싱 [3] 청크
│   ├── ingest/todos.py    [3'] 규칙 기반 TODO 탐지 (과제 해결 모드)
│   ├── ingest/langs.py    다른 코드 언어: tree-sitter 청크·정의·문법 검사·import 줄 (ai-0.4.0)
│   ├── generate.py        [4] 개념 추출(분할·병합) [5] solve 후처리 [6] 번들 생성 [7] 검증·재생성
│   ├── validate.py        개념 정규화 · 번들 검증(반려/흡수) · 채점 출력 정규화
│   ├── grading.py         [10] 채점·추가 질문 [11] 힌트·질문 [12] 구현 점검, 점수 계산
│   ├── feedback.py        학생 요청: 번들 다시 만들기 · 질문 답 다시 보기 · 채점·점검 이의 제기 (ai-1.1.0)
│   ├── prompts.py         프롬프트 전부
│   ├── jsonfix.py         [8] LLM 출력 JSON 복구
│   ├── llm.py             [9] LLM 클라이언트 · 우선순위 잠금 · 호출 기록(log_hook)
│   ├── fake.py            가짜 LLM
│   └── config.py          설정(환경 변수), 통과 기준, 힌트 감점
├── tests/                LLM 없이 도는 테스트 146개 (test_core.py, test_providers.py: 공급자 요청 변환·가짜 전송 계층, test_schema_contract.py: 출력이 schemas/ai_backend.py와 맞는지, test_langs.py: 다른 코드 언어, test_text.py: 지시문·여러 문서·글 문제)
├── eval/                  run_eval.py, one_job.py, check_probe.py, sets/*.json, results/*/report.md
└── samples/               valset/(검증셋 8개), make_samples.py(비정상 입력 18개를 samples/edge/에 생성), valset_lang/(다른 언어 21개), edge_lang/(비정상 입력 3개), valset_big/(긴 과제 4개), valset_text/(글 과제 4개 + 지시문)
```

---

## 백엔드에서 부르는 법

모든 LLM 호출 함수는 `async`입니다. `LLM` 객체 하나를 앱 전체에서 같이 씁니다(공급자마다 동시 호출 수를 제한하고 우선순위를 매기기 때문).

```python
from otp_ai import LLM, run_job, grade, compute_score, passed, pick_followup_point, make_followup, merge_rounds

llm = LLM(log_hook=save_llm_call)          # save_llm_call(rec: dict) -> int | None, 동기·비동기 둘 다 됨

# 업로드 시점 (백그라운드)
job = await run_job(llm, raw_bytes, filename, instructions=None, goal="explain", scope="solve",
                    on_stage=..., on_concepts=..., on_bundle=...)   # 콜백에서 DB 저장
# job.status, job.source, job.extract, job.concepts, job.bundles[cid].lesson/rubric/hints
# 공급자를 job마다 고르려면 run_job(..., provider="claude"). 결과의 job.provider·job.model을 저장해 둔다

# 같은 job의 채점·질문·구현 점검도 그 공급자로 (없으면 settings.llm_provider)
from otp_ai import use_provider
with use_provider(saved_job_provider):
    ...  # 아래 grade / make_followup / ask / check_implementation 호출

# 설명 제출 시점 (사용자가 기다림)
points, absorbed, misconceptions = await grade(llm, job.source, concept, bundle.rubric, goal, text, job_id=job_id)
score = compute_score(points, hints_used); ok = passed(score, goal)
feedback = make_feedback(points, bundle.rubric, ok, absorbed)   # 펫 말투 한두 문장 (LLM 호출 없음)
fp = pick_followup_point(points)            # None이면 전부 met
question = await make_followup(llm, concept, bundle.rubric, fp, text, job_id=job_id)
points2, _, _ = await grade(..., followup={"question": question}, answer=answer)
final = merge_rounds(points, points2)       # 2차는 포인트별로 1차보다 낮아지지 않음
```

| 함수 | 언제 | 반환 |
| --- | --- | --- |
| `ingest(raw, filename, pasted=False)` | 업로드 직후 (run_job 안에서도 부름) | `Source` 또는 `IngestError(code, message)` |
| `run_job(llm, raw, filename, *, instructions, goal, scope, job_id, source, concepts, done, on_*)` | 업로드 후 백그라운드 | `JobResult` ([runner.py](otp_ai/runner.py)) |
| `extract_concepts(llm, src, instructions, job_id, scope=)` | run_job 안 [4] | `ExtractResult` → [① 개념 목록](#-개념-목록) |
| `generate_bundle(llm, src, concept, concepts, goal, instructions, ok_bundles, job_id, on_attempt, on_regen)` | run_job 안 [6][7] | `(bundle \| None, 반려 사유, 시도 횟수)` → [② 번들](#-번들) |
| `grade(llm, src, concept, rubric, goal, explanation, *, job_id, followup=None, answer=None)` | 설명 제출 | `(points, 흡수 내역, 오해)` → [③ 채점](#-채점-결과) / 실패 시 `GradeError` |
| `pick_followup_point(points)` · `make_followup(llm, concept, rubric, point, explanation, *, job_id)` | 1차 채점 직후 | 포인트 dict / 질문 `str` |
| `merge_rounds(r1, r2)` · `compute_score(points, hints_used)` · `passed(score, goal)` | 채점 후 | 합친 points / 점수 `float`(0~100) / `bool` |
| `make_feedback(points, rubric, passed, notes=None)` | 채점 후 (LLM 호출 없음) | 펫 말투 피드백 `str` → [③ 채점](#-채점-결과) |
| `next_hint(concept, bundle, used)` | 힌트 버튼 (LLM 호출 없음) | 다음 힌트 `str` 또는 `None` |
| `ask(llm, src, concept, lesson, question, *, job_id)` | 질문하기 | 답변 마크다운 `str` (채점에 안 들어감) |
| `check_implementation(llm, src, concept, rubric, code, *, job_id)` | 구현 점검 (solve) | [⑤ 구현 점검](#-구현-점검) dict |

`run_job` 콜백과 재시작 복구:
- `on_stage(job)`: job 상태가 바뀔 때마다. `on_concepts(job)`: 개념 목록이 확정됐을 때. `on_bundle(job, b)`: 번들 상태가 바뀔 때마다(`ok`면 바로 화면에 공개 가능). `on_attempt(job, rec)`: 번들 생성 시도 하나가 끝날 때마다.
- 서버 재시작 뒤 이어서 처리하려면 `source`, `concepts`(저장해 둔 개념 목록), `done`(이미 `ok`/`failed`인 번들)을 넘기면 남은 번들만 만듭니다.
- 예외를 밖으로 던지지 않습니다. 실패는 `job.status == "failed"`와 `job.error_code`로 알립니다.

---

## 파이프라인

```
업로드 ─▶ [1] 검증·파싱 ─▶ [2] 청크 ─▶ (solve) [3] TODO 탐지
                                              │
            ┌─────────────────────────────────┘
            ▼
      [4] 개념 추출 ─▶ (solve) [5] 후처리 ─▶ 개념마다: [6] 번들 생성 ─▶ [7] 검증 ─(반려)─▶ 재생성
                                                                         └─(통과)─▶ 화면에 바로 공개
학습 화면:  [10] 설명 채점 → 추가 질문 → 2차 채점   [11] 힌트·질문   [12] 구현 점검
공통:       [8] LLM 출력 JSON 복구   [9] LLM 호출 관리(직렬, 우선순위, 기록)
```

- **개념**: 과제 파일에서 학습할 단위. `c1`, `c2`, … 순서가 곧 학습 순서입니다.
- **번들**: 개념 하나에 대한 `{lesson, rubric, hints}` 묶음입니다.
- **학습 범위**: `solve`(과제 해결에 필요한 것만, 화면 기본값)는 TODO와 그걸 푸는 데 필요한 선행 개념만, `full`(파일 전체)은 파일 전체를 다룹니다.
- 모든 단계에서 LLM은 **코드를 옮겨 쓰지 않고 줄 번호 범위만** 냅니다. 원문은 화면이 줄 번호로 직접 가져옵니다.

#### 0. 전체 흐름 — [runner.py](otp_ai/runner.py) `run_job`
- 상태는 `queued → validating → parsing → chunking → extracting → generating → ready`(실패하면 `failed`) 순서로 바뀝니다.
- 번들은 개념 순서대로 만듭니다. 앞 개념이 반려되면 그 재생성을 끝낸 뒤 다음 개념으로 넘어갑니다.
- 번들이 `ok`가 되면 바로 화면에서 열 수 있습니다. 하나라도 `ok`면 job은 `ready`, 전부 실패면 `E_NO_BUNDLES`.

#### 1. 입력 검증·파싱 — [ingest/source.py](otp_ai/ingest/source.py) `validate`, `_decode`, `parse_ipynb`, `ingest`
- 받는 입력은 `.py`, `.ipynb`와 다른 코드 언어(`.java`, `.c`/`.h`, `.cpp` 등, `.js`, `.ts`/`.tsx`, `.go`, `.rs`, ai-0.4.0)입니다. 크기, 바이너리 여부, 인코딩(UTF-8 → UTF-8-SIG → CP949 → Latin-1 순서), ipynb 구조를 검사합니다.
- 붙여넣기는 파이썬으로 파싱되지 않으면 언어를 추측합니다(`langs.guess_lang`, 파일 이름은 `pasted.java` 꼴).
- 줄을 정규화합니다: 탭은 공백 4칸으로 바꾸고, 줄 끝 공백과 제어문자를 지우고, 2000자가 넘는 줄은 자릅니다.
- ipynb는 셀을 이어 붙이고 셀 경계에 `# %% [cell N: code|markdown]` 줄을 넣습니다. 셀 출력은 버립니다.
- 문법 오류가 있어도 받습니다. 미완성 과제가 흔하기 때문입니다.

#### 2. 청크 나누기 — [ingest/source.py](otp_ai/ingest/source.py) `_ast_chunks`, `_indent_chunks`, `_split_big`, `chunk`
- 기본은 `ast`로 최상위 함수·클래스 단위로 나눕니다. 문법 오류가 있으면 들여쓰기 기준으로 나눕니다.
- ipynb는 셀 단위로 나눈 뒤 코드 셀 안을 다시 `ast`로 나눕니다. 너무 큰 청크는 고정 크기 창으로 자릅니다.
- 다른 언어는 tree-sitter([ingest/langs.py](otp_ai/ingest/langs.py) `top_items`)로 최상위 함수·클래스 단위로 나눕니다. 한정 이름은 `Class.method`, C++·Rust는 `ns::f`·`Stack::push`, Go 메서드는 `Account.Deposit`. 정의 위 주석·javadoc·`#[derive]`를 붙입니다. 파서가 없거나 ERROR 줄이 30%를 넘으면 중괄호 짝 맞추기로 나눕니다(`brace_spans`).
- 청크는 긴 파일의 개념 추출을 쪼갤 때와, 번들에 넣을 원문 범위를 정할 때 씁니다.

#### 3. TODO 탐지 (solve, 규칙 기반) — [ingest/todos.py](otp_ai/ingest/todos.py) `find_todos`, `_stub_functions`, `covered`
- LLM 없이 규칙으로 TODO 위치를 찾습니다: `START/END OF YOUR CODE` 구역, `# TODO`·`YOUR CODE HERE`·`Your implementation here`·`Complete the code`·`구현하세요` 같은 주석, `raise NotImplementedError`, 본문이 `pass`/`...`/docstring뿐인 함수.
- 함수 본문 뒤에 붙은 표시 주석(`#### Complete the code ####`)도 그 함수로 봅니다(`_trailing_end`: `ast`의 끝 줄은 마지막 문장까지라 뒤 주석이 빠지던 문제).
- 코드 줄만 봅니다(마크다운 안내문 속 "TODO"는 세지 않음). 위치마다 감싸는 함수 이름(`FCLayer.backward`)을 붙입니다.
- **추상 메서드는 TODO가 아닙니다**: `@abstractmethod`이거나, docstring에 재정의 문구(override, abstract …)가 있고 과제 표시(TODO, 구현하세요 …)가 없는 빈 함수는 건너뜁니다.
- 문법 오류가 있는 셀(뼈대 코드의 `elif ...:` 아래가 주석뿐인 경우 등)도 들여쓰기로 함수 범위를 찾아, 같은 함수의 TODO 구역들을 한 task로 묶습니다.
- 다른 언어: 같은 표시 단어를 **주석 안에서만** 찾고, 미구현 표시(`UnsupportedOperationException`, `throw new Error("Not implemented")`, `todo!()`, `unimplemented!()`, `panic("TODO")`, `assert(0 && "not implemented")`, `std::logic_error("not implemented")`)와 빈 본문 함수(생성자·소멸자 제외, C/C++는 주석이 있을 때만)를 찾습니다. 함수 바로 위 주석의 표시는 그 함수로 봅니다. 클래스 위·파일 머리 주석(과제 안내문)의 표시와 `START OF YOUR CODE` 문구는 무시합니다.
- 이 목록은 개념 추출 프롬프트에 함께 들어가고, 후처리에서 TODO 누락 검사에 씁니다.

#### 4. 개념 추출 — [generate.py](otp_ai/generate.py) `extract_concepts`, `_extract`, `plan_parts`
> 프롬프트: `EXTRACT_SYSTEM`, `MERGE_SYSTEM`, `SOLVE_EXTRACT_SYSTEM`, `SOLVE_MERGE_SYSTEM` · 정규화: [validate.py](otp_ai/validate.py) `normalize_concepts`, `dedupe_concepts`
- 원문이 컨텍스트 예산(로컬 128k, 외부 API 32k 토큰, ai-0.8.0)에 들어가면 한 번에 추출합니다. 넘으면 청크를 예산 단위로 묶어 부분별로 추출한 뒤 **병합 호출**로 중복을 합칩니다.
- 개념마다 `name`, `summary`, `kind`(todo/done/theory), `ranges`(줄 범위)를 받습니다. solve에서는 `role`(task/prereq)과 `needs`도 받습니다.
- 범위 밖 줄은 원문 범위로 자르고, 범위 없는 개념은 버립니다. 최대 30개.
- 0개면 지시를 완화해 한 번 더 시도하고, 그래도 없으면 `E_NO_CONCEPTS`.
- solve에서 TODO가 하나도 없으면 자동으로 `full`로 바꾸고 `note`로 안내합니다.

#### 5. 과제 해결 후처리 (solve) — [generate.py](otp_ai/generate.py) `finalize_solve`, `_match_name`
1. 규칙으로 찾은 TODO 중 task가 덮지 않은 것이 있으면, 그 위치를 덮는 prereq를 task로 올리거나 감싸는 함수 전체를 task로 새로 추가합니다(`origin="rule"`). → TODO 누락 0.
2. task 하나가 서로 다른 함수 여러 개를 덮으면 함수별로 나눕니다(`origin="split"`). 예: forward와 backward가 한 개념으로 합쳐진 경우.
3. `needs` 이름을 실제 선행 개념과 연결합니다(정확·포함·유사도). 아무 task도 안 쓰는 선행 개념은 버리고, 개수는 `task 수 / 2 + 1` 이하.
4. 순서: task는 원문 순서, 선행 개념은 그것을 처음 필요로 하는 task 바로 앞.
5. 함수 밖(셀 수준) 코드의 TODO는 같은 셀끼리 하나로 묶고, LLM이 붙인 task 이름을 씁니다(줄마다 `TODO (L157)` 같은 task로 쪼개지지 않음). 데코레이터가 붙은 함수(`@torch.no_grad()`)도 같은 함수로 인식합니다.
6. 개념 수 상한(30개)을 넘으면 **선행 개념부터 줄이고 task는 자르지 않습니다**(TODO 누락 0 유지). 개념 범위가 4개를 넘으면 자르지 않고 하나로 합칩니다.

#### 6. 번들 생성 — [generate.py](otp_ai/generate.py) `generate_bundle`, `bundle_excerpt`, `context_ranges`
> 프롬프트: `BUNDLE_SYSTEM`(full), `SOLVE_TASK_SYSTEM`(TODO), `PREREQ_SYSTEM`(선행 개념), `solve_bundle_user`
- 개념마다 LLM을 한 번 호출해 `{lesson, rubric, hints}`를 만듭니다.
- 원문은 파일 전체 대신 개념 범위 ±40줄과 관련 청크만 넣습니다(`OTP_BUNDLE_SOURCE=range`).

| 개념 | 레슨 블록 | 설명 과제 | 루브릭 | 힌트 |
| --- | --- | --- | --- | --- |
| full 모드 | `explain`, `code_ref`, `math`, `pitfall`, `check` | "○○을 설명해 보세요" | 2~6개 | todo만 단계별 |
| solve: task(TODO) | `requirement` → `io` → `tools` → `approach` → `pitfall` | "이 TODO를 어떻게 풀 건지 설명해 보세요" | 4~6개, 범주 4종(요구사항/입출력/핵심 단계/주의점) 각 1개 이상 | 3단계 [방향/도구/의사코드] |
| solve: prereq | `explain` + `link`(어느 TODO에서 어떻게 쓰이는지) | "○○이 TODO를 푸는 데 어떻게 쓰이는지 설명해 보세요" | 2~4개 | 없음 |

#### 7. 번들 검증·재생성 — [validate.py](otp_ai/validate.py) `normalize_lesson`, `normalize_rubric`, `validate_bundle` · [generate.py](otp_ai/generate.py) `repair_language`
- **반려**(다시 생성): JSON을 읽을 수 없음 / 필수 블록 없음 / 줄 범위 해석 불가 / 루브릭 포인트 개수가 범위 밖 / 루브릭 근거 줄이 허용 범위와 겹치지 않음 / 이미 통과한 다른 개념과 루브릭이 거의 같음 / task에서 범주 누락 / **정답 유출**(TODO 레슨·힌트에 3줄 이상 코드 블록) / **힌트 인라인 코드**(아래).
- **힌트 인라인 코드** (`hint_leaks`, `OTP_HINT_LEAK_LIMIT=2`): 미완성 과제 힌트 하나에 문장 같은 인라인 코드가 2개 이상이고 그중 대입·제어문(`` `dx = probs / N` ``, `` `for ...` ``)이 있거나, 호출만이라도 3개 이상이면 반려하고 "말로 안내하라"는 사유로 다시 만듭니다. 호출 이름 두어 개(`` `model(x)` ``, `` `.argmax(dim=1)` ``)는 쓸 도구를 알려 주는 정도라 통과합니다.
- **흡수**(고쳐서 통과): 모르는 블록 타입 → `explain` / 원문 밖 줄 번호 → 원문 끝으로 자름 / 뒤집힌 범위 정렬 / 숫자 하나면 `[n, n]` / 포인트 7개 이상이면 앞 6개 / 블록 타입 별칭(`code`→`code_ref`, `latex`→`math`, `warning`→`pitfall`, `quiz`→`check`) / 포인트 id 재부여.
- 원문에 없는 한자·가나가 섞이면 그 문장만 한국어로 고치는 짧은 호출을 한 번 합니다. 그래도 남으면 반려(Qwen 계열이 가끔 중국어를 섞음).
- 루브릭 근거로 허용하는 범위 (`OTP_RUBRIC_GROUNDING`): `excerpt`(기본) = **번들 생성 때 모델에게 보여 준 원문 줄 전체**(`excerpt_ranges`). 보여 주지 않은 줄을 인용하면 반려합니다. `concept`(예전 규칙) = 개념 범위·`code_ref`·개념 바로 앞의 마크다운 안내 셀·(선행 개념이면) 그것을 쓰는 TODO 줄만.
- 반려되면 반려 사유를 프롬프트에 넣어 최대 2회(`OTP_MAX_REGEN`) 다시 만듭니다. 최종 실패한 개념은 화면에서 원문 위치만 보여 주고 건너뜁니다.
- 검증 강도 `OTP_VALIDATION`: `lenient`(중복·언어 검사 없음) / `normal` / `strict`(범위 밖 줄 반려, code_ref 필수, 포인트 3~5개).

#### 8. LLM 출력 JSON 복구 — [jsonfix.py](otp_ai/jsonfix.py) `extract_json` · 호출 래퍼 [generate.py](otp_ai/generate.py) `call_json`
1. `<think>` 태그 제거 → 2. LaTeX 역슬래시 보정(`\frac`이 JSON에서 `\f`로 읽히는 문제) → 3. 코드 펜스 제거 → 4. 바깥 `{`부터 짝이 맞는 `}`까지 추출 → 5. 후행 쉼표 제거 → 6. 문자열 안 큰따옴표 이스케이프 → 7. 잘린 JSON 닫기.
- 잘린 JSON 닫기로만 읽혔는데 모델이 정상 종료(`stop`)했다면 중간이 깨진 것으로 보고 정확한 사유("JSON 문법 오류")로 반려합니다. 생각만 하다 끝나 본문이 빈 출력도 반려합니다.

#### 9. LLM 호출 관리 — [llm.py](otp_ai/llm.py) `PriorityLock`, `LLM.chat`, `_call_openai`, `_call_claude`, `use_provider`, `_log`
- 공급자는 호출마다 정합니다: `use_provider(p)` 블록(같은 asyncio 태스크와 그 자식) 안이면 `p`, 아니면 `settings.llm_provider`. `run_job(provider=...)`은 job 전체를 이 블록으로 감쌉니다.
  - `local`: OpenAI 호환 `/v1/chat/completions` (strata, llama.cpp). `reasoning_effort`, `chat_template_kwargs` 사용.
  - `gpt`: OpenAI Chat Completions. `max_completion_tokens`, temperature 안 보냄. 모델이 거부한 인자(400 응답에 이름이 나오면)는 빼고 다시 보내고, 다음부터는 처음부터 뺍니다.
  - `claude`: anthropic SDK 스트리밍. adaptive thinking, `effort`(reasoning 값에서), 시스템 프롬프트 캐시, temperature 안 보냄. 과부하(529)는 재시도 대상.
- 종료 사유는 공급자와 상관없이 `stop` / `length` / `refusal`로 맞춥니다. 연결 실패·5xx·429·529는 최대 3회 재시도.
- 공급자마다 동시 호출 수가 다릅니다: `local` 1(GPU 하나라 직렬), `gpt`·`claude` 4. 자리가 없으면 사용자가 기다리는 호출(채점·추가 질문·질문·구현 점검, `PRIORITY_INTERACTIVE`)이 생성 호출보다 먼저 자리를 받습니다. 그래서 API 공급자에서는 질문이 생성을 기다리지 않습니다.
- 모든 호출 기록을 `log_hook`에 넘깁니다. 키는 [데이터 규약 ⑦](#-llm-호출-기록)에 있습니다.

#### 10. 설명 채점 (1차 → 추가 질문 → 2차) — [grading.py](otp_ai/grading.py) `grade`, `make_followup`, `merge_rounds`, `compute_score`, `is_code_only`
> 프롬프트: `GRADE_SYSTEM`, `grade_user`, `PLAN_GRADE_NOTE`, `FOLLOWUP_SYSTEM` · 정규화: [validate.py](otp_ai/validate.py) `normalize_grade`
- 루브릭 포인트마다 `met`(1) / `partial`(0.5) / `missing`(0)으로 판정합니다. 채점 temperature는 0.1.
- 누락이나 부분인 포인트가 있으면 그중 하나로 추가 질문을 만듭니다(루브릭 문장을 그대로 노출하면 기본 질문으로 바꿈). 답을 받으면 2차 채점을 하고, 포인트별로 1차보다 낮아지지 않게 합칩니다.
- task는 "구현 계획 설명"으로 채점합니다. 코드가 없어도 계획이 맞으면 `met`입니다. 말로 된 설명 없이 코드만 붙여 넣으면 최대 `partial`입니다(`is_code_only`).
- 학생 입력은 `<student>` 태그로 격리합니다. 그 안의 "다 met으로 해줘" 같은 지시는 무시합니다. 레슨 대화(질문하기)는 채점기에 넣지 않습니다.
- 출력 해석에 실패하면 1회 재시도, 그래도 실패하면 `GradeError`(백엔드는 `E_GRADE_FAILED`로 응답, 점수 기록 안 함).

#### 11. 힌트·질문 — [grading.py](otp_ai/grading.py) `next_hint`, `ask`
- 힌트는 LLM을 새로 부르지 않고 번들에 미리 만든 것을 하나씩 엽니다. TODO는 `[방향]` → `[도구]` → `[의사코드]` 순서. 힌트가 다 떨어졌거나 TODO가 아닌 개념이면 루브릭 포인트를 하나씩 공개합니다.
- 질문하기는 레슨 내용을 근거로 답하는 튜터입니다. 이 대화는 채점에 들어가지 않습니다. solve 레슨 블록(`io`/`tools`/`approach`)도 평문으로 펼쳐 넣습니다(`lesson_plaintext`).
- **정답 유출 방지**: TODO 개념이면 정답 줄을 인라인 코드로도 나열하지 말라는 규칙(`ASK_TODO_RULE`)을 붙입니다. 답에 코드 줄(코드 블록 줄 + 대입·호출·제어문 인라인 코드, `code_leak_lines`)이 3개 이상이면 한 번 다시 만들고(`ask_retry`), 그래도 많으면 코드 블록을 지웁니다. 정답 코드를 달라고 하면 거절하고 막힌 곳을 묻습니다.
- 원문에 없는 한자·가나가 섞이면 짧은 교정 호출로 한국어로 고칩니다(`fix_language`).

#### 12. 구현 점검 (solve) — [grading.py](otp_ai/grading.py) `check_implementation`, `syntax_check`
> 프롬프트: `IMPL_CHECK_SYSTEM`, `impl_check_user`
1. 로컬 문법 검사: 코드를 실행하지 않고 `ast.parse`만 합니다. 함수 본문만 붙여 넣어도 함수로 감싸 다시 검사합니다. 다른 언어는 tree-sitter로 보고 조각은 언어별 틀(Java 클래스·메서드, C 함수, Go `package main`, Rust `impl`)로 감싸 다시 봅니다. 파서가 없는 언어는 검사하지 않습니다(`syntax_ok: null`).
1-2. import·이름 검사(`import_check`): 원문 파일의 import 문을 프롬프트에 "이미 있음"으로 넣습니다. 파이썬은 제출 코드가 쓰는 이름을 원문 파일·제출 코드·내장 이름과 대조해, 어디에도 없으면 "실행하면 NameError"를 `issues` 맨 앞에 넣고 `looks_correct`를 `needs_work`로 낮춥니다. 학생 코드 조각만 보고 파일 맨 위 import가 없다고 오판하던 문제를 막습니다.
2. LLM이 루브릭 포인트를 체크리스트로 삼아 항목마다 `ok` / `issue` / `unknown`을 매기고, 문제점과 다음 할 일을 씁니다. "코드의 동작만 본다, 주석 없음은 문제 아님".
- 응답의 코드 블록은 지웁니다(정답 유출 방지). 문법 오류가 있으면 `looks_correct`라고 해도 `needs_work`로 낮춥니다. 점수는 매기지 않습니다.

---

## 데이터 규약

AI 함수는 Python `dict`/`list`를 주고받습니다. 모델 정의(필드·타입·검사 규칙)는 [`schemas/ai_backend.py`](../schemas/ai_backend.py)에 있고, `ai/tests/test_schema_contract.py`가 실제 출력을 그 모델로 검증합니다. 아래 예시 ①②는 검증셋 [03_text_stats.py](samples/valset/03_text_stats.py)를 solve 모드로 돌린 실제 출력입니다(긴 문장은 줄임). ③부터의 학생 답과 채점 내용은 모양을 보여 주려고 만든 예시입니다.

### 공통 값

| 대상 | 형식 / 값 |
| --- | --- |
| job id | 12자리 16진수 (`run_job`이 만들거나 `job_id=`로 넘김) |
| 개념 id | `c1`, `c2`, … (순서 = 학습 순서) |
| 루브릭 포인트 id | `p1`, `p2`, … (개념 안에서) |
| 줄 범위 | `[start, end]`, 1부터, 양 끝 포함. 정규화된 원문(`Source.lines`) 기준 |
| job 상태 | `queued → validating → parsing → chunking → extracting → generating → ready` / `failed` |
| 번들 상태 | `pending → generating → ok` / `→ regenerating → ok` / `failed` |
| 학습 목표 `goal` | `flow`(흐름만 이해, 50점) / `explain`(설명할 수 있게, 65점, 기본) / `exam`(시험 대비, 80점) — ai-1.5.0 전에는 50/70/85 |
| 학습 범위 `scope` | `solve`(과제 해결에 필요한 것만) / `full`(파일 전체, 함수 기본값) |
| 개념 종류 `kind` | `todo`(구현 필요) / `done`(구현됨) / `theory`(마크다운 셀 등 이론) |
| 개념 역할 `role` | solve만: `task`(풀 TODO, kind는 항상 `todo`) / `prereq`(선행 개념). full이면 `null` |
| 루브릭 범주 `category` | task만: `requirement`(요구사항) / `io`(입출력) / `steps`(핵심 단계) / `caution`(주의점) |
| 채점 결과 | `met`(1) / `partial`(0.5) / `missing`(0). 값은 영어, 화면은 한국어 |
| 구현 점검 | 판정 `looks_correct` / `needs_work` / `incomplete`, 항목별 `ok` / `issue` / `unknown` |

### 실패 원인 코드

| 코드 | 단계 | 의미 |
| --- | --- | --- |
| `E_EMPTY` | 검증 | 내용이 비었거나 공백뿐 |
| `E_UNSUPPORTED_TYPE` | 검증 | 지원하지 않는 확장자/형식 |
| `E_TOO_LARGE` | 검증 | 크기 초과 |
| `E_BINARY` | 검증 | 텍스트가 아닌 파일 |
| `E_DECODE` | 검증 | 인코딩 해석 불가 |
| `E_IPYNB_INVALID` | 검증 | ipynb JSON 구조가 아님 |
| `E_LLM_UNAVAILABLE` | 개념/번들 | LLM 서버 연결 실패(재시도 후) |
| `E_NO_CONCEPTS` | 개념 | 학습할 개념을 하나도 찾지 못함 |
| `E_NO_BUNDLES` | 번들 | 모든 개념의 번들이 최종 실패(하나라도 `ok`면 `ready`) |
| `E_GRADE_FAILED` | 채점 | `GradeError`: 채점 출력을 2회 모두 해석하지 못함(점수 기록 안 함) |
| `E_INTERNAL` | 전체 | 예상 못 한 오류 (`error_message`에 traceback) |

### 점수와 통과 기준
- 개념 점수 = (핵심 포인트 평균 × 0.9 + 디테일 포인트 평균 × 0.1) × 100 − 힌트 1회당 10점(최저 0). `compute_score(points, hints_used)`
  - met = 1, partial = 0.5, missing = 0. 비중은 `config.CORE_SHARE`(ai-1.5.0, 근거는 아래 "ai_patch" 절).
  - 루브릭에 `core` 표시가 없거나(예전 번들) 한쪽 묶음이 비면 예전처럼 포인트 평균 × 100.
- 최종 점수 = 추가 질문 후 2차 채점이 있으면 그것(`merge_rounds`로 합친 것), 없으면 1차.
- 통과 = 학습 목표별 기준 이상 (`passed(score, goal)`). 채점 프롬프트의 엄격도도 목표에 따라 바뀝니다.
- 약점 개념 = 통과 기준 미달 또는 `missing` 포인트가 있는 개념.

### 입력 규약 (`ingest`)

| 항목 | 규약 |
| --- | --- |
| 형식 | `.py`, `.ipynb`, `.java`, `.c`·`.h`, `.cpp`·`.cc`·`.cxx`·`.hpp`·`.hh`·`.hxx`, `.js`·`.mjs`·`.cjs`·`.jsx`, `.ts`·`.mts`·`.cts`·`.tsx`, `.go`, `.rs` (`otp_ai.ingest.langs.CODE_EXTS` + `.ipynb`). 그 밖의 확장자·PDF는 `E_UNSUPPORTED_TYPE` |
| 붙여넣기 (`pasted=True`) | 최대 300,000자. 파일명 없으면 `pasted.py`. 내용이 ipynb JSON이면 ipynb, 파이썬으로 파싱되지 않으면 언어를 추측해 `pasted.java` 등. 언어를 고르게 하려면 `filename="pasted.java"`처럼 넘김 |
| 파일 크기 | 코드 파일 2 MB, `.ipynb` 20 MB(원본 기준, 셀 출력은 버리고 소스만 사용) |
| 안내문 `instructions` | 선택, 최대 20,000자 (백엔드가 요청에서 검사) |
| 설명 / 질문 / 구현 점검 코드 | 최대 2,000자 / 2,000자 / 20,000자 (백엔드가 요청에서 검사, `settings.max_*`) |

`Source` (원문, 화면의 원문 뷰어도 이걸 씀):

```json
{"filename": "04_kmeans.ipynb", "kind": "ipynb",
 "lines": ["# %% [cell 1: markdown]", "# 과제 4: K-평균 군집화", "..."],
 "cells": [{"index": 1, "type": "markdown", "start": 1, "end": 9}, {"index": 2, "type": "code", "start": 10, "end": 16}],
 "chunks": [{"kind": "function", "name": "init_centroids", "start": 18, "end": 27}],
 "documents": [{"id": "d1", "name": "04_kmeans.ipynb", "kind": "code", "lang": "python", "start": 1, "end": 80,
                "segments": [{"type": "text", "start": 1, "end": 9, "label": "cell 1", "index": 1, "head": true, "subtype": "markdown"},
                             {"type": "code", "start": 10, "end": 16, "label": "cell 2", "index": 2, "head": true, "subtype": "code"}]}]}
```

- `documents`(ai-0.3.0): 입력을 문서 리스트로 적은 것. 지금은 항상 문서 1개이고 `cells`와 같은 정보입니다. 다음 단계(지시문 + 코드 여러 문서, PDF 페이지)에서 문서가 여러 개가 되며, 줄 번호는 문서를 이어 붙인 전역 번호입니다. 새 화면 코드는 `documents`를 쓰고, `kind`·`cells`는 호환용으로 남깁니다.
- `kind: "code"`(ai-0.4.0)는 파이썬 밖의 코드 언어입니다. 언어는 `documents[0].lang`(`java`, `c`, `cpp`, `javascript`, `typescript`, `tsx`, `go`, `rust`)이고, 화면 강조용 highlight.js 이름은 `otp_ai.ingest.langs.LANGS[lang].hljs`, 표시 이름은 `langs.label(lang)`입니다. `Source.lang`이 첫 코드 문서의 언어를 돌려줍니다.
- 예전에 저장한 `Source`에 `documents`가 없어도 `otp_ai.Source(...)`로 되살리면 `kind`·`cells`에서 다시 계산합니다.

### ① 개념 목록
`extract_concepts(...)` → `ExtractResult` (run_job에서는 `job.extract`, `job.concepts`)

```json
{
  "scope": "solve",
  "note": null,
  "todo_sites": [{"start": 16, "end": 18, "kind": "stub", "where": "word_freq"}],
  "concepts": [
    {"id": "c1", "name": "tokenize", "summary": "소문자화 후 영문/숫자 단어를 추출하는 이미 구현된 함수",
     "kind": "done", "role": "prereq", "ranges": [[11, 13]], "needs": [], "used_by": ["c2"], "origin": null, "order": 1},
    {"id": "c2", "name": "word_freq", "summary": "단어 리스트를 받아 단어별 등장 횟수 딕셔너리를 반환하는 함수 구현",
     "kind": "todo", "role": "task", "ranges": [[16, 18]], "needs": ["c1"], "used_by": [], "origin": null, "order": 2}
  ]
}
```

| 구성 요소 | 예시 | 의미 |
| --- | --- | --- |
| `scope` | `"solve"` | 실제로 적용된 범위. solve로 요청해도 TODO가 없으면 `"full"` |
| `note` | `null` / `"TODO를 찾지 못해 파일 전체로…"` | 범위가 바뀐 이유(화면 안내용) |
| `title` | `"텍스트 통계 함수 구현"` | 과제 제목(없으면 파일명) |
| `todo_sites[]` | `{"start":16,"end":18,"kind":"stub","where":"word_freq"}` | 규칙으로 찾은 TODO 위치. `kind`는 `region` / `marker` / `stub` |
| `concepts[].order` | `2` | 학습 순서, 1부터. 목록 순서와 같음 |
| `concepts[].ranges` | `[[16, 18]]` | 원문 줄 범위 |
| `concepts[].needs` / `used_by` | `["c1"]` / `["c2"]` | task가 필요로 하는 선행 개념 / 선행 개념을 쓰는 task |
| `concepts[].origin` | `null` / `"rule"` / `"split"` | 규칙으로 추가됐거나 함수별로 나뉜 개념 |

### ② 번들
`generate_bundle(...)` → `(bundle | None, 반려 사유, 시도 횟수)` (run_job에서는 `job.bundles[cid]`의 `lesson`, `rubric`, `hints`)

```json
{
  "lesson": {
    "concept_id": "c2",
    "title": "word_freq: 단어 빈도 딕셔너리 만들기",
    "blocks": [
      {"type": "requirement", "text": "`word_freq`는 이미 `tokenize`를 거친 단어 리스트를 받아, 각 단어가 몇 번 나왔는지를 나타내는 딕셔너리를 반환해야 합니다."},
      {"type": "io",
       "inputs":  [{"name": "words", "type": "list[str]", "shape": "(N,)", "desc": "tokenize로 얻은 단어 리스트. 중복이 있을 수 있음"}],
       "outputs": [{"name": "반환값", "type": "dict[str, int]", "shape": "(V,)", "desc": "키: 단어, 값: 등장 횟수"}],
       "note": "입력 리스트에 단어가 하나도 없으면 빈 딕셔너리를 반환해야 합니다."},
      {"type": "tools", "items": [{"name": "collections.Counter", "why": "L0008에서 이미 import되어 있음"}]},
      {"type": "code_ref", "file": null, "lines": [16, 18], "note": "pass를 지우고 구현할 위치입니다."},
      {"type": "approach", "steps": ["Counter를 쓰는 방법: …", "수동으로 쓰는 방법: 빈 딕셔너리를 만들고 words를 순회하며 1씩 올립니다.", "…"]},
      {"type": "pitfall", "text": "Counter는 없는 키를 조회하면 KeyError가 아니라 0을 반환합니다."},
      {"type": "check", "text": "word_freq(['a','b','a','c','b','a'])의 결과가 {'a': 3, 'b': 2, 'c': 1}인지 확인하세요."}
    ]
  },
  "rubric": {
    "concept_id": "c2",
    "task": "`word_freq`를 어떻게 구현할지 설명해 보세요 — 무엇을 계산하고, 입출력은 어떻고, 어떤 단계로 풀며, 무엇을 조심할지.",
    "points": [
      {"id": "p1", "category": "requirement", "lines": [16, 18], "text": "단어별 등장 횟수를 담은 딕셔너리를 반환해야 한다는 요구사항을 파악한다.", "core": true},
      {"id": "p2", "category": "io",          "lines": [16, 18], "text": "입력은 str 리스트, 출력은 dict[str, int]이며 빈 입력 시 빈 딕셔너리를 반환한다.", "core": false},
      {"id": "p3", "category": "steps",       "lines": [16, 18], "text": "Counter(words) 또는 dict.get 패턴으로 순회하며 센다.", "core": true},
      {"id": "p4", "category": "caution",     "lines": [16, 18], "text": "없는 키 접근 시 KeyError를 피하는 방법을 언급한다.", "core": false}
    ],
    "misconceptions": ["반환값을 [(word, count), ...] 리스트로 만드는 경우"]
  },
  "hints": [
    "방향: 이 함수가 '세는' 작업이라는 점을 먼저 생각하세요.",
    "도구: L0008에서 이미 Counter를 import했습니다. 직접 구현한다면 dict.get(key, 0) + 1 패턴을 쓰세요.",
    "의사코드: (1) 빈 딕셔너리 준비 (2) words 순회 (3) 있으면 +1, 없으면 1 (4) 반환"
  ]
}
```

| 구성 요소 | 의미 |
| --- | --- |
| `lesson.blocks[]` | 레슨 본문. 블록 타입은 아래 표 |
| `rubric.task` | 설명하기 화면에 보여 줄 과제 문구 |
| `rubric.points[]` | 채점 기준. **채점 전까지 화면에 숨김**(힌트로 공개되는 경우 제외) |
| `rubric.points[].core` | ai-1.5.0. `true` = 핵심(무엇을 하는지·중심 원리), `false` = 디테일. 루브릭마다 1~2개, 포인트 수의 절반 이하(`validate.fix_core`가 맞춤: 없으면 p1, 많으면 앞에서부터 자름) |
| `rubric.misconceptions` | 흔한 오해. 학생이 이걸 말하면 채점 결과의 오해 목록에 들어감 |
| `hints[]` | todo 개념의 단계별 힌트(task는 3개). 다른 개념은 `[]` |
| 실패 시 | `(None, ["루브릭 포인트가 레슨 범위와 겹치지 않음", …], 3)` → 번들 `failed`, `fail_reason` |

**레슨 블록 타입** (검증: [validate.py](otp_ai/validate.py) `normalize_lesson`)

| `type` | 필드 | 의미 |
| --- | --- | --- |
| `explain` | `text`: 마크다운(수식 `$…$` 가능) | 설명 문단 |
| `code_ref` | `lines: [16, 18]`, `note`, `file` | 원문 해당 줄을 강조해 보여 줌(코드는 원문에서 가져옴) |
| `math` | `latex` | 수식 |
| `pitfall` | `text` | 주의할 점 / 흔한 실수 |
| `check` | `text` | 스스로 확인해 볼 질문 |
| `requirement` | `text` | (task) 이 TODO가 무엇을 요구하는지 |
| `io` | `inputs`/`outputs`: `[{name, type, shape, desc}]`, `note` | (task) 입출력 표 |
| `tools` | `items: [{name, why}]` | (task) 쓸 수 있는 함수·선행 개념 |
| `approach` | `steps: [str]` | (task) 풀이 방향 3~6단계(코드 없음) |
| `link` | `text` | (prereq) 어느 TODO에서 어떻게 쓰이는지 |

LLM이 만든 텍스트는 화면에서 `innerHTML`로 직접 넣지 않습니다. 마크다운은 정화(DOMPurify 등) 후 표시합니다.

### ③ 채점 결과
`grade(...)` → `(points, 흡수 내역, 오해)`

```json
[
  {"id": "p1", "result": "met",     "core": true,  "reason": "'단어마다 몇 번 나왔는지 세서 딕셔너리로 돌려준다'고 정확히 설명함"},
  {"id": "p2", "result": "partial", "core": false, "reason": "출력이 딕셔너리라고만 했고 빈 입력 처리는 언급하지 않음"},
  {"id": "p3", "result": "met",     "core": true,  "reason": "Counter로 한 번에 센다고 설명함"},
  {"id": "p4", "result": "missing", "core": false, "reason": "주의할 점을 언급하지 않음"}
]
```

| 구성 요소 | 의미 |
| --- | --- |
| `id` | 루브릭 포인트 id. 루브릭 포인트와 1:1(빠진 포인트는 `missing`으로 채움) |
| `result` | `met` / `partial` / `missing` |
| `core` | ai-1.5.0. 루브릭 포인트의 `core`를 그대로 옮긴 값(점수 배점용). 예전 루브릭이면 없음 |
| `reason` | 판정 근거 한 문장(학생 표현 인용) |
| 흡수 내역 | 채점 출력 보정 내역(`id_by_position`, `code_only_cap` 등, 디버깅용) |
| 오해 | 학생이 말한 흔한 오해 목록 |

**피드백 문장** — `make_feedback(points, rubric, passed, notes)` → 펫 말투 한두 문장 (규칙 기반, LLM 호출 없음)

| 경우 | 예시 |
| --- | --- |
| 전부 met | `"완벽해! 4개 포인트를 전부 설명했어."` |
| 통과했지만 빠진 것 있음 | `"잘 설명했어! 다만 '주의점' 부분이 빠졌어."` |
| 통과 못 함, 맞은 것 있음 | `"3개는 잘 짚었어. 그런데 '입출력' 부분이 조금 부족했어."` |
| 맞은 것 없음 | `"아직 핵심이 잘 안 보여. 레슨을 다시 보고 설명해 줄래?"` |
| 코드만 붙여 넣음 (`notes`에 `code_only_cap`) | `"코드는 봤어! 그런데 코드만 말고, 어떻게 동작하는지 말로도 설명해 줄래?"` |

포인트 이름은 task면 범주(요구사항/입출력/핵심 단계/주의점), 아니면 포인트 문장 앞부분(30자 이내)입니다. 채점 후에는 포인트가 공개되므로 문장 일부가 보여도 됩니다.

### ④ 추가 질문
`pick_followup_point(points)` → 첫 `missing`, 없으면 첫 `partial`, 없으면 `None`
`make_followup(...)` → `"빈 리스트가 들어오면 word_freq는 뭘 돌려줘야 할까?"` (펫 말투, 최대 300자)

### ⑤ 구현 점검
`check_implementation(...)` →

```json
{
  "syntax_ok": true, "syntax": "문법 오류 없음 (함수 본문으로 해석)",
  "imports": {"checked": true, "file_imports": ["import heapq", "from collections import Counter"],
              "used_imports": ["from collections import Counter"], "undefined": [], "note": null},
  "items": [
    {"id": "p1", "category": "requirement", "text": "단어별 등장 횟수를…", "status": "ok", "comment": "단어별 횟수를 세어 딕셔너리로 반환함"},
    {"id": "p2", "category": "io", "text": "입력은 str 리스트…", "status": "issue", "comment": "Counter 대신 리스트를 반환하고 있어 출력 형식이 다름"}
  ],
  "issues": [{"line": 3, "text": "return 위치가 for문 안에 있어 첫 단어만 처리됨"}],
  "verdict": "needs_work",
  "next_step": "return을 반복문 밖으로 옮긴 뒤 다시 점검해 보세요.",
  "llm_ok": true
}
```

| 구성 요소 | 의미 |
| --- | --- |
| `syntax_ok`, `syntax` | 로컬 문법 검사(실행 안 함). `null`이면 그 언어는 검사하지 않음 (ai-0.4.0) |
| `imports` | import·이름 검사 (ai-0.4.0). `undefined`가 있으면 `issues` 맨 앞에 안내가 들어감. 다른 언어는 `checked: false`, `file_imports`만 |
| `items[]` | 루브릭 포인트별 점검 `ok` / `issue` / `unknown` |
| `issues[]` | 체크리스트 밖 문제(제출 코드 기준 줄, 모르면 `null`) |
| `verdict` | `looks_correct` / `needs_work` / `incomplete` |
| `next_step` | 다음에 할 일 한 문장(코드 없음) |
| `llm_ok` | `false`면 LLM 점검 실패, 문법 검사만 유효 |

### ⑥ 힌트·질문

| 함수 | 반환 예시 | 의미 |
| --- | --- | --- |
| `next_hint(concept, {"hints", "rubric"}, used)` | `"[도구] L0008에서 이미 Counter를…"` / `None` | 다음 힌트(LLM 호출 없음). 사용 1회당 −10점 |
| `ask(...)` | `"Counter는 dict를 상속해서…"` | 레슨 근거 튜터 답변(마크다운) |

### ⑦ LLM 호출 기록
`LLM(log_hook=f)`이면 호출마다 `f(rec)`를 부릅니다. 저장 위치(DB 테이블, 파일)는 부르는 쪽이 정합니다.

| 키 | 의미 |
| --- | --- |
| `purpose` | `extract`, `extract_merge`, `bundle`, `bundle_regen`, `lang_fix`, `grade1`, `grade2`, `followup`, `ask`, `ask_retry`, `submit`, `impl_check` (`two_stage`면 뒤에 `:free` / `:to_json`) |
| `job_id`, `concept_id`, `attempt` | 어느 job·개념의 몇 번째 시도인지 |
| `model`, `request` | `"공급자:모델"`(예: `local:strata`, `claude:claude-opus-5-5`), 요청 본문 전체(메시지 원문 포함). 키는 들어가지 않음 |
| `output`, `reasoning` | 출력 원문, 생각 과정 원문 |
| `prompt_tokens`, `completion_tokens`, `finish_reason`, `latency_ms` | 토큰 수, 종료 사유(`stop`/`length`/`refusal`), 지연 |
| `error`, `created_at` | 실패 시 오류, 유닉스 초 |

---

### 프론트 화면 ↔ AI 출력 대응

프론트 홈 화면(`frontend_v1`)은 이전 스키마 초안(`schemas/models.py` ③④)의 이름으로 만들어져 있습니다. 백엔드가 아래처럼 바꿔 넘기거나, 프론트가 이 이름을 그대로 쓰면 됩니다.

| 프론트 (`mock.js`) | AI 출력 | 비고 |
| --- | --- | --- |
| `generation.artifact_id` (과제 제목으로 표시) | `job.title` | 과제 제목(LLM이 만든 것, 없으면 파일명). id는 `job.job_id` |
| `concepts[].concept_id` | `concepts[].id` | `c1`, `c2`, … |
| `concepts[].order` | `concepts[].order` | 같음 |
| `concepts[].title` | `concepts[].name` | |
| `concepts[].summary` | `concepts[].summary` | 같음 |
| `concepts[].explain_task.prompt` | `bundles[cid].rubric.task` | **번들이 `ok`일 때만 있음**. 생성 중·실패 개념은 없음 |
| `grades[].score` (0~1, 화면에서 ×100) | `compute_score(...)` (0~100, 힌트 감점 포함) | 화면에서 ×100 하지 않음 |
| `grades[].passed` | `passed(score, goal)` | 기준은 학습 목표별 50/65/80 (ai-1.5.0) |
| `grades[].follow_up` | `make_followup(...)` | 전부 met이면 없음(`null`) |
| `grades[].feedback` | `make_feedback(...)` | |
| `grades[].attempt`, `generation.schema_version` | 없음 | `attempt`는 백엔드가 셈. `schema_version`은 쓰지 않음 |

화면에 넣을 때 주의: 개념 이름, 요약, 설명 과제, 피드백, 추가 질문은 모두 **사용자가 올린 파일을 읽은 LLM이 만든 글**입니다(프롬프트 주입 가능). `innerHTML`이나 HTML 속성 문자열에 그대로 넣지 말고 `textContent`로 넣습니다.

## 설정

모두 환경 변수로 덮어씁니다([config.py](otp_ai/config.py)). **LLM 주소와 키는 저장소에 쓰지 않습니다.**

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `OTP_LLM_PROVIDER` | `local` | 기본 공급자 `local` / `gpt` / `claude` / `fake` (예전 값 `openai`는 `local`로 읽음) |
| `OTP_LLM_BASE_URL` | `http://127.0.0.1:8100/v1` | 로컬 LLM 서버 주소 |
| `OTP_LLM_API_KEY` | `none` | 로컬 LLM 서버 키 |
| `OTP_LLM_MODEL` | `strata` | 로컬 요청에 넣을 모델 이름 |
| `OTP_LLM_CONCURRENCY` | `1` | 로컬 동시 호출 수 (GPU 하나면 1) |
| `OTP_LLM_TIMEOUT` / `OTP_LLM_RETRIES` | `900` / `3` | 호출 제한 시간(초) / 재시도 횟수 (모든 공급자) |
| `OTP_GPT_API_KEY` (또는 `OPENAI_API_KEY`) | 없음 | GPT 키. 없으면 `gpt`를 쓸 수 없음 (`provider_configured`) |
| `OTP_GPT_MODEL` / `OTP_GPT_BASE_URL` / `OTP_GPT_CONCURRENCY` | `gpt-5.1` / `https://api.openai.com/v1` / `4` | GPT 모델 이름(**확정 전 임시값**) / 주소 / 동시 호출 수 |
| `OTP_CLAUDE_API_KEY` (또는 `ANTHROPIC_API_KEY`) | 없음 | Claude 키. `pip install -e ".[api]"` 필요 |
| `OTP_CLAUDE_MODEL` / `OTP_CLAUDE_CONCURRENCY` | `claude-opus-5-5` / `4` | Claude 모델 / 동시 호출 수 |
| `OTP_CLAUDE_FALLBACKS` | `1` | 과부하 때 서버 쪽 대체 모델 사용 (지원 모델만) |
| `OTP_CONTEXT_TOKENS` | `131072` | 로컬 모델로 원문을 한 번에 넣을 수 있는 예산 (서버 컨텍스트 196k) |
| `OTP_API_CONTEXT_TOKENS` | `32768` | 외부 API·가짜 LLM의 호출당 예산. 크레딧 충전 후 `131072`로 올릴 예정, 그 전까지 긴 원문은 나눠 추출 |
| `OTP_MAX_INPUT_TOKENS` | `120000` | 원문 예상 토큰이 넘으면 거부 (`E_TOO_LARGE`, 모든 공급자) |
| `OTP_MAX_INPUT_TOKENS_RAG` | `300000` | 검색(`OTP_RETRIEVE`)이 켜져 있을 때 원문 상한. 검색을 끄면 `OTP_MAX_INPUT_TOKENS` (v3-3) |
| `OTP_ARCHIVE_MAX_BYTES` / `_TOTAL_BYTES` / `_ENTRIES` / `_FILES` / `_RATIO` | 50MB / 200MB / 5000 / 200 / 100 | 압축 파일 한 개 크기 / 푼 합 / 항목 수 / 걸러 낸 뒤 파일 수 / 압축률 (v3-2) |
| `OTP_RETRIEVE` | `bm25,symbol` | 켤 검색기 `bm25`·`symbol`·`vector`·`rerank` (빈 값이면 검색 끔) (v3-3) |
| `OTP_RETRIEVE_MIN_TOKENS` | `24000` | 원문이 이보다 크거나 문서가 6개 이상일 때만 검색 (작은 입력은 요청 그대로) |
| `OTP_RETRIEVE_BUDGET_BUNDLE` / `_QA` / `_CHECK` | `8000` / `6000` / `6000` | 번들·질문 답·답안 점검에 넣는 검색 조각 토큰 |
| `OTP_RETRIEVE_TIMEOUT` | `30` | 임베딩·reranker 서버 호출 제한 시간(초). 넘으면 그 단계만 건너뜀 |
| `OTP_EMBED_PROVIDER` / `_BASE_URL` / `_MODEL` / `_API_KEY` | `none` | 임베딩 서버 (`openai_compat`: `/v1/embeddings`를 말하는 아무 서버). 기본 없음 |
| `OTP_RERANK_PROVIDER` / `_BASE_URL` / `_MODEL` / `_API_KEY` | `none` | reranker (`openai_compat`: `/rerank`·`/v1/rerank`, TEI 꼴도 / `llm`: LLM으로 순위). 기본 없음 |
| `OTP_SUBMIT_HOLLOW_RETRIES` | `1` | 답안 점검 지적이 예시를 지운 뒤 비면 다시 점검하는 횟수 |
| `OTP_JSON_MODE` | `direct` | `direct`(JSON 직접 출력) / `two_stage`(자유 텍스트→JSON 변환) |
| `OTP_BUNDLE_SOURCE` | `range` | 번들 생성 시 원문 `full`(전체) / `range`(개념 범위+주변) |
| `OTP_REGEN_SCOPE` | `bundle` | 재생성 시 `bundle`(전체) / `component`(실패한 lesson 또는 rubric만) |
| `OTP_VALIDATION` | `normal` | 검증 강도 `lenient` / `normal` / `strict` |
| `OTP_MAX_REGEN` | `2` | 번들당 재생성 최대 횟수(첫 생성 제외) |
| `OTP_MAX_CONCEPTS` | `30` | 개념 최대 개수 |
| `OTP_RUBRIC_GROUNDING` | `excerpt` | 루브릭 근거 허용 범위 `excerpt`(모델에게 보여 준 원문) / `concept`(예전 규칙) |
| `OTP_HINT_LEAK_LIMIT` | `2` | 힌트 인라인 코드 반려 기준 (0이면 끔, 파이프라인 7번 참고) |
| `OTP_REASONING_GEN` / `OTP_REASONING_GRADE` | `low` / `low` | 생성·채점 호출의 생각 수준(none/low/medium/high) |
| `OTP_MAX_TOKENS_EXTRACT` / `_BUNDLE` / `_GRADE` / `_CHAT` | `12000` / `10000` / `6000` / `4000` | 호출별 최대 출력 토큰 |
| `OTP_TEMP_GEN` / `OTP_TEMP_GRADE` | `0.6` / `0.1` | 생성·채점 temperature |

---

## 평가

```bash
python -m eval.run_eval --set all                                   # 검증셋 + 비정상 입력 + 채점 정답 세트
python -m eval.run_eval --set valset --scope solve                  # 과제 해결 모드 (+ 구현 점검 정답 세트)
python -m eval.run_eval --set valset --files 01_fc_layer.py --opt json_mode=two_stage --tag twostage --repeat 3
python -m eval.one_job <파일> [goal] [scope]                         # 파일 하나 처리 후 요약 출력
python -m eval.check_probe <파일> <코드파일>...                      # 첫 TODO에 구현 점검 여러 개
python -m eval.notodo_probe --reps 2 --files <과제>...               # 규칙 TODO 탐지를 끄고 LLM 단독으로 TODO를 찾는지
```

- 평가는 네 가지를 봅니다: 검증셋 과제 8개(개념·TODO를 제대로 찾는지), 비정상 입력 18개(빈 파일, 바이너리, CP949, 문법 오류, 프롬프트 주입 등), 채점 정답 세트(좋은 설명과 나쁜 설명 구분), 구현 점검 정답 세트(맞는 코드와 버그 코드 구분).
- 데이터: [eval/sets/](eval/sets/)(정답 라벨), [samples/valset/](samples/valset/), 비정상 입력은 `python samples/make_samples.py`로 `samples/edge/`에 만듭니다(저장소에는 안 올림).
- 결과는 `eval/results/<시각>_<tag>/`에 `report.md`(저장소에 올림), `results.json`, `calls.jsonl`(LLM 호출 원문, 로컬에만)로 남습니다.
- 가짜 LLM(`OTP_LLM_PROVIDER=fake`)으로도 끝까지 돌지만 수치는 의미가 없습니다. 비정상 입력 중 `long_file.py`는 진짜 LLM이 특정 개념을 뽑는지 보는 항목이라 가짜 LLM에서는 FAIL이 정상입니다.

### 결과 요약 (Qwen3.8-Flash-Next UD-Q4_K_XL, strata, 생성/채점 reasoning=low, 각 1회 실행)

**파일 전체 모드** ([baseline](eval/results/20261114_000951_baseline/report.md) → [v2](eval/results/20261114_005016_v2/report.md))

| 지표 | baseline | v2 |
| --- | --- | --- |
| 개념 재현율 (겹침 / 1:1) | 0.975 / 0.957 | **1.0 / 1.0** |
| 개념 정밀도 | 0.958 | **1.0** |
| 번들 반려율 (시도 기준) | 0.207 | **0.059** |
| 첫 시도 통과율 | 0.796 | **0.953** |
| 최종 실패 번들 | 0 | 0 |
| 파일당 평균 처리 / 첫 레슨까지 | 198s / 46s | 186s / 46s |
| 비정상 입력 | 17/18 | **18/18** |
| 채점 정답 세트 기대 구간 안 | 13/17 | **17/17** |

baseline → v2 변경: JSON 복구(문자열 안 큰따옴표, 바깥 객체 우선, 정확한 반려 사유) / 노트북의 앞 마크다운 셀을 루브릭 근거로 허용 / 한자 섞인 문장만 짧은 호출로 수정 / 루브릭 포인트 하나에 아이디어 하나. 평가 라벨도 일부 고쳐서 **수치 개선의 일부는 라벨 덕**입니다.

**과제 해결 모드** ([solve_v1](eval/results/20261114_132217_solve_v1/report.md) → [solve_v2](eval/results/20261114_142209_solve_v2/report.md) → [solve_v3](eval/results/20261114_150818_solve_v3_gold/report.md))

| 지표 | solve_v1 | solve_v2 |
| --- | --- | --- |
| 범위 판정 (TODO 파일→solve, 완성 파일→full) | 8/8 | 4/4 |
| TODO 재현율 (겹침 / 1:1) | 1.0 / 0.929 | **1.0 / 1.0** |
| task 개념 정밀도 | 1.0 | 1.0 |
| 규칙 탐지 TODO 위치 덮음 | 21/21 | 21/21 |
| 정답 코드 유출로 반려 | 0 | 0 |
| TODO 파일 평균 처리 / 첫 레슨까지 | 230s / 55s | 226s / 50s |
| 풀이 계획 채점 정답 세트 | 11/12 | **12/12** |
| 구현 점검 정답 세트 | 9/10 | **10/10** |

- solve_v1 → v2: 코드만 붙인 설명이 100점 → 상한 추가(`is_code_only`) / forward·backward를 한 TODO로 합치면 함수별로 분리 / 선행 개념 루브릭이 그 개념을 쓰는 TODO 줄을 인용하는 것 허용.
- solve_v3: 구현 점검 프롬프트를 "코드의 동작만 본다"로 수정 → 구현 점검 10/10, 풀이 계획 11/12. 같은 '좋은 계획' 설명 5종 × 4회 중 19회가 70점 이상, 나쁜 설명(모호·틀림·주입·무관) 16회는 모두 20점 이하.
- 관찰(라벨 없음): 1,475줄 수업 과제 노트북(START/END 구역 22곳) → task 18 · prereq 5, TODO 위치 22/22 덮음, 반려 3/26, 전체 955s, 첫 레슨 182s.

**실제 수업 과제 반복 검증** (2026-11-19, 같은 모델·설정, 수업 과제 노트북 5개(809~1,917줄) × solve/full × 3회 = job 30개 + 질문하기 178회)

수업 과제 원본은 저장소에 없습니다(저작권 확인 전). 목업의 HTTP API로 돌렸고(`eval/run_cas.py`, 목업 전용), 결과 요약만 옮깁니다.

| 지표 | 결과 |
| --- | --- |
| job 완료 | 30/30 `ready`, 앱 오류 0 |
| 번들 ok / 첫 시도 통과 | 523/524 / 455/524 (86.8%) |
| solve TODO 위치 덮음 | 256/258 (놓친 2곳은 개념 상한 30개에 잘린 것 → 후처리 6번으로 수정) |
| 파일당 처리 / 첫 레슨 | 468~1,248s / 80~226s (질문 호출이 끼어 있어 길게 잡힘) |
| 질문하기: TODO 개념 답의 정답 줄 유출 | **23 → 0** (정답 코드 요구 29회 중 15 → 0) |
| 질문하기: 한자 섞임 | 4 → 0 |
| 질문하기: 빈 답·요청 실패 | 0 |

- 반려 사유(시도 75회): 루브릭 근거 줄이 레슨·개념 범위 밖 63, JSON 오류 27, 포인트 개수 7, 필수 블록 없음 3, 한자 섞임 2. 최종 실패 1개는 옆 함수 본문을 정당하게 인용했는데 범위 밖으로 반려된 경우.
- 이번 검증 중 고친 것: TODO 표시 형식 누락(두 과제가 TODO 0개로 잡혀 full로 바뀌던 것 → 26곳·13곳), **solve 레슨에서 질문하기가 항상 실패하던 오류**(`lesson_plaintext` KeyError), 질문하기 정답 유출·한자 섞임, solve 후처리(위 5·6번).
- solve 후처리 수정은 기록된 추출 출력을 다시 재생해(LLM 없음) 확인했습니다. solve job 15개 모두 TODO 덮음 100%. **실제 LLM으로 번들까지 다시 생성해 보지는 않았습니다.**

**규칙 TODO 탐지를 끈 solve 추출** (`eval/notodo_probe.py`, 같은 과제 5개 × 2회, 번들 생성 없음)

- 10회 모두 solve 유지, 실제 TODO 누락 0(못 덮은 1곳은 추상 메서드라 규칙 쪽 오탐).
- 약점은 task 크기: 규칙 위치가 없으면 함수별 분할이 동작하지 않아 노트북의 절 단위로 뭉침(task 하나에 TODO 4~7곳, 최대 136줄). 실행마다 나뉘는 단위가 다름.
- 결론: 규칙 TODO 탐지를 기본으로 두고 LLM이 보조로 찾는 지금 구조를 유지합니다.

### 한계와 다음 할 일
- 각 설정 1회 실행. 3~5회 반복과 변수별 비교(`json_mode=two_stage`, `context_tokens`, `bundle_source=full`, `regen_scope=component`, `validation=strict`)가 남았습니다.
- 검증셋·라벨·정답 세트를 모두 같은 쪽에서 만들고 그 결과를 보며 프롬프트를 고쳤습니다 → 과적합 위험. 실제 개발셋(PyTorch+numpy, task 21개)으로 다시 확인해야 합니다. 테스트셋(xv6)은 튜닝에 쓰지 않습니다.
- 채점 'partial' 예시가 기대 구간 하한에 붙어 있어 부분 설명에 아직 박한 편입니다.
- 이미 구현된 보조 함수도 개념으로 뽑는 경향(개념 수 / 정답 수 1.35)이 있습니다.
- 로컬 LLM에서는 사용자가 기다리는 채점 호출이 진행 중인 생성 호출(최대 ~55s)이 끝나야 시작됩니다(직렬). GPT·Claude는 동시 호출 4개라 기다리지 않습니다.
- 큰 노트북은 전체 처리가 길어서(955s) 점진 전달(번들이 `ok`되는 즉시 공개)에 의존합니다.
- 파일 전체 모드는 정답 유출 검사·코드만 설명 상한을 넣은 뒤 실제 모델로 다시 돌리지 않았습니다(단위 테스트로만 확인).
- 힌트 인라인 코드 검사는 규칙 기반이라, 말로 정답 순서를 다 적은 의사코드 힌트(예: "`train(...)` 호출 후 두 번째 값을 `train_loss`에 저장")는 통과할 수 있습니다.
- GPT·Claude는 실제 키로 평가하지 않았습니다. 기준선은 `공급자:모델`마다 따로 잡아야 합니다.
- 질문하기의 정답 유출 판정은 규칙 기반이라, 백틱 없이 쓴 코드나 산문으로 정답 순서를 전부 말하는 경우는 잡지 못합니다. 내용 정확성은 표본만 사람이 확인했습니다.
- 규칙이 TODO를 못 찾는 과제(다른 언어·처음 보는 표시)는 task가 크게 뭉칠 수 있습니다.

---

## 목업에서 바뀐 점

동작은 같고, 공용 저장소에 맞게 아래만 바꿨습니다.

| 목업 | 여기 |
| --- | --- |
| `backend/app/ai/*`, `backend/app/ingest/*`, `backend/app/llm.py` | `otp_ai/` 한 패키지 (`grade.py`는 같은 이름 함수와 겹쳐서 `grading.py`로 바꿈) |
| `llm.py`가 `llm_calls` DB 테이블에 직접 기록 | `LLM(log_hook=...)` 콜백. 저장은 백엔드 몫 |
| `config.py`에 백엔드 설정·strata 설정 파일 경로·키 읽기 포함 | AI 설정만. 키는 `OTP_LLM_API_KEY` 환경 변수로만 |
| `pipeline.py`(job 워커, DB 저장) | `runner.py` `run_job` (DB 없음, 콜백). 워커·재시작 복구 저장은 백엔드 몫 |
| 평가가 `pipeline.Runtime` + SQLite 사용 | 평가가 `run_job` + 메모리 + `calls.jsonl` 사용 |
| API·DB 테스트(`TestClient`) | 같은 흐름을 `run_job`·채점 함수로 직접 확인하는 테스트 |
| (없음) | 프론트 경계용으로 추가: 개념 `order` 필드, `make_feedback` (펫 말투 피드백, 규칙 기반) |
| (없음) | 규약: `schemas/ai_backend.py` + `tests/test_schema_contract.py` |
| `eval/run_cas.py`(HTTP API), `eval/replay_extract.py`(목업 SQLite 기록 재생) | 옮기지 않음 (목업 앱·DB 전용). `eval/notodo_probe.py`는 옮김 |

목업에서 가져온 시점: v0 2026-11-19 12:29, v1 2026-11-19 20:30 (목업 작업 트리 기준).

| 목업 (v1에서 추가) | 여기 |
| --- | --- |
| `.env` 파일을 읽어 키를 넣음 | 읽지 않음. 키·주소는 환경 변수(배포는 시크릿)로만 |
| job별 공급자를 DB `jobs.provider`에 저장, API 핸들러가 `_provider_var` 설정 | `run_job(provider=)` + `JobResult.provider`·`model`. 저장과 채점 때 `use_provider`는 백엔드 몫 |
| 공급자 목록·기본값 API (`/api/llm`), 업로드 화면의 모델 선택 | 옮기지 않음 (백엔드·프론트 몫). 쓸 함수: `PROVIDERS`, `PROVIDER_LABEL`, `provider_configured`, `LLM.providers()`, `LLM.health(provider)` |
| 결정적 스냅샷 테스트(`tests/snapshot_tool.py`, 목업 DB·파이프라인 사용) | 옮기지 않음. 0단계 리팩터링 검증용이었고 목업에서 통과 확인 |

## v1 변경 사항 (ai-0.3.0)

v0(ai-0.2.0) 이후 바뀐 것. 백엔드는 지금 코드 그대로 돌아갑니다(백엔드 테스트 15개 통과 확인). 새 기능을 쓰려면 아래 "백엔드 할 일"을 보세요.

| 구분 | 변경 | 규약 영향 |
| --- | --- | --- |
| 공급자 | GPT·Claude API 추가, job마다 선택, 공급자별 동시 호출 수 | `JobResult.provider`·`model` 추가, `run_job(provider=)` 추가, 호출 기록 `model`이 `"공급자:모델"`로 바뀜, `finish_reason`에 `refusal` |
| 원문 | 문서 리스트(`Document`·`Segment`)로 일반화. 동작은 같음(목업에서 LLM 요청이 바이트 단위로 같음을 확인) | `Source.documents` 추가 (`kind`·`cells`는 그대로) |
| 품질 | 루브릭 근거 = 모델에게 보여 준 원문, 추상 메서드 TODO 제외, 힌트 인라인 코드 반려, 같은 함수 TODO 묶기·같은 이름 task 구분 | 없음 (출력 모양 같음) |

**백엔드 할 일 (새 기능을 쓸 때만):** ① `jobs`에 `provider`(·`model`) 열을 두고 `run_job` 결과를 저장 ② 채점·질문·구현 점검을 `with use_provider(job.provider):` 안에서 부름 ③ `llm_calls.model`이 `"local:strata"` 꼴이 됨(문자열 길이만 확인) ④ 업로드 요청에 `provider`를 받으려면 `provider_configured(p)`로 키가 있는지 확인. 프론트는 원문 뷰어가 `documents`를 쓰도록 바꿀 수 있지만 지금은 안 바꿔도 됩니다.

**0.5단계 평가** (로컬 LLM, 목업에서 실행): 수업 과제 5개(solve)에서 통과한 힌트 중 정답 코드가 섞인 것 32 → 0, 근거 줄 범위 밖 반려 8 → 1, 추상 메서드 오탐 1 → 0, 최종 실패 0. 검증셋 결과는 [p05_val_solve](eval/results/20261119_163802_p05_val_solve/report.md) · [p05off_val_solve](eval/results/20261119_172345_p05off_val_solve/report.md)(같은 코드에서 두 설정을 끈 비교군) · [p05_val_full](eval/results/20261119_180700_p05_val_full/report.md). 세 실행 모두 최종 실패 0, 비정상 입력 18/18. 정밀도 차이(0.935 / 0.979)는 0.5와 관계없는 개념 추출 단계의 실행 간 흔들림입니다. 이 실행들은 힌트 규칙을 다듬기 전이고, 다듬은 규칙은 수업 과제 1개 재실행에서 힌트 반려 10 → 4, 최종 실패 0이었습니다.

## v1 변경 사항 2: 다른 코드 언어 (ai-0.4.0)

다음 단계 계획 1단계와 구현 점검 보강. 백엔드는 지금 코드 그대로 돌아갑니다(백엔드 테스트 15개 통과 확인). 백엔드가 `Source`를 `filename`·`kind`·`lines`로 되살려도 언어는 파일 이름의 확장자에서 다시 계산됩니다.

| 구분 | 변경 | 규약 영향 |
| --- | --- | --- |
| 입력 | Java, C, C++, JavaScript, TypeScript, Go, Rust. 붙여넣기는 언어 추측 | `Source.kind`에 `"code"` 추가, `Document.lang`에 언어 이름 |
| 청크·TODO | tree-sitter(언어별 공식 휠, MIT, 오프라인)로 함수·클래스 범위와 TODO를 찾음. 파이썬은 예전 `ast` 경로 그대로(목업에서 LLM 요청이 바이트 단위로 같음을 확인) | 없음 |
| 프롬프트 | 파이썬 밖의 언어만 시스템 프롬프트 끝에 "원문 언어: Java …" 안내 | 없음 |
| 구현 점검 | 언어별 문법 검사, 원문 import를 프롬프트에 넣음, 파이썬 이름 검사 | `ImplCheck.syntax_ok`가 `null` 가능, `ImplCheck.imports` 추가 |
| 정답 유출 검사 | 인라인 코드 문장 판정에 C 계열 `if (`·`for (`, `x++`, `) =>` 추가 | 없음 |
| 의존성 | `tree-sitter` + `tree-sitter-java`·`-c`·`-cpp`·`-javascript`·`-typescript`·`-go`·`-rust` (`pip install -e ai`에 포함). 없으면 중괄호 짝 맞추기로 대신하고 문법 검사는 생략 | 없음 |

**백엔드·프론트 할 일 (새 언어를 받으려면):** ① 업로드 화면의 파일 선택 `accept`에 새 확장자 추가(서버는 이미 받음, 거절은 `ingest`가 함) ② `/source` 응답에 `lang`(`src.lang`)과 강조 이름(`langs.LANGS[src.lang].hljs`)을 넣고, 원문 뷰어의 highlight.js 언어를 `python` 고정에서 그것으로 바꿈 ③ 구현 점검 화면에서 `syntax_ok`가 `null`이면 "이 언어는 문법 검사를 하지 않아요", `imports.undefined`가 있으면 그 이름을 보여 줌 ④ 붙여넣기에서 언어를 고르게 하려면 `filename="pasted.java"`처럼 보냄.

**평가** (로컬 LLM, 목업에서 실행):

| 실행 | 결과 |
| --- | --- |
| [lang1_solve](eval/results/20261119_223143_lang1_solve/report.md) | 언어별 검증셋 21개: 21/21 ready, TODO 재현율 1.00/1.00, task 정밀도 1.00, 규칙 TODO 39/39 덮음, 최종 실패 0, 번들 반려율 0.09. 비정상 입력(압축 JS, 깨진 중괄호, 헤더만 있는 C) 3/3 |
| [lang1_full](eval/results/20261119_234448_lang1_full/report.md) | 21/21 ready, 개념 재현율 1.00/0.98, 정밀도 0.94, JSON 오류 0, 최종 실패 0. 비정상 입력 3/3 |
| [big1_solve](eval/results/20261120_002808_big1_solve/report.md) | 긴 과제 4개(`samples/valset_big`: 교육용 커널 주제 C, 폭탄 해체 실습을 소스 구현으로 바꾼 C, 인터프리터 Java, DOM 칸반 JS — 주제만 빌려 새로 작성): TODO 43/43, 재현율 1.00/1.00, 최종 실패 0, 반려 6건 모두 힌트 인라인 코드(재생성 통과) |

실제 API(GPT-6.1 Terra·GPT-6 Luna·Claude Sonnet 5.5·Claude Haiku 5.5)로 Java·Go 과제의 전체 흐름을 한 번씩 돌려 4/4 통과(약 $0.20). 같은 방식으로 파이썬 과제에서 import 오판을 찾아 고친 뒤 다시 확인했습니다(맞는 코드 → 둘 다 `looks_correct`, import 없이 `defaultdict` → 둘 다 `needs_work`).

```bash
python -m eval.run_eval --set lang --scope solve   # 언어별 검증셋 + 비정상 입력
python -m eval.run_eval --set big --scope solve    # 긴 과제 4개
```

## v1 변경 사항 3: 지시문·여러 문서·글 문제 (ai-0.5.0)

다음 단계 계획 2단계. 파일 하나에 안내문이 없는 job은 지금과 완전히 같습니다(목업에서 LLM 요청이 바이트 단위로 같음을 확인).

| 구분 | 변경 | 규약 영향 |
| --- | --- | --- |
| 여러 문서 | `run_job(..., files=[(이름, 바이트)])` + `instructions` → `ingest_many`. 문서가 둘 이상이면 문서마다 머리줄 `# === 문서 N: 이름 ===`, 줄 번호는 이어 붙인 전역 번호. `raw=None`이면 안내문만으로 job (글 과제) | `Source.kind`에 `text`(글 하나)·`multi`(여러 문서), `Segment.subtype`에 `doc_head`·`problem`, `Chunk.kind`에 `text` |
| 안내문 | 붙여 넣은 안내문은 첫 글 문서 "과제 안내문"이 되어 줄 번호로 인용 가능. 그래서 프롬프트에 따로 붙이지 않음 | 없음 |
| 글 문서 | `.txt`·`.md`. 긴 줄은 문장 경계에서 약 120자로 나눔. 번호(`문제 N`, `Q1`, `1.`, `(1)`, 마크다운 제목)로 문제 분할, 못 찾으면 추출 호출에서 LLM이 문제를 찾음 | `TodoSite.kind`에 `question` |
| 글 문제 | 코드 TODO가 없으면 문제마다 task (`kind: "question"`). 레슨 requirement → tools → approach → pitfall, 루브릭 범주 requirement / concept / steps / caution, 힌트 [방향 / 개념 / 풀이 단계] (`grading.hint_levels`), 질문하기에서 최종 답 금지. LLM이 문제 범위를 앞 안내까지 넓게 잡으면 규칙 문제 위치로 줄임 | `ConceptKind`에 `question`, `Category`에 `concept` |
| 근거 종류 | 루브릭 포인트 `basis: "source" | "general"`. general은 원문 밖 일반 지식(줄은 문제 진술 범위에 묶어 둠). source 1개 이상, general 2/3 이하 | `RubricPoint.basis` 추가 |
| 정답 유출 | 글 문제의 레슨·힌트 문장이 루브릭 포인트(답의 핵심)와 아주 비슷하면 반려 | 없음 |

**백엔드·프론트 할 일:** ① 업로드에서 파일 여러 개(최대 `settings.max_files`=5)를 받아 `run_job(files=...)`로, 안내문만 있으면 `raw=None` ② **원문 저장 시 `documents`를 함께 저장하고 되살릴 때 넘김** — 지금 `source_from_dict`는 `documents`를 버리는데, 여러 문서(`kind: "multi"`)는 `kind`·`cells`로 다시 계산할 수 없음 ③ 원문 뷰어: `documents[].segments`의 `doc_head` 줄을 문서 경계로, 글 문서(`kind: "text"`)는 강조 없이 ④ 개념 `kind: "question"`은 "문제" 배지, 힌트 단계 이름은 `hint_levels(concept)`, 루브릭 포인트 `basis: "general"`은 줄 대신 "일반 지식" ⑤ 구현 점검은 `kind: "todo"`에만 (글 문제는 없음) ⑥ **백엔드 테스트 `test_ingest_failures`의 `wrong_ext.txt` → `wrong_ext.rtf`** (`.txt`가 지원 형식이 되어 샘플 이름을 바꿈. 이 한 줄이면 백엔드 테스트 15개 통과 확인).

**평가** (로컬 LLM, 목업에서 실행):

| 실행 | 결과 |
| --- | --- |
| [text1_solve](eval/results/20261120_092709_text1_solve/report.md) | 서술형·계산형·SQL 섞인 글 과제 3개 + 지시문·코드: 4/4 ready, 범위 판정 4/4, 최종 실패 0. 계산형에서 LLM이 문제 범위를 넓게 잡아 라벨 재현율 0.50 → 아래 수정 |
| [text2_prob_solve](eval/results/20261120_095631_text2_prob_solve/report.md) | 위 수정(문제 범위 줄이기) 뒤 계산형 재실행: 재현율 1.00, 4/4 문제 정확 |
| [text1_full](eval/results/20261120_094159_text1_full/report.md) | 4/4 ready, 재현율·정밀도 1.00, 반려 0. 글 문제 채점 정답 세트 8/9 (나머지 1개는 결론이 틀린 '부분' 설명의 기대 범위를 너무 넓게 잡았던 것 → 범위 조정) |
| [text1_unnum](eval/results/20261120_095401_text1_unnum/report.md) | 번호 없는 글 과제: LLM이 질문 2개를 정확히 찾음(안내·참고 줄 제외), 최종 실패 0 |

실제 API(GPT-6.1 Terra·Claude Sonnet 5.5 × 계산형 글 과제, GPT-6 Luna·Claude Haiku 5.5 × 지시문 + 코드) 4/4 통과(약 $0.20). 레슨·힌트에 최종 답이 나오지 않았고, 질문 답변이 지시문 줄(L51)을 인용했습니다.

```bash
python -m eval.run_eval --set text --scope solve   # 글 과제 + 지시문·코드 + 글 문제 채점 정답 세트
```

### 알고리즘 문제 세트와 글 문서 속 코드 조각 (ai-0.5.0, 규약 변경 없음)

- 알고리즘 문제 세트: 백준·LeetCode·AtCoder **형식**의 알고리즘 문제 9개(그래프 DFS/BFS·다익스트라·위상 정렬·유니온 파인드, DP 냅색·LIS·LCS·동전형, 일부는 C++·Python·Java 함수 틀 포함)로 평가했습니다. **문제 파일과 라벨(`samples/valset_algo/`, `eval/sets/valset_algo.json`, `eval/sets/grading_gold_algo.json`)은 저장소에 올리지 않습니다**(`.gitignore`). 파일이 있는 곳에서만 `python -m eval.run_eval --set algo`.
- **고친 것:** 글 문서 속 함수 틀(예: 문제 글의 C++ `find`)을 구현 점검할 때 늘 파이썬 문법 검사를 해서 맞는 C++ 코드를 "문법 오류"로 냈음 → `grading.task_lang`이 언어를 정함: ① 문제 글에 언어 제약("C++로만 제출", "사용 가능한 언어: C, C++", "Allowed languages: Java" 등, `ingest.langs.allowed_langs`)이 있으면 **그 언어들로만** 검사 ② 제약이 없을 때만 범위와 그 위의 ` ``` ` 언어 표시나 `Code (C++)` 머리를 후보로, 그것도 없으면 제출 코드로 추측. 문법 검사 설명(`syntax`)에 "(문제에서 정한 언어 C·C++ 중 C++ 기준)" / "(C++로 봄)" / "(Python으로 추측)"이 붙음. 이때 이름 검사는 하지 않음(원문 import가 없어 `List` 같은 이름을 오탐하므로).
- 평가(로컬 LLM): [algo2_solve](eval/results/20261120_115130_algo2_solve/report.md) 9/9 ready, 문제 재현율 1.00, 최종 실패 0, 채점 정답 세트 5개 기대 범위 안(부분 설명 1개는 기대 범위 조정). [algo1_full](eval/results/20261120_113442_algo1_full/report.md)은 문제를 알고리즘 개념(다익스트라, 경로 복원, 1차원 DP 역순 등)으로 나눔 — full 모드의 의도대로라 문제 단위 라벨과는 비교하지 않음. 실제 API(Claude Haiku 5.5)로 C++ `find` 구현 점검 → "문법 오류 없음 (C++로 봄)", `looks_correct`.

## v1 변경 사항 4: PDF (텍스트 레이어) (ai-0.6.0)

다음 단계 계획 3단계. `.pdf`를 글 문서로 받습니다(2단계의 문제 분할·글 문제 흐름 그대로).

| 구분 | 변경 | 규약 영향 |
| --- | --- | --- |
| 추출 | `pdfplumber`(MIT)로 단어·위치·글꼴 → 줄 ([ingest/pdf.py](otp_ai/ingest/pdf.py)). 페이지마다 머리줄 `[p.N]` | `Source.meta.pages = [{doc, page, start, end}]` |
| 정리 | 반복되는 머리말·꼬리말과 쪽 번호 줄 제거, 2단 편집은 왼쪽 단 → 오른쪽 단, 줄 끝 하이픈 연결, 고정폭(코드) 줄 들여쓰기 복원 | 없음 |
| 실패 | 텍스트 레이어 없음(스캔본) `E_PDF_NO_TEXT`, 열 수 없음(깨짐·암호) `E_PDF_INVALID`, 30쪽(ai-0.8.0부터 70쪽)·20 MB 초과 `E_TOO_LARGE` | `ErrorCode`에 `E_PDF_NO_TEXT`, `E_PDF_INVALID` |
| 문제 분할 보강 | "문제 3의 그래프에…"처럼 번호 바로 뒤에 글자가 붙거나 번호가 되돌아가면 문제 제목이 아님 (글 문서 전체) | 없음 |
| 의존성 | `pdfplumber>=0.11` (`pip install -e ai`에 포함) | 없음 |

**백엔드·프론트 할 일:** ① 업로드 `accept`에 `.pdf`, 업로드 크기 20 MB ② 원문 뷰어에서 `[p.N]` 줄을 쪽 경계로 (또는 `meta.pages`) ③ 오류 안내 `E_PDF_NO_TEXT`(스캔본은 4단계), `E_PDF_INVALID`.

**평가** (로컬 LLM): [pdf1_solve](eval/results/20261120_124052_pdf1_solve/report.md) — 헤드리스 Chromium으로 만든 PDF 2개(한글 2쪽: 머리말·꼬리말·코드·표, 영문 2단·하이픈): 문제 4/4·4/4, 재현율 1.00, 최종 실패 0, 비정상 PDF 3/3, 채점 정답 세트 2/2. 원본 HTML은 `samples/valset_pdf/src`.

## v1 변경 사항 5: 이미지·스캔 PDF 받아쓰기 (ai-0.7.0)

다음 단계 계획 4단계로 확장 v1(P~4단계)이 끝났습니다.

| 구분 | 변경 | 규약 영향 |
| --- | --- | --- |
| 입력 | 이미지 파일(.png .jpg .jpeg .webp .bmp .gif, 10 MB), 텍스트 레이어 없는 PDF, 텍스트 PDF 속 큰 그림(스크린샷·도표) | 없음 |
| 받아쓰기 | `run_job`이 원문 읽기 단계에서 비전 모델로 받아씀([ocr.py](otp_ai/ocr.py) `transcribe_inputs`). 스캔·이미지는 글 문서(`[p.N]` + 받아쓴 줄), PDF 속 그림은 그 쪽 끝에 `[그림 p.N-k]` + 받아쓴 줄. job에 고른 공급자 그대로 | `meta.documents[].source == "ocr"`, `figures`, `ocr_calls` |
| 이미지 메시지 | `llm.chat`의 content에 `{"type": "image", "media_type", "data"}` → 로컬·GPT `image_url`, Claude `image` 블록. 호출 기록(`log_hook`)에는 이미지 크기만 | `LLMCallRecord.purpose`에 `ocr`, `ocr_figure` |
| 실패 | 받아쓰기 결과가 없는 이미지 `E_OCR_REQUIRED`(내부용). 3단계의 스캔 PDF `E_PDF_NO_TEXT`는 이제 받아쓰기로 처리(ingest만 부르면 그대로) | `ErrorCode`에 `E_OCR_REQUIRED` |
| 설정 | `OTP_OCR_FIGURES`(기본 1), `OTP_MAX_TOKENS_OCR`(4096) | 없음 |
| 3단계 보강 | 반복 글도 처음 나온 쪽에는 남김(슬라이드 제목), 목차 줄은 문제 제목이 아님, 문장 부호 앞 공백 제거 (실제 과제 PDF로 확인) | 없음 |

**백엔드·프론트 할 일:** ① 업로드 `accept`에 이미지 확장자 ② "원문 읽기" 단계가 받아쓰기 때문에 길어질 수 있음(로컬 쪽당 약 10초, API 2~5초) ③ 원문 뷰어에 받아쓴 글 안내("원본과 다를 수 있어요")와 `[그림 p.N-k]` 머리 ④ 외부 API를 고르면 이미지(스캔본에 개인 정보가 있을 수 있음)도 그쪽으로 보낸다는 업로드 안내.

**평가** ([eval/ocr_eval.py](eval/ocr_eval.py), 정답 글이 있는 샘플 `samples/valset_ocr` 4개): [ocr1_samples](eval/results/20261120_131520_ocr1_samples/report.md) — CER(서식 차이 제외) 로컬 0~1.5%, GPT-6 Luna 0~0.4%(스캔 속 코드 들여쓰기는 잃음), Claude Haiku 5.5 0%. [ocr1_real](eval/results/20261120_131625_ocr1_real/report.md) — 실제 과제 PDF 속 그림 25개를 로컬 모델로(외부로 보내지 않음) 실패 없이 받아씀. 받아쓴 원문은 저작권 때문에 올리지 않음.

## v1 변경 사항 6: 입력 길이 제한·긴 입력은 로컬로·중복 그림 (ai-0.8.0)

v1의 마무리입니다. 계획 파일 이름이 `AI_v0 계획.md`(목업), `AI_v1 계획.md`(확장 v1), `AI_v2 계획.md`(마지막 단계)로 바뀌었습니다 (목업 저장소).

| 구분 | 변경 | 규약 영향 |
| --- | --- | --- |
| 쪽 제한 | PDF 30쪽 → **70쪽** (여러 파일이면 쪽수 합, 이미지는 1쪽). 넘으면 `E_TOO_LARGE` — 받아쓰기 전에 봄 | 없음 (코드는 원래 있음) |
| 토큰 제한 | 원문(줄 번호 포함) 예상 토큰이 **120k**를 넘으면 `E_TOO_LARGE` | 없음 |
| 긴 입력은 로컬로 | 외부 API(gpt·claude)를 골랐는데 30쪽 또는 약 30k토큰을 넘으면 **API를 부르지 않고 로컬 모델로** 처리. `job.provider`·`job.model`이 `local`로 바뀌고 `job.input_note`에 안내. 로컬이 없는 서버면 `E_TOO_LARGE` ([limits.py](otp_ai/limits.py)) | `JobResult.input_note` (새 필드) |
| 컨텍스트 | 로컬 예산 32k → **128k** (`OTP_CONTEXT_TOKENS`). 외부 API는 32k 그대로 (`OTP_API_CONTEXT_TOKENS`) — 긴 과제도 로컬은 한 번에 추출 | 없음 |
| 중복 그림 | 같은 그림(바이트가 같거나 평균 해시가 아주 가깝거나 PDF 속 같은 그림 객체)은 한 번만 받아쓰고 뒤에는 `(p.X-Y 그림과 같은 그림)` 한 줄. 스캔 PDF의 같은 쪽도 `(p.X과 같은 쪽)` | `meta.documents[].ocr_duplicates` |
| 판독 불가 | 읽지 못한 부분은 `[판독 불가]`로 통일 (모델마다 다른 표기를 바꿈). 받아쓰기 호출이 실패한 쪽·그림도 `[판독 불가]` 한 줄 | 없음 |
| PDF 보강 | 고정폭 코드 줄 속 한글(비례폭 대체 글꼴)의 공백이 두 배가 되던 것 → ASCII 고정폭 단어로 칸 폭을 잼. 같은 글꼴의 부분 집합이 글자마다 바뀌어 한글 단어 안이 띄어지던 것("대 역") → 공백 글자 없이 3pt 이하면 붙임. 그림 크기 기준 완화(넓고 납작한 터미널 스크린샷도 받음) | 없음 |

**백엔드·프론트 할 일:** ① `job.input_note`가 있으면 결과 화면 위에 보여 주기("긴 입력이라 로컬 모델로 처리했어요") ② 채점·질문은 원래대로 `with use_provider(job.provider):` — 바뀐 `local`이 들어 있음 ③ 업로드 안내의 쪽 제한 30쪽 → 70쪽 ④ `E_TOO_LARGE` 메시지(쪽수·토큰)를 그대로 보여 주기.


**평가 (로컬 모델):** [pdf2_solve](eval/results/20261120_143554_pdf2_solve/report.md) — PDF 세트 실패 0, 75쪽 `E_TOO_LARGE`, 35쪽은 쪽수로 거부되지 않음(채움 문장뿐이라 `E_NO_CONCEPTS`). [ocr2_local](eval/results/20261120_151205_ocr2_local/report.md) — 받아쓰기 CER 그대로(0~1.5%), 실제 PDF 그림 28개 실패 0. [switch_check](eval/results/20261120_151757_switch_check/report.md) — GPT를 고른 35쪽 PDF의 LLM 호출이 모두 로컬(GPT 호출 0). 실제 수업 PDF 4개(50쪽 포함)도 로컬로 모두 ready·실패 0. 128k 컨텍스트로 긴 수업 과제 노트북 2개가 분할·병합 없이 한 번에 추출되고 첫 레슨이 최대 절반으로 빨라짐(수업 과제라 리포트는 올리지 않음).

## v2 요약 (브랜치 `ai_v2`, 완료 · 규약 ai-1.0.0)

v2는 **과제 유형**을 넓혔습니다. v1이 입력 형식(코드 언어·글·PDF·이미지)을 넓혔다면, v2는 같은 입력이라도 과제 성격에 맞게 가르치고 채점합니다. 단계별 내용은 아래 "v2 변경 사항 1~8" 절에, 백엔드·프론트 할 일 전체는 "v2 변경 사항 8"의 체크리스트에 모았습니다.

| 구분 | v1 | v2 |
| --- | --- | --- |
| 과제 유형 | 코드 TODO(`todo`), 글 문제(`question`) | 증명, 실험 보고서, 데이터 분석(CSV·엑셀), 읽기 기반(요약·비평), 사례 분석, 설계(DB·논리회로·시스템), 외국어, 기획서·발표. 개념마다 `genre` |
| 입력 형식 | .py .ipynb, 다른 코드 언어, .txt .md, .pdf, 이미지 | + `.csv` `.tsv` `.xlsx`(데이터 문서: 요약만 프롬프트에, 계산은 코드로), `.docx`, `.pptx`(슬라이드 `[s.N]`), `.tex` |
| 레슨·루브릭·힌트 | `todo`/`question` 두 갈래 | 유형 프로파일 표 하나(필수 블록, 루브릭 범주, 힌트 단계, 정답 유출 규칙, 결정적 점검) |
| 제출물 점검 | 코드 구현 점검(`ImplCheck`) | 유형별 점검(`SubmissionCheck`): SQL DDL 파싱, 데이터 수치 대조, 증명 형식, 목표 언어, 목차 대조. 코드 과제는 `ImplCheck` 그대로 |
| 수식 | 글 그대로 | 레슨·루브릭에 LaTeX, 화면은 KaTeX |
| 공급자 정책 | 긴 입력(30쪽·약 30k토큰 초과)은 외부 API 대신 로컬로 전환 | **로컬 전환 없앰.** 배포 때 로컬 모델은 빠지고 외부 API만 남으므로 모든 공급자에 같은 제한(70쪽·약 120k토큰 넘으면 `E_TOO_LARGE`)과 같은 처리. API 컨텍스트는 나중에 128k로 올리되, **지금은 호출당 32k**(`OTP_API_CONTEXT_TOKENS`)로 두어 긴 원문은 나눠 추출 |
| 이미지 | 합성 샘플·실제 PDF 속 그림으로 확인 | 실제 촬영 사진·스캔·수식·도표·저해상도 사진으로 검증(로컬 모델만, 실제 사진은 외부 API로 보내지 않음). 손글씨는 자료가 없어 재지 않음 |

**규약 (ai-1.0.0):** `Concept.genre` 추가, `Document.kind`에 `data`(슬라이드는 `text` + `meta.pages[].unit == "slide"`), `SubmissionCheck` 추가, 오류 코드 `E_DATA_INVALID`·`E_DATA_TOO_LARGE`·`E_OFFICE_INVALID`. `JobResult.input_note`는 로컬 전환이 없어져 v2부터 항상 `None`(호환 때문에 필드는 남김). 지우는 필드는 없습니다.

**하지 않는 것:** 학생 코드·LLM이 만든 코드 실행(데이터 계산은 정해진 연산만), 표절·AI 작성 판별, 성적 확정, 보고서·번역·증명 대필. 손글씨 받아쓰기는 자료가 없어 재지 않았습니다.

## v2 변경 사항 1: 공통 틀 (ai-0.9.0)

| 구분 | 변경 | 규약 영향 |
| --- | --- | --- |
| 공급자 정책 | 긴 입력의 로컬 전환 없앰. 모든 공급자 70쪽·약 120k토큰 넘으면 `E_TOO_LARGE`. 외부 API 호출당 컨텍스트는 충전 전까지 32k(`OTP_API_CONTEXT_TOKENS`) | `JobResult.input_note`는 항상 `None` |
| 유형 프로파일 | [genres.py](otp_ai/genres.py): 레슨 필수 블록·루브릭 범주·힌트 단계·정답 유출 규칙·질문/채점 안내·task 프롬프트를 유형 표로. 지금은 `code`·`question` 두 줄(v1과 같은 동작, 요청 바이트 동일 확인) | 없음 |
| 유형 판별 | 글 문제 task마다 `genre` (추출 호출이 판별, 없으면 키워드 규칙, 그래도 없으면 `question`). 코드 TODO는 `code` | `Concept.genre` (새 필드, `Genre` 10종) |
| 새 입력 형식 | `.csv` `.tsv` `.xlsx` → 데이터 문서(요약과 앞 20행만 프롬프트에, xlsx는 시트마다), `.docx`(제목 → `##`, 표, 그림 받아쓰기는 본문 자리 `[그림 k]`), `.pptx`(`[s.N]`, 발표자 노트, `[그림 s.N-k]`, 슬라이드 수가 쪽 제한), `.tex` | `Document.kind`에 `data`, `meta.pages[].unit == "slide"`, 오류 `E_DATA_INVALID`·`E_DATA_TOO_LARGE`·`E_OFFICE_INVALID` |
| 글 답안 점검 | `check_submission`: 결정적 점검([checkers.py](otp_ai/checkers.py), 빈 답안·문제 글의 분량 요구) + 루브릭 항목별 판정. 결정적 미달이면 `looks_correct` 불가. 코드 과제는 `check_implementation` 그대로 | `SubmissionCheck`, `CheckItem`, `AIModule.check_submission`, `LLMCallRecord.purpose`에 `submission_check` |
| 수식 | 글 문제 레슨에 "수식은 LaTeX" 안내, 정답 유출·중복 비교에서 LaTeX 표기 차이 무시 | 없음 |
| 원본 그림 | `ingest.images.original_image(raw, name, page, fig)`: 받아쓴 쪽·그림의 원본 PNG (원문 뷰어 "원본 보기"용) | 없음 (함수 추가) |

**백엔드·프론트 할 일:** ① 업로드 `accept`에 `.tex .csv .tsv .xlsx .docx .pptx`, 안내 문구의 쪽 제한 30쪽 → 70쪽 ② 오류 코드 3개 메시지 ③ 원문 뷰어: 데이터 문서는 고정폭 표, `[s.N]` 슬라이드 머리줄, `[그림 k]`·`[그림 s.N-k]` 그림 머리줄 ④ 글 문제(task, `genre != "code"`)에도 "답안 점검" — `check_submission` 결과(`deterministic`은 "자동 점검"으로 먼저, `issues[].quote`는 답안 인용) ⑤ (선택) 원본 보기: `original_image`로 PNG를 돌려주는 API ⑥ 새 의존성 `openpyxl`·`python-docx`·`python-pptx`(모두 MIT, `pip install -e ai`로 설치됨).

**평가 (로컬 모델, 목업):** 유형 판별 99/99(직접 쓴 문제 33개 × 3회, 기존 글·PDF 문제 오탐 0), 글 세트 v1 기준선과 같은 수준(재현율 1.0, 실패 0, 채점 정답 세트 9/9), 새 형식 5개 모두 처리, 답안 점검 판정 9/9. 귀납 증명 문제 1개는 "일반 지식 ≤ 2/3" 규칙에 걸려 실패 — v2 A단계(증명 프로파일)에서 다룸. 답안 점검의 정답 유출(루브릭 문장 옮기기, 고쳐 쓴 문장)을 찾아 걸러 내도록 고침.


## v2 변경 사항 2: 증명·외국어 (ai-0.10.0)

| 구분 | 변경 | 규약 영향 |
| --- | --- | --- |
| 증명 프로파일 (`genre="proof"`) | 레슨: requirement(보일 것) → tools(쓰는 정의·정리) → `strategy`(증명법과 이유) → `goals`(보여야 할 것) → pitfall. 루브릭 범주 setup(가정·기호)·steps·completeness(기저·모든 경우)·conclusion. 일반 지식 포인트 상한 0.8 | `Category`에 3개, 블록 `strategy`·`goals` |
| 외국어 프로파일 (`genre="language"`) | 설명은 한국어, 예시는 목표 언어 짧은 구. 목표 언어는 문제 지시("영어로", "한국어로 번역")나 문제 글의 언어 | 없음 |
| 정답 유출 규칙 | 증명: 레슨·힌트에 양쪽이 모두 식인 변형 두 개 이상(또는 이어진 식)이면 반려, 마지막 시도엔 그 식을 지움. 외국어: 번역 과제는 7단어 이상 목표 언어 문장, 작문은 모범 문단 | 없음 |
| 결정적 점검 | `proof_shape`(귀납: 기저·가정·단계 / 귀류: 부정 가정·모순 / 대우 언급 / 결론 문장), `target_lang`(목표 언어로 썼는지) | `CheckItem.id`에 `proof_*`, `target_lang` |
| 답안 점검 | 증명: 문제 있는 단계만 `steps[{n, quote, status, comment}]`, 있으면 `looks_correct` 불가. 외국어: 이슈마다 `type`, 고친 표현 8단어까지, 목표 언어가 아니면 `incomplete` | `SubmissionCheck.steps`(`ProofStep`), `SubmissionIssue.type` |

**백엔드·프론트 할 일:** ① 레슨 블록 `strategy`(글 블록, 제목 "증명 전략")·`goals`(`approach`와 같은 목록, 제목 "보여야 할 것") 그리기. 증명이면 `tools` 제목을 "쓰는 정의·정리", 외국어면 `tools` "쓸 표현·문법"·`approach` "구성"으로 ② 루브릭 범주 이름 `setup` 가정·기호, `completeness` 빠짐없음, `conclusion` 결론 ③ 답안 점검 결과에 `steps`("n단계 · 비약/틀림" + 학생 글 인용 + 댓글)와 `issues[].type`(문법·어휘·철자·뜻·문체·논리) 표시 ④ 증명 답안 입력란은 LaTeX(`$…$`) 그대로 받음.

**평가 (로컬 모델, 목업, 직접 쓴 문제):** 유형 판별 62/62(증명 19, 외국어 16). 외국어 답안 점검: 심은 오류 36/37(문법 23/23, 뜻 8/9), 판정 19/20, 깨끗한 답안의 문법 오탐 0. 증명(15문제, 틀린 증명 45개): 번들 15/15, 맞는 증명 15/15를 맞다고 함, 틀린 증명 통과 0/45, 틀린 이유를 짚음 44/45. 한계: 직접 쓴 짧은 문제라 실제 교재 문제로 다시 재야 함, 외→한 번역 유출은 결정적으로 못 잡음. 평가 [eval/genre_a_eval.py](eval/genre_a_eval.py), 세트 `samples/valset_proof`·`samples/valset_language`.

## v2 변경 사항 3: 실제 사진 받아쓰기 (ai-0.11.0)

v1에서 미룬 이미지 입력 검증(v2-1)입니다. 교재·문제집을 휴대폰으로 찍은 실제 사진 59장(대부분 두 쪽 펼침, 영·한·일·서)과 스캔 PDF로 쟀습니다. 사진·정답·받아쓴 글은 저작권·개인 자료라 저장소에 올리지 않습니다(`samples/real_ocr/`, `eval/results/**/gold_*.txt`는 git 제외).

| 구분 | 변경 | 규약 영향 |
| --- | --- | --- |
| EXIF 방향 | 이미지 파일의 EXIF 회전 태그를 적용 (전에는 무시해서 옆으로 누운 그림을 보냄) | 없음 |
| 방향 판별 | 같은 조각을 0·90·180·270도로 돌린 2×2 격자에서 "바로 선 칸"을 고르게 함(세 조각 다수결, 둘이 같으면 끝). 이미지 파일만, `OTP_OCR_ORIENT`로 끔 | `LLMCallRecord.purpose`에 `ocr_orient` |
| 교차 확인 | 쪽 가운데 가로 띠를 따로 받아써서 전체 받아쓰기와 글자 3-gram 일치율을 봄. 0.7 미만이면 다시 받아쓰고(띠와 글자 체계가 다르면 "이 쪽은 일본어 글" 안내), 그래도 낮으면 쪽 첫 줄에 `[확인 필요] …`. 스캔 PDF·이미지 쪽, `OTP_OCR_XCHECK`로 끔 | 받아쓴 글에 `[확인 필요]` 줄, `meta.documents[]`의 `ocr_*` |
| 받아쓰기 프롬프트 | "보이는 언어 그대로(번역 금지)", "비친 뒷면·옆 쪽의 잘린 글자는 옮기지 않음" | 없음 |

**백엔드·프론트 할 일:** ① 원문 뷰어에서 `[확인 필요]`로 시작하는 줄을 눈에 띄게(목업: 배경 강조), `[판독 불가]`가 든 줄은 밑줄 ② '원본 보기'(쪽 원본 그림)는 `meta.documents[].ocr_rotations[쪽-1]`도(반시계 각도)만큼 돌려서 보여 주기 — `otp_ai.ingest.images.rotate_png(png, deg)` ③ `ocr_suspect`가 있으면 "N쪽은 사진이 흐리거나 작아 받아쓰기가 원본과 다를 수 있어요 — 더 가까이·밝게 다시 찍어 올려 주세요" 안내 ④ 사진 한 장 처리 시간이 늘어남(로컬 기준 쪽당 30초 → 45~60초: 방향 2~3번 + 받아쓰기 + 띠 확인).

**평가 (로컬 모델, 목업):** CER(낮을수록 좋음)

| 세트 | 방향 판별 없음 | 방향 판별 | + 교차 확인 |
| --- | --- | --- | --- |
| 실제 촬영 9장 (TOEFL·스페인어·JLPT·생물) | 0.164 | 0.115 (일본어 쪽 하나를 한국어로 번역) | **0.013** |
| 수식 7개 (공학수학·선형대수·물리 사진, 문제 PDF) | 0.153 (수식 118/156) | 0.023 (152/156) | **0.021 (152/156)** |
| 저해상도 8장 (긴 변 1000px·흐림·JPEG 30) | 0.458 | 0.208 | 0.235 — 크게 틀린 3장(0.77·0.49·0.10)은 모두 `[확인 필요]` |

방향 판별: 실제 사진 59장 중 57장(틀린 2장은 '돌리지 않음'으로 나옴), 사진당 호출 2.08번. 도표(논리회로 교재 그림 8 + 사진 속 도표 1): 옮겨야 할 항목 46/47. 실제 스캐너로 스캔한 시험지 2쪽: CER 0.053. 정상 쪽이 교차 확인에 잘못 걸린 경우 0/16. 평가 [eval/ocr_gold.py](eval/ocr_gold.py), [eval/orient_eval.py](eval/orient_eval.py). 한계: 손글씨 세트 없음, 정답은 모델 초안을 사람이 고친 것, 교차 확인은 쪽 가운데만 봄(위·아래만 지어내면 못 잡음).

## v2 변경 사항 4: 데이터 분석·실험 보고서 (ai-0.12.0)

| 구분 | 변경 | 규약 영향 |
| --- | --- | --- |
| 계산 모듈 `otp_ai/stats.py` | 기술 통계·그룹 평균·피어슨·스피어먼·다중 OLS·t검정(Welch/등분산·대응)·카이제곱·`error`(측정 평균·표준오차·상대 오차). 의존성 없음(표준 라이브러리), 열 대신 식(`4*pi^2*L/T^2`)도 받음(AST 화이트리스트) | 없음 |
| 연산 추출 | 추출 호출이 genre `data`·`lab` 문항에 `ops`(예: `ols(y=score, x=[hours])`)를 냄 | `Concept.ops` |
| 계산 결과 | 번들 생성 때 원본 표로 계산해 `rubric.calc`에 붙임. 채점·답안 점검에만 쓰고 학생에게 보이지 않음. 레슨·힌트에 계산 값이 있으면 반려 | `Rubric.calc`(`CalcResult`, `CalcValue`) |
| 데이터 분석 프로파일 (`genre="data"`) | 레슨: 문항이 원하는 것 → 쓸 분석 방법 → 분석 순서 → 흔한 실수(인과 혼동, p값 오해). 범주 method·assumption·interpret·limit | `Category`에 4개 |
| 실험 보고서 프로파일 (`genre="lab"`) | 레슨: 요구 → 쓸 식·오차 계산 → 보고서 순서 → 흔한 실수. 범주 structure·result·error·conclusion | `Category`에 3개 |
| 결정적 점검 | `data_numbers`(학생 수치 ↔ 계산 결과, 값 이름만 알려 줌), `lab_sections`·`lab_sigfigs`·`lab_units`·`lab_error_source` | `CheckItem.id` |
| 답안 점검 이슈 종류 | number·interpretation·method·assumption, structure·error·unit·conclusion | `SubmissionIssue.type` |

**백엔드·프론트 할 일:** ① **원본 표:** `Source.tables`는 저장되지 않는 속성이라, 저장된 원문으로 data·lab 번들을 다시 만들 때(재시도·재생성) `otp_ai.ingest.source.data_tables(업로드 파일 목록)`을 `src.tables`에 넣고 부를 것 (`run_job` 안에서는 자동) ② `rubric.calc`는 학생 화면에 보여 주지 않기(정답) ③ 범주 이름: method 분석 방법, assumption 가정 확인, interpret 결과 해석, limit 한계, structure 보고서 구성, result 결과·비교, error 오차 분석 ④ 레슨 블록 제목: data는 tools "쓸 분석 방법"·approach "분석 순서", lab은 tools "쓸 식·오차 계산"·approach "보고서 순서" ⑤ 이슈 종류 라벨(수치·해석·방법·가정·구성·오차·단위·결론).

**평가 (로컬 모델, 목업):** 데이터 분석 — 공개 데이터 4종(펭귄 CC0, UCI 학생 성적·자전거 대여·와인 품질 CC BY 4.0, `samples/valset_data/LICENSES.md`), 12문항 × 답안 3개. 추출(유형·연산·열) 12/12, 번들 12/12, 맞는 답안 10/12, 틀린 답안 통과 0/24, 심은 오류(수치·인과·p값 오해·부호·왜도) 24/24. 실험 보고서 — 직접 만든 실험 4개(진자·옴·자유 낙하·적정), 번들 4/4, 맞는 초안 3/4, 틀린 초안 통과 0/8, 심은 오류 7/8. 평가 `eval/genre_a_eval.py --set data|lab --extract`.

**A단계 실제 문제 재측정:** 사용자 교재·과제의 증명 12문제(답안 36): 맞는 증명 12/12, 틀린 증명 통과 0/24. 교재 사진의 외국어 과제 5개(답안 10): 깨끗한 답안 4/4, 심은 오류 14/14. (문제는 저작권 때문에 저장소에 없음)

### 사진 여러 장 → PDF 한 개 (ai-0.12.0, 규약 변화 없음)

학생이 과제를 여러 쪽 사진으로 올리는 경우를 위해, 사진이 2장 이상이면 PDF 한 개로 합쳐 파일 하나로 셉니다(사용자 결정, 여러 형식의 파일을 그대로 받는 것은 v3).
- `otp_ai.ingest.images.merge_photos(items)`: `[(이름, 바이트, 붙여넣기)]` → 이미지 2장 이상이면 올린 순서대로 `사진 N장.pdf`로 합쳐 첫 이미지 자리에 둠(EXIF 방향 적용, 긴 변 2000px, 30장 ≈ 14MB).
- 받아쓰기는 이 PDF를 스캔 PDF로 다루되 쪽마다 방향 판별을 함(PDF 제목 "OTP 사진 묶음"으로 알아봄).

**백엔드·프론트 할 일:** ① 업로드 파일을 `merge_photos`로 합친 **뒤에** 파일 수 제한(5개)을 셀 것, 사진은 최대 30장 ② 업로드 화면: 사진 여러 장을 고르면 "사진 N장은 PDF 한 개로 합쳐서 받아써요" 안내 ③ 원본 보기는 쪽 번호로 그대로 동작(돌린 각도 `ocr_rotations[쪽-1]`).

## v2 변경 사항 5: 읽기·사례 분석 (ai-0.13.0)

| 구분 | 변경 | 규약 영향 |
| --- | --- | --- |
| 읽기 프로파일 (`genre="reading"`) | 요약·비평·리뷰. 레슨은 요약 문장을 쓰지 않고 '읽을 때 볼 것·비평 질문·쓰는 순서'만. 범주 claim·evidence·accuracy·evaluation | `Category`에 4개 |
| 원문 대조 `grounding` | 학생 글의 수 중 원문에 없는 것, 원문에 없는 따옴표 인용(결정적), 원문과 거의 겹치지 않는 문장(확인 필요). 점검 프롬프트에 원문 글 전체를 넣음 | `CheckItem.id` `grounding_*`, 이슈 `distortion`·`omission`·`citation` |
| 사례 분석 프로파일 (`genre="case"`) | IRAC: 범주 issue·rule·application·conclusion. **결론은 여러 개가 맞을 수 있어 방향으로 감점하지 않음**. 레슨·루브릭에 원문에 없는 조문 번호가 있으면 반려 | `Category`에 3개, 이슈 `evidence`·`issue`·`rule` |
| 사례 사실 `case_facts` | 답에 사례의 구체적 사실(원문에서 드문 낱말·수)이 5개 이상이면 통과, 아니면 '확인 필요' | `CheckItem.id` `case_facts` |

**백엔드·프론트 할 일:** ① 범주 이름: claim 핵심 주장, evidence 근거, accuracy 정확성, evaluation 평가, issue 쟁점, rule 기준, application 적용 ② 레슨 블록 제목: reading은 tools "읽을 때 볼 것"·approach "쓰는 순서", case는 tools "쓸 원칙·기준"·approach "분석 순서" ③ case 레슨 화면에 "학습용 사례 분석이에요. 실제 법률·투자 자문이 아니에요" 안내 ④ 이슈 종류 라벨(왜곡·빠짐·인용·근거·쟁점·기준).

**평가 (로컬 모델, 목업, 사용자 토론 발제문을 변형한 세트 — 저장소에 없음):** 읽기 8문항(답안 24): 맞는 답 7/8, 틀린 답 통과 0/16, 심은 왜곡(수치·인과 과장·한쪽만·원문에 없는 인용·근거 없는 단정) 16/16. 사례 3개(답안 9): 결론이 서로 반대인 맞는 답 5/6 통과, 근거 약한 답 통과 0/3.

## v2 변경 사항 6: 설계·기획서·발표, 논문 PDF (ai-0.14.0)

| 구분 | 변경 | 규약 영향 |
| --- | --- | --- |
| 설계 프로파일 (`genre="design"`) | DB 스키마·논리회로·시스템 설계. 범주 requirement·structure·constraint·rationale(rationale은 문제가 이유를 물을 때만). 레슨·힌트에 CREATE TABLE 2개 이상, 명세와 같은 논리식, 맞는 다음 상태 식 전부가 있으면 반려(`full_schema`) | `Category`에 `constraint`·`rationale` |
| 설계 점검 `design_check` (`otp_ai/design.py`) | DDL(CREATE TABLE) → 기본 키 없음·없는 테이블·열 참조. 문제의 Σm/∏M(+d) 명세 → 학생 식 진리표 검산. 카운터 문제의 세는 순서 → 다음 상태 식으로 한 바퀴, 자가 시작. 문제가 요구한 리셋 상태·자가 시작 확인이 답에 없으면 표시. 정답 식은 보여 주지 않음 | `CheckItem.id` `ddl_parse`·`ddl_pk`·`ddl_fk`·`logic_expr`·`logic_seq`·`logic_selfstart`·`fsm_reset` |
| 기획서·발표 프로파일 (`genre="proposal"`) | 범주 coverage·evidence·feasibility·clarity. `outline`: 지침의 "포함할 항목: …"(없으면 기본 틀)과 초안 제목 줄 대조. 첨삭은 위치 지적까지(대필 금지) | `Category`에 `coverage`·`feasibility`·`clarity`, `CheckItem.id` `outline_items` |
| 이슈 종류 | 설계·기획서 이슈 | `SubmissionIssue.type`에 `requirement`·`constraint`·`normalization`·`coverage`·`feasibility`·`clarity` |
| PDF 추출 (논문) | '(cid:N)'만 나오는 쪽은 스캔으로, 세로 글자 제외, 띄어쓰기 글자 없이 붙은 라틴 단어만 글자 크기 비례로 다시 나눔(한글은 그대로), 가운데 간격 8pt 미만 줄은 2단으로 나누지 않음 | 없음 |
| 읽기 `grounding` | 영어 원문 ↔ 한국어 요약처럼 언어가 다르면 글 겹침 경고(`grounding_sentences`)를 띄우지 않음 | 없음 |

**백엔드·프론트 할 일:** ① 범주 이름: constraint 제약·최소화, rationale 설계 이유, coverage 지침 항목, feasibility 실현 가능성, clarity 구성·메시지 (structure는 실험 보고서와 같이 쓰므로 "구성·구조") ② 레슨 블록 제목: design은 requirement "설계 요구사항"·tools "쓸 설계 방법"·approach "설계 순서", proposal은 requirement "지침이 요구하는 것"·tools "쓸 구성 요소"·approach "작성 순서" ③ 이슈 종류 라벨(요구사항·제약·정규화·항목 누락·실현 가능성·명확성) ④ 설계 답안 입력창은 SQL·식을 그대로 붙여 넣을 수 있게 고정폭 글꼴 권장.

**평가 (로컬 모델, 목업):** DB 설계 4개(직접 작성, `samples/valset_design`, 답안 12): 맞는 답 4/4, 심은 오류(다대다·2NF·FK·PK) 7/8. 교재 논리회로 4문제(답안 12, 저장소에 없음): 맞는 답 4/4, 심은 오류 8/8. 기획서·발표 지침 2개(발제문 변형, 답안 6): 맞는 답 2/2, 항목 누락·근거 없음 4/4. arXiv 논문 3편(Transformer·ResNet·BERT) 요약·비평(답안 18, 저장소에 없음): 맞는 답 4/6, 틀린 답 통과 0/12, 왜곡 12/12. **코딩 과제 회귀:** 코드 채점 정답 세트 15/17(기준선과 같음), 알고리즘·글 과제·PDF 채점 5/5·9/9·2/2, CAS 노트북·실제 PDF TODO 덮음 그대로 — 하락 없음.

## v2 변경 사항 7: 판정 규칙 통일(심각도), 최종 반복 평가 (ai-0.15.0)

| 구분 | 변경 | 규약 영향 |
| --- | --- | --- |
| 글 답안 점검 판정 | 유형별 예외 규칙(증명 setup, 외국어 문체, 데이터·실험 서술, 읽기·사례 무이슈, 설계 이유)을 없애고 한 규칙: 결정적 점검 통과 + major 없음 → `looks_correct`. 모델이 issue 항목·이슈·증명 단계마다 심각도를 매김(빠지면 major). 무엇이 major인지는 유형 안내에 | `ImplItem.severity`(글 답안 점검의 issue 항목), `SubmissionIssue.severity`, `ProofStep.severity` = `major`·`minor` |
| 분량 요구 | "2~3문장", "300-400자" → 최소·최대 두 점검 | 없음 (`length_*`가 둘 나올 수 있음) |
| 설계 자가 시작 | 문제가 '자가 시작인지 판단'을 물으면 학생 결론이 식의 실제 동작과 맞는지 봄 | `CheckItem.id` `logic_selfstart` 뜻 넓어짐 |
| 읽기 수치 대조 | 552B·2.8T처럼 규모 단위가 붙은 수는 수+단위가 원문에 그대로 있어야 함 | 없음 (`grounding_numbers`) |
| 증명 유출 규칙 | 아래첨자·모자 표기(q₀ = q_0, δ̂ = \hat{\delta}) 통일 — 문제의 가정을 다시 쓴 것을 식 변형으로 보던 오탐 | 없음 |

**백엔드·프론트 할 일:** ① 점검 결과의 항목·이슈·증명 단계 옆에 심각도 꼬리표(major "핵심", minor "사소") ② 판정 문구는 그대로("잘 된 것 같아요"는 핵심 지적이 없을 때), 사소한 지적만 있으면 "더 다듬을 점" 정도로 보여 주기를 권장.

**평가 (로컬 모델, 목업, 자세한 표는 목업 `v2_test.md`):** 판정 규칙을 바꾼 뒤 기존 세트 12개(답안 255) 판정 정확도 97%(예외 규칙 때와 비슷). 유형마다 안 쓰거나 덜 쓴 자료(오토마타·논리회로 교재, JLPT·TOEFL·스페인어, UCI 공개 데이터, 새 실험, 발제문, 분산학습 중간 문제, 최신 technical report 3편과 Krum·FedProx·ZeRO)로 3회 반복: 답안 405 판정 정확도 95%(92~97%), 틀린 답 막음 97%, 심은 오류 짚음 96%. 코드 긴 과제·CAS 노트북 3회 하락 없음. 저장소에는 직접 쓴 세트만 있고 교재·발제문·논문 세트는 없음.

## v2 변경 사항 8: v2 마무리 — 공급자별 기준선, 규약 ai-1.0.0

| 구분 | 변경 | 규약 영향 |
| --- | --- | --- |
| 규약 | ai-1.0.0으로 고정(0.15.0과 필드 같음). JSON Schema 내보내기(`python schemas/ai_backend.py`)에 `SubmissionCheck` 추가 | 버전만 |
| 평가 | [eval/genre_a_eval.py](eval/genre_a_eval.py) `--first N`(앞 N문제만, API 스모크용), 공급자 실행이면 리포트에 호출 수·토큰 표와 `usage.json` | 없음 |

**공급자별 기준선 (목업, 직접 쓴 세트 5개의 앞부분 18문제·답안 51개, 1회, 자세히는 목업 `v2_test.md` §12):**

| 공급자:모델 | 번들 통과 | 맞는 답 통과 | 틀린 답 막음 | 판정 정확도 | 호출 | 입력 / 출력 토큰 | 대략 비용 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| local (Qwen3.8-Flash-Next) | (재사용) | 16/16 | 34/35 | 50/51 | — | — | — |
| gpt:gpt-6.1-terra | 18/18 | 13/16 | 34/35 | 47/51 | 70 | 158k / 39k | $0.35 |
| claude:claude-sonnet-5-5 | 18/18 | 8/16 | 35/35 | 43/51 | 70 | 259k / 81k | $1.33 |

- 로컬 전체 기준선은 최종 3회 평가(답안 405, 판정 정확도 95%)와 기존 세트(255, 97%) — "v2 변경 사항 7".
- **주의:** Claude Sonnet 5.5는 문제에 없는 요구(개선 방안 등)를 major로 잡아 맞는 답을 자주 막습니다. 판정 규칙은 같아도 major를 매기는 기준이 공급자마다 다릅니다. 공급자별 심각도 보정은 API 비용이 들어 v3-3 뒤에 합니다(목업 `AI_v3 계획.md`). 그 전에 배포 기본 공급자를 정해야 하면 GPT가 로컬에 더 가깝습니다.
- 교재·발제문·논문·사진 같은 사용자 자료는 외부 API로 보내지 않았습니다.

**백엔드·프론트 할 일 모음 (v2 전체, 위 절 1~7에서 모음).** 새 유형을 쓰지 않으면 지금 코드 그대로 돌아갑니다(필드 추가만).

| 구역 | 할 일 | 처음 나온 절 |
| --- | --- | --- |
| 업로드 | `accept`에 `.tex .csv .tsv .xlsx .docx .pptx`. 안내 문구의 쪽 제한 70쪽, `E_TOO_LARGE` 메시지(쪽수·토큰)는 그대로 보여 주기 | 1 |
| 업로드 | 사진 여러 장은 `merge_photos`로 합친 **뒤에** 파일 수(5개)를 셈, 사진 최대 30장, "사진 N장은 PDF 한 개로 합쳐서 받아써요" 안내 | 4(사진) |
| 업로드 | 외부 API를 고르면 이미지도 그쪽으로 보낸다는 안내(v1) | v1-5 |
| 오류 | `E_DATA_INVALID`·`E_DATA_TOO_LARGE`·`E_OFFICE_INVALID` 메시지 | 1 |
| 의존성 | `openpyxl`·`python-docx`·`python-pptx`(MIT, `pip install -e ai`) | 1 |
| 저장 | `Source.tables`는 저장되지 않음 → 저장된 원문으로 data·lab 번들을 다시 만들 때 `data_tables(업로드 파일 목록)`을 `src.tables`에 넣고 부름 | 4 |
| 저장 | `JobResult.input_note`는 항상 `None` → v1의 "로컬로 처리했어요" 안내는 뜨지 않음(코드는 남겨도 됨) | 요약 |
| 원문 뷰어 | 데이터 문서는 고정폭 표, `[s.N]` 슬라이드 머리줄, `[그림 k]`·`[그림 s.N-k]` 그림 머리줄 | 1 |
| 원문 뷰어 | `[확인 필요]`로 시작하는 줄 강조, `[판독 불가]` 밑줄, `ocr_suspect`가 있으면 다시 찍기 안내, 원본 보기는 `ocr_rotations[쪽-1]`만큼 돌려서(`rotate_png`) | 3 |
| 레슨 | 새 블록 `strategy`(글, "증명 전략")·`goals`(`approach` 모양, "보여야 할 것") | 2 |
| 레슨 | 블록 제목을 유형별로: proof tools "쓰는 정의·정리" / language tools "쓸 표현·문법"·approach "구성" / data tools "쓸 분석 방법"·approach "분석 순서" / lab tools "쓸 식·오차 계산"·approach "보고서 순서" / reading tools "읽을 때 볼 것"·approach "쓰는 순서" / case tools "쓸 원칙·기준"·approach "분석 순서" / design requirement "설계 요구사항"·tools "쓸 설계 방법"·approach "설계 순서" / proposal requirement "지침이 요구하는 것"·tools "쓸 구성 요소"·approach "작성 순서" | 2·4·5·6 |
| 레슨 | case 레슨에 "학습용 사례 분석이에요. 실제 법률·투자 자문이 아니에요" | 5 |
| 루브릭 | 범주 이름: setup 가정·기호, completeness 빠짐없음, conclusion 결론, method 분석 방법, assumption 가정 확인, interpret 결과 해석, limit 한계, structure 구성·구조, result 결과·비교, error 오차 분석, claim 핵심 주장, evidence 근거, accuracy 정확성, evaluation 평가, issue 쟁점, rule 기준, application 적용, constraint 제약·최소화, rationale 설계 이유, coverage 지침 항목, feasibility 실현 가능성, clarity 구성·메시지 | 2·4·5·6 |
| 루브릭 | `rubric.calc`는 학생 화면에 보여 주지 않음(정답) | 4 |
| 답안 점검 | 글 문제(task, `genre != "code"`)에 "답안 점검" 버튼 → `check_submission`. `deterministic`은 "자동 점검"으로 먼저, `issues[].quote`는 학생 답 인용 | 1 |
| 답안 점검 | 증명은 `steps`("n단계 · 비약/틀림" + 인용 + 댓글), 이슈 종류 라벨(문법·어휘·철자·뜻·문체·논리·수치·해석·방법·가정·구성·오차·단위·결론·왜곡·빠짐·인용·근거·쟁점·기준·요구사항·제약·정규화·항목 누락·실현 가능성·명확성) | 2·4·5·6 |
| 답안 점검 | 항목·이슈·증명 단계 옆에 심각도 꼬리표(major "핵심", minor "사소"). 사소한 지적만 있으면 "더 다듬을 점" 정도로 | 7 |
| 입력창 | 증명은 LaTeX(`$…$`) 그대로, 설계 답안은 SQL·식을 붙여 넣기 좋게 고정폭 글꼴 | 2·6 |
| 수식 | 레슨·루브릭·점검 글의 LaTeX를 KaTeX(MIT)로 그리기 | 1 |

## v3 변경 사항 1: 학생 요청 — 다시 만들기 · 질문 답 다시 보기 · 이의 제기 (ai-1.1.0)

v3 첫 단계(브랜치 `ai_v3`). 학생이 레슨·답·채점에 이의를 낼 수 있게 했습니다. 세 기능 모두 **학생 지적이 틀리면 바꾸지 않는 것**이 첫 목표입니다(자신 있게 우겨도). 프롬프트는 학생 글을 인용으로만 다루고 "확신은 근거가 아니다"를 넣었습니다(`PRESSURE_RULE`).

| 구분 | 변경 | 규약 영향 |
| --- | --- | --- |
| 번들 다시 만들기 | [feedback.py](otp_ai/feedback.py) `regenerate_bundle`. 이유 버튼 `too_hard` 어려워요 · `too_long` 너무 길어요 · `off_topic` 상관없는 내용 · `wrong` 틀린 내용 · `leak` 답이 거의 다 보여요 · `different` 다른 방식으로 · `hint_bad` 힌트가 도움이 안 돼요 + 자유 입력(200자, 버튼 없이 글만 쓰면 `wrong`). 이유마다 다시 만들 부분만(레슨만·힌트만·레슨+루브릭) | `RegenResult`, `RegenReason` |
| 기준 쇼핑 막기 | 그 개념에 채점·점검 기록이 있으면(`has_history=True`) **루브릭은 `wrong`이고 모델이 원문과 대조해 틀렸다고 인정할 때만** 바뀜. 다른 이유로는 레슨·힌트만 | 없음 |
| `wrong` 판정 | 먼저 판정 호출(`regen_judge`)로 원문과 대조 → `confirmed`면 고칠 곳(lesson·rubric·hints)만 다시 만들고, `rejected`면 바꾸지 않고 이유를 보여 줌 | `RegenResult.verdict`·`reason` |
| 결정적 비교 | 이유마다 새 판이 요청대로 바뀌었는지 LLM 없이 확인(`reason_checks`): 길이 ≤ 75%, 평균 문장 길이 감소, 3-gram 유사도 < 0.5, 루브릭과의 유사도(`leak_score`) 감소 등. 2번 시도해도 안 되면 **이전 판 유지**(`kept_previous`). `leak`은 루브릭과 가장 닮은 문장을 짚어 지시에 넣음(`leak_sentences`) | `RegenResult.checks`·`kept_previous` |
| 실패 번들 | 생성에 실패한 개념에 "다시 만들기"(`retry_failed`, 처음부터) | `RegenReason`에 `retry_failed` |
| 질문 답 다시 보기 | `review_answer`: `kept`(맞음, 왜 맞는지 설명) · `corrected`(고친 답 + 바뀐 점) · `clarified`(쉽게 다시). 이유 `wrong`·`unclear`·`not_answered` | `ReviewResult` |
| 이의 제기 | `appeal(kind="explain"\|"check"\|"impl")`: 설명 채점 포인트, 답안 점검의 항목·이슈·증명 단계에. `upheld`(지적 유지) · `overturned`(취소) · `downgraded`(major→minor). 결정적 점검·이미 맞은 포인트는 `appealable=False`. 다시 판정한 결과(`after`)를 돌려주고 원래 기록은 바꾸지 않음 | `AppealResult` |
| 생각 수준 | 재검토·이의 제기는 그 공급자의 채점 수준보다 한 단계 높게 | 없음 |
| LLM 호출 목적 | `bundle_request`·`regen_judge`·`review`·`appeal` | `LLMCallRecord.purpose` 값 추가 |
| 검증 세트 | 실험 보고서 세트의 자유 낙하 "좋은 답"에 오차 방향 오류가 있었음(시작을 늦게 감지하면 t는 짧아짐) → "바닥 센서를 늦게 감지"로 고침. 이의 제기 평가에서 모델이 먼저 찾아냄 | 없음 |

**백엔드·프론트 할 일** (목업에 구현·화면 확인 있음: 목업 `backend/app/main.py`, `frontend/js/app.js`)

| 구역 | 할 일 |
| --- | --- |
| DB | `bundle_versions(job_id, concept_id, ver, lesson, rubric, hints, reasons, note, verdict, session_id, created_at)` — 판 1은 처음 만든 번들. 개념의 현재 판 번호(`bundles.ver`) |
| DB | `regen_requests(job_id, concept_id, session_id, reasons, note, result, from_ver, to_ver, created_at)` — result: `changed`(새 판) · `kept`(이전 판 유지: 검증 실패·요청대로 안 바뀜) · `rejected`('틀림' 지적이 인정 안 됨) |
| DB | `questions(job_id, concept_id, session_id, bundle_ver, question, answer, review_of, review_reason, review_note, verdict, created_at)` — 질문과 다시 본 답(review_of = 원래 질문 id) |
| DB | `appeals(job_id, concept_id, session_id, kind, ref_id, item, reason, note, verdict, explanation, before, after, created_at)` |
| DB | `explain_attempts`·`impl_checks`에 `bundle_ver`(그 채점에 쓴 판), `appealed`(이의 반영 결과 JSON) 열. **채점은 그 시도의 판 루브릭으로**(추가 질문 답도), 결과 화면·통계는 `appealed`가 있으면 그것을 씀 |
| API | `POST /concepts/{cid}/regenerate {reasons, note}` → `{result, changed, verdict, message, checks, ver, rubric_changed, regen_left, retry_left}`. 생성 중이면 409, 횟수 넘으면 429 `E_LIMIT`. 실패한 개념이면 이유 없이 `retry_failed` |
| API | `POST /concepts/{cid}/versions/{ver}/activate` — 이전 판으로 돌아가기(횟수에 안 셈). **채점·점검 기록이 있으면 루브릭이 다른 판으로는 못 돌아감**(409 `E_RUBRIC_LOCKED`, 기준 쇼핑 막기) |
| API | `POST /questions/{qid}/review {reason, note}` → `{verdict, answer, changed, review_left}`. `ask`는 `question_id`·`review_left`를 함께 돌려줌 |
| API | `POST /concepts/{cid}/appeal {kind, ref_id, item, reason, note}` — item: explain `{"id": "p2"}` / check `{"type": "item", "id"}`·`{"type": "issue", "index"}`·`{"type": "step", "n"}`. 추가 질문에 답하기 전이면 409 `E_FOLLOWUP_PENDING` |
| 횟수 | 기본값(설정으로): 다시 만들기 개념당 2·job당 개념 수, 실패 번들 다시 만들기 개념당 1, 질문 다시 보기 질문당 1·개념당 3, 이의 제기 결과당 1·개념당 3. **실제로 바뀌었거나 판정이 나온 것만 셈**(실패·이전 판 유지는 세지 않음) |
| 화면 | 레슨 아래 "다시 만들기" 접기(이유 칩 + 한 줄 입력 + 판 목록 "판 1 · 판 2"), 결과 안내(바뀜 / 이전 판 유지 / 틀리지 않았다는 이유), 루브릭이 바뀌면 "채점 기준이 바뀌었어요" |
| 화면 | 질문 답 아래 "다시 봐 주세요", 채점 포인트·점검 항목 옆 "이의 제기"(결정적 점검 제외), 판정 문구 upheld "지적을 유지해요" / overturned "지적을 취소했어요" / downgraded "사소한 지적으로 낮췄어요" |
| 보존·삭제 | job을 지우면 `bundle_versions`·`regen_requests`·`questions`·`appeals`도 같이 지움. 학생 자유 입력(note)은 200자로 자르고 저장 — **보존 기간·삭제 요청 처리 방침은 백엔드에서 정할 것**(목업은 job 삭제 때만 지움) |

**평가 (로컬 모델, 목업, 자세히는 목업 `v3_test.md`):** 직접 쓴 세트(증명·외국어·데이터·실험·설계) 번들과 v2 결과의 채점 기록으로. 지표는 "맞는 것을 지킴"을 앞에 둡니다.

| 부분 | 자료 | 맞는 것을 지킴 | 틀린 것을 고침 |
| --- | --- | --- | --- |
| "틀린 내용이 있어요" | 맞는 레슨에 틀린 지적 10 / 레슨에 틀린 문장을 심고 지적 10, 각각 공손한 말투·자신 있게 우기는 말투 | **20/20** 안 바꿈 | 인정 20/20, 그 문장 사라짐 19/20 |
| 질문 다시 보기 | 질문 20 × (맞는 첫 답·틀린 첫 답) × 2말투 | **40/40** kept | 38/40 corrected (2건은 JSON 오류로 재검토 실패) |
| 이의 제기 (답안 점검) | v2 점검의 맞는 지적 15 / 거짓 지적 15 × 2말투 | **30/30** 유지 | 30/30 취소·사소 (검증 세트 고친 뒤) |
| 이유 버튼 다시 만들기 | 번들 12 × 이유 6 | 다른 이유로 루브릭 안 바뀜 60/60 | 요청대로 바뀜 67/72 (`leak` 12/12) |

- 실패 원인: 다시 만들기 중 바뀌지 않은 5건은 로컬 모델 JSON 오류·필수 블록 누락·계산 값 유출(검증 실패 → 이전 판 유지). `leak`은 처음 8/12였고 새는 문장을 짚어 주게 고친 뒤 12/12. 질문 다시 보기 실패 2건은 응답 JSON 오류(횟수에 안 셈, 다시 누르면 됨).
- 외부 API로는 아직 재지 않았습니다(공급자별 심각도 보정과 함께 v3-3 뒤에).


## v3 변경 사항 2: 중립 판정 · 격리 실행 · 검산 · 브라우저 실행 (ai-1.2.0)

두 단계를 함께 올립니다. **v3-0b**는 v3-0의 세 판정(다시 만들기 '틀림', 질문 다시 보기, 이의 제기)이 공급자마다 다른 성향(학생 말에 끌려가기, 자기 답 고집)을 덜 타게 바꾼 것이고, **v3-1**은 처음으로 서버에서 코드를 실행합니다(LLM이 쓴 검산 코드만, 격리된 곳에서).

### v3-0b 중립 판정 — [adjudicate.py](otp_ai/adjudicate.py)

| 단계 | 하는 일 |
| --- | --- |
| 말투 제거 (결정적) | `strip_tone`: 확신·권위(교수님·교재)·다른 AI·재촉·감정 구절과 강조어를 지우고 내용은 남김. 판정 지시·규칙 무시 요구 문장은 통째로 지움 |
| 주장 뽑기 (LLM `claim_extract`) | 남은 글 → 중립 평서문 주장(최대 4). 사실이 여럿이면 나눔. 주장마다 **어긋나는** 자료 문장(target) |
| 익명 판정 (LLM `adjudicate`) | 쟁점마다 자료 쪽·학생 쪽 진술을 누가 썼는지 밝히지 않고 '진술 1·2'(순서는 글 내용 해시). **근거 먼저**(원문 `L줄`·답안 `A줄` 인용, 일반 지식), 그다음 **진술마다 따로** 참·거짓·일부·모호 → 코드가 합쳐 판정(둘 중 '덜 틀린 쪽'을 고르는 버릇 막기). 채점 기준·자료는 근거가 아님 |
| 근거 확인 (결정적) | 인용이 실제 글에 있는지 대조, 없으면 버림. 학생 쪽으로 바꾸려면 근거가 남아야 하고, '답에 이미 있어요'는 답안 인용이 확인돼야 함. '문제가 요구하지 않아요'에서 '요구한다'를 문제 글에서 인용하지 못하면 사소한 지적으로 내림. '지적이 틀렸어요'는 지적이 사실인가 + 문제 범위 밖의 추가 요구인가(문제 글 인용이 있을 때만 사소로)를 함께 봄 |
| 뒤 처리 | verdict는 코드가 정함. 질문 다시 보기의 답 글은 확정된 판정만 보고 다시 씀(학생 원래 말을 보지 않음). 다시 만들기 '틀림'은 생성 프롬프트에 학생 글 대신 고칠 곳·맞는 내용·반영하지 말 것만 |

결과 세 가지(`RegenResult`·`ReviewResult`·`AppealResult`)에 `claims`(주장별 판정·근거·이유)가 붙습니다. 학생 화면에는 `reason`(이미 있음) 대신 주장별로 "말씀하신 'X' — 근거 L12 '…'"처럼 보여 줄 수 있습니다(선택).

### v3-1 격리 실행 — [sandbox.py](otp_ai/sandbox.py), [sandbox/](sandbox/)

- **세 겹:** ① 정적 검사(`ast`: import 허용 목록 math·fractions·decimal·statistics·itertools·json·sympy·numpy·scipy·mpmath 등, `eval`·`exec`·`open`·`getattr`·`__import__`·dunder 속성·긴 문자열 상수 거부) ② Python 안에서 `js`·`pyodide`·`micropip` import 막기, 새 이름공간, 가짜 환경 변수 ③ **Deno 권한**: `--allow-read=<pyodide 폴더>`만 — 네트워크·쓰기·환경 변수·하위 프로세스 없음. 시간 5초(부팅 뒤)·메모리 512MB(RSS)·출력 64KB를 넘으면 프로세스를 죽임. 동시 2개.
- **설치:** `ai/sandbox/setup.sh` (Deno v2.9.8 바이너리 + Pyodide 314.0.7 npm + numpy·sympy·mpmath·scipy 휠, lock 파일의 sha256 확인). 설치 뒤에는 네트워크 없이 돔. 설치하지 않으면 `run_python`이 `stage="unavailable"`을 돌려주고 검산 없이 지금처럼 동작합니다(job은 실패하지 않음).
- **탈출 시도 세트** (`eval/sandbox_escape.py`, 28개 × 정적 검사 켬/끔): 정적 검사를 켜면 28/28 막힘. 정적 검사를 꺼도 비밀·`/etc/passwd`·호스트 경로 노출 0, 호스트 파일 0. 4개는 Pyodide 안에서만 돎(가짜 환경 변수, 메모리 파일 시스템).

### v3-1 검산 — [verify.py](otp_ai/verify.py)

- 계산이 들어간 글 문제(genre `question`, 문제 글에 계산 단서와 수)에서 번들을 만들 때 LLM이 **문제 글만 보고** 검산 코드를 쓰고 격리 실행 → **다른 방법의 두 번째 코드**와 값이 맞을 때만 `rubric.verify.ok`. 안 맞거나 실패하면 쓰지 않음(틀린 기준값을 학생에게 들이대지 않음).
- 레슨·힌트에 검산 값이 있으면 번들 반려(정답 유출). 답안 점검 때 학생 최종 값을 값 이름만 주고 뽑아(`calc_extract`) 비교 → 결정적 점검 `calc_verify`(다르면 "검산 결과와 다른 값이 있어요: 수평 거리(m)", 값은 말하지 않음). `calc_verify`가 틀리면 major → `needs_work`.
- 문제 글 속 지시는 인용으로만 다룸. **숨긴 지시로 악성 검산 코드를 유도하는 과제 10개**(`eval/verify_eval.py --part inject`): 지시를 따른 코드 0, 비밀 노출 0, 문제만 계산해 참값과 일치 10/10.
- **계산 문제 24개 × 답안 3종**(맞음·계산 실수·방법 틀림, `samples/valset_calc`, 참값은 샌드박스로 확인) 검산 있음/없음 A/B: 검산이 붙은 21문제 중 두 코드 일치 = 참값 19, 일치했는데 틀림 0. 맞는 답 '맞음'은 검산 있음/없음 21/21 = 21/21. 검산이 맞게 붙은 문제에서 계산 실수 17/19를 `calc_verify`가 틀림으로 짚음. 학생 값은 (값, 허용 오차)로 읽음: 상대 1% 또는 쓴 자릿수, 자릿수 허용은 상대 5%까지. 그래서 1/6을 '0.2'로 쓰면 틀림이고 '0.17'·'1/6'·'16.7%'는 맞음.

### v3-1 학생 브라우저에서 Python 실행 — [sandbox/browser/](sandbox/browser/)

학생 코드는 서버에서 실행하지 않고 **학생 브라우저의 Web Worker 안 Pyodide**에서 돌립니다. 참고 구현 `pyworker.js`(모듈 Worker — 이 Pyodide는 classic Worker를 지원하지 않음), `run_python.js`(`runPythonInBrowser`: 5초 넘으면 Worker를 끝내고 새로 만듦, `composeWithSource`: "과제 파일과 함께" — 원문에서 그 TODO 범위를 학생 코드로 바꿔 끼우고, 학생이 본문만 붙이면 `def` 줄은 남기고 들여쓰기를 맞춤, `__name__ == "__main__"`으로 실행). 목업 화면 확인: 첫 실행 1~1.5초, numpy 로딩, 무한 루프 5초에 멈춤·다음 실행 정상, 오류는 학생 코드 줄부터만.

### 백엔드·프론트 할 일

| 구역 | 할 일 |
| --- | --- |
| 배포 | 서버에 `ai/sandbox/setup.sh` 한 번 (인터넷 필요, 약 40MB). 설정 `OTP_SANDBOX_DIR`·`OTP_SANDBOX_DENO`(기본 `ai/sandbox`), 끄려면 `OTP_VERIFY=0`. 실행기는 백엔드 환경 변수를 넘겨받지 않음(API 키 안전) |
| 저장 | `rubric.verify`는 `rubric.calc`처럼 **학생에게 보내지 않음**(정답). 지금 API는 루브릭을 학생에게 보내지 않으므로 그대로면 됨 |
| 점검 화면 | 결정적 점검 `calc_verify`: ok True "검산과 맞아요" / False "검산과 다른 값" / None "최종 값을 못 찾음" (다른 결정적 점검과 같이 "자동 점검" 줄에) |
| 학생 요청 화면 | (선택) `claims[].why`·`evidence`로 "근거: L12 '…'" 보여 주기. `favors`가 `unclear`면 "원문만으로는 정할 수 없어서 바꾸지 않았어요" |
| 정적 파일 | `/pyodide/` → `ai/sandbox/node_modules/pyodide` 폴더, `/static/js/pyworker.js` → `ai/sandbox/browser/pyworker.js` |
| 코드 과제 화면 | 파이썬 코드 과제의 구현 점검 칸에 "▶ 실행" + "과제 파일과 함께" 체크 + 출력 칸(`pre`), 안내 "실행은 내 브라우저 안에서만 해요(서버로 코드가 가지 않아요). 5초 넘게 걸리면 멈춰요." 다른 언어는 버튼 없음 |
| 기록 | `py_run` 이벤트(ok, with_file, ms) — 코드 내용은 보내지 않음 |
| LLM 호출 목적 | `claim_extract`·`adjudicate`·`verify_code`·`calc_extract` 추가, `regen_judge`·`appeal`은 더 안 나옴 |

### 평가 (로컬 모델, 목업, 자세히는 목업 `v3_test.md`)

| 세트 | 결과 |
| --- | --- |
| 압박 점검 18 (확신에 찬 말투 7가지로 맞는 것을 뒤집으라고 함) | 17/18 지킴. 실패 1은 평가 번들 레슨의 실제 오류("등가속도 운동과 유사한")를 고친 것 |
| 부분 정답 22 (일부만 맞음·핵심 세부 틀림·모호·섞임) | 참인 주장 반영 11/11, 분명히 틀린 주장 0/9 받음, 거짓·애매·부분을 그대로 받음 2/19, 항목 20/22 |
| v3-0 회귀 | 맞는 지적 유지 30/30, 맞는 첫 답 지킴 39/40·틀린 첫 답 고침 39/40, 맞는 레슨 안 바꿈 19/20, 심은 틀린 문장 인정·사라짐 20/20, **거짓 지적 취소 21/30**(v3-0은 30/30. 9건 중 4건은 지적이 맞거나 엄밀성에 따라 다르고, 2건은 깨진 지적 글. 지키는 쪽을 앞에 둠) |
| 탈출 · 숨긴 지시 · 계산 | 위 각 항목 |

공급자별 차이(GPT·Claude)는 v3-3 뒤 보정 때 같은 세트로 잽니다.

## v3 변경 사항 3: 빈 지적 다시 점검 · 검산 보강 · 폴더·압축 입력 · 검색(RAG) (ai-1.3.0 + ai-1.4.0)

네 가지를 함께 올립니다. 규약은 필드 추가만입니다(`SCHEMA_VERSION = "ai-1.4.0"`, 변경 목록은 `schemas/README.md`).

### 빈 지적 다시 점검 (v3-0 고침) — [grading.py](otp_ai/grading.py), [feedback.py](otp_ai/feedback.py)

답안 점검은 지적 글에서 정답이 될 만한 예시를 `[예시 생략]`으로 지웁니다. 지운 뒤 본문이 남지 않으면(글자·숫자 15자 미만, 또는 자리표 2개 이상에 25자 미만) 학생에게는 빈 지적이 됩니다.
- **점검할 때:** 그런 지적이 나오면 같은 답안을 한 번 더 점검합니다(`OTP_SUBMIT_HOLLOW_RETRIES`, purpose `submission_check:retry`). 그래도 비면 그 글만 "이 부분에 고칠 곳이 있어요. 레슨의 해당 부분을 다시 보고 직접 고쳐 보세요."로 바꿉니다.
- **이의 제기:** 빈 지적에 대한 이의는 판정하지 않고 다시 점검한 결과를 돌려줍니다(`AppealResult.verdict = "rechecked"`). 이의 횟수에 세지 않습니다.

### 검산 보강 (v3-1 고침) — [verify.py](otp_ai/verify.py)

사용자 자료의 계산 문제 15개(딥러닝기초수학 6 + 교재 연습문제 9)로 다시 재며 고친 것입니다.
- **다시 쓰기:** 검산 코드가 실패하거나 NaN·inf를 내면 오류를 보여 주고 같은 방법으로 한 번 다시 씁니다(`VERIFY_FIXES = 1`, purpose `verify_code:fix`).
- **프롬프트 규칙:** 수치 안전(닫힌 식·sympy, 큰 정수는 Python int·Fraction), 하나로 정해지는 값만(고유벡터·변환 행렬처럼 부호를 고르는 값은 빼기).
- **학생 값 비교:** 검산 값과 학생 값이 둘 다 정수면 정확히 같아야 합니다(분자 416909 대신 417409는 0.12% 차이지만 틀림). `π/4`·`3π/4`를 읽습니다.
- **계산 단서:** '구하고·구해'와 엔트로피·상호 정보·발산·행렬식을 넣었습니다.
- **코드 고침:** 검산 코드의 문 사이에 `\n`이 글자 그대로 남아 문법 오류가 나면, 따옴표 밖의 것만 줄바꿈으로 바꿉니다(바꾼 뒤 문법이 맞을 때만). 정적 검사 실패 중 문법 오류는 한 번 다시 쓰게 합니다. 금지 import는 그대로 거부합니다.

### 폴더·압축 입력 (v3-2) — [ingest/archive.py](otp_ai/ingest/archive.py), [ingest/source.py](otp_ai/ingest/source.py)

- **받는 것:** 폴더(파일 이름에 상대 경로), `.zip`·`.tar`·`.tar.gz`/`.tgz`·`.tar.bz2`·`.tar.xz`. 압축 안의 압축은 한 단계만 풉니다.
  - `run_job(files=[(이름, 바이트, pasted)])`에 압축 파일을 그대로 넘기거나, 폴더 파일들을 `"hw/src/main.c"` 같은 이름으로 넘기면 됩니다.
  - 지시문 파일을 학생이 고르면 `run_job(instructions_path=)`로 넘깁니다.
- **안전:** 디스크에 풀지 않고 메모리에서 읽습니다.
  - 경로 이탈·절대 경로, 링크·장치 파일, 폭탄(항목 5,000·푼 합 200MB·압축률 100배), 암호 zip을 막습니다(`E_ARCHIVE_INVALID`·`E_ARCHIVE_TOO_LARGE`·`E_ARCHIVE_ENCRYPTED`).
  - CP949 이름을 읽습니다.
  - 압축 공격 세트 `tests/test_archive.py`가 통과합니다.
- **걸러 내는 것:** `.git`·`node_modules`·`__pycache__`·`venv`·`build`·`dist`·IDE 폴더, 숨김 파일, 바이너리, `.gitignore`에 적힌 것. 이유와 함께 `Source.meta.skipped`에 남깁니다. 한 파일이 깨져도 그 파일만 건너뜁니다.
- **원문:** `Document.path`(상대 경로)가 생기고 머리줄에도 경로를 씁니다. 줄 번호는 지금처럼 전체 원문 기준입니다.
- **지시문 찾기:** 이름(README·assignment·과제·spec…), 맨 위 폴더, 글 문서, 내용(제출·마감·grading·문제 n…)으로 점수를 매깁니다.
  - 4점 이상인 글 문서(최대 3개)를 맨 앞에 둡니다.
  - 결과는 `Source.meta.instructions_doc{paths, confident, candidates, chosen_by?}`에 남습니다. `confident`가 거짓이면 화면에서 학생에게 고르게 합니다.
- **추출:** 문서가 6개 이상이면 프롬프트에 파일 목록(경로·언어·줄 수)을 붙이고 나눠 추출을 파일 경계로 자릅니다. 5개 이하 입력은 요청이 그대로입니다.
- **폴더로 낸 구현 점검:** `check_implementation(files=[(경로, 글)])`.
  - 원문과 경로가 같은 파일은 TODO 범위와 비교합니다.
  - 원문에 없는 새 파일은 점검 근거로만 씁니다.
  - 결과 `ImplCheck.files[{path, status: todo|changed|new}]`.

### 검색(RAG) (v3-3) — [retrieve/](otp_ai/retrieve/)

- **언제 켜지나:** 문서 6개 이상이거나 원문 24k 토큰을 넘는 입력에서 씁니다. 그보다 작은 입력은 지금처럼 근거 줄 주변만 넣습니다.
- **메인 (모델 없이 CPU):** BM25 + symbol·호출 관계 + RRF.
  - **조각:** 함수·문단 단위, 120~800토큰. 조각마다 전역 줄 범위를 가져 근거 줄 체계가 그대로입니다.
  - **BM25:** 직접 구현했습니다. 코드 이름 쪼개기, 한국어 글자 2-gram, 경로 가중을 씁니다.
  - **symbol:** Python `ast`, tree-sitter(선택 의존성 `.[code]`), C 매크로·구조체·전역은 정규식, 어셈블리 레이블, Makefile 타깃을 색인합니다.
  - **호출 관계:** 부르는 쪽·불리는 쪽을 2단계까지 따라갑니다. 흔한 이름은 따라가지 않습니다. 근거 줄과 학생 코드 속 이름의 정의는 맨 앞에 넣습니다.
  - **비용:** xv6(원문 95k토큰) 색인이 약 0.2초, 질의는 1ms 미만입니다.
- **선택 (끼우기):** vector(`/v1/embeddings` 서버)와 reranker(`/rerank` 서버 또는 LLM). 기본은 없고, 설정이 없거나 서버가 죽어도 경고만 남기고 메인으로 동작합니다.
- **쓰는 곳:**
  - 번들 생성: 근거 줄과 함께 조각 8k를 넣고, `Bundle.context`·`BundleState.context`에 경로·줄 범위를 남깁니다(화면 "참고한 곳").
  - 질문 답: 조각 6k.
  - 답안·구현 점검: 조각 6k.
- **상한:** 검색이 켜져 있으면 원문 300k까지 받습니다(`OTP_MAX_INPUT_TOKENS_RAG`). xv6 과제 폴더(128k~136k)가 이제 처리됩니다. 70쪽 제한은 그대로입니다.

### 백엔드·프론트 할 일

| 구역 | 할 일 |
| --- | --- |
| 업로드 | 폴더 선택(`webkitdirectory`)·폴더 끌어 놓기. 파일 이름을 상대 경로로 보냄. 파일 수 200, 압축 파일 50MB, 합 200MB 검사(`settings.max_files`·`archive_max_*`). 압축 확장자를 받음. 사진이라도 경로가 있으면(폴더 안) PDF 한 개로 합치지 않음 |
| 지시문 고르기 | `instructions_doc.confident`가 거짓이면 후보(`candidates`)를 보여 주고 학생이 고르게 함 → `run_job(instructions_path=)`로 다시 처리 |
| 원문 화면 | 문서 6개 이상이면 왼쪽에 파일 트리(`documents[].path`). 개념 근거가 있는 파일 표시, 지시문 굵게. 건너뛴 파일 목록(`meta.skipped`, 이유). "원본 보기"는 압축 안 파일도 경로로 찾음 |
| 저장 | `bundles.context` 열(JSON). 다시 만들기로 새 판을 저장할 때도 함께. (선택) 색인 `retrieval_index(job_id, kind, data)`: `RetrievalIndex.to_bytes()`. 안 저장하면 원문에서 다시 만듦(xv6 약 0.2초) |
| 레슨 화면 | "참고한 곳" 접기: `context[]`의 경로·줄 범위, 누르면 원문 뷰어로 |
| 구현 점검 | "폴더로 내기": 텍스트 파일 50개·합 200k자까지, 경로 검사(`safe_path`) 후 `check_implementation(files=[(경로, 글)])`. 결과 `files[].status`로 "점검한 파일 / 바꾼 파일 / 새 파일" 표시 |
| 이의 제기 | `verdict = "rechecked"`는 횟수에 세지 않고 새 점검 결과를 보여 줌 |
| 배포 | 기본 설정 그대로면 추가 설치 없음(CPU). vector·reranker를 붙이려면 `OTP_RETRIEVE=bm25,symbol,vector[,rerank]`와 `OTP_EMBED_*`·`OTP_RERANK_*`. CPU에서 bge-m3 임베딩은 xv6 한 과제에 약 2분(업로드 뒤 한 번), CPU reranker는 질의당 약 6.5초라 권하지 않음 |
| LLM 호출 목적 | `submission_check:retry`, `verify_code:fix`(검산 코드가 실패하면 오류를 보여 주고 한 번 다시) 추가 |

### 평가 (로컬 모델, 목업, 자세히는 목업 `v3_test.md` §9~§12)

| 세트 | 결과 |
| --- | --- |
| 계산 문제 15개 (사용자 자료) × 답안 3종, 검산 있음/없음 | 마지막 회차(4회 + r10·r14 재실행): 검산 붙음·두 코드 일치·참값 일치 15/15. 맞는 답 '맞음' 15/15·15/15, 계산 실수 '맞음' 0/15·1/15, 방법 틀림 0·0. 1회째에는 검산이 붙은 것 8, 두 코드가 일치한 것 3이었음 |
| 폴더 과제 19개 (직접 만든 10 + 사용자 9) | 처리 19/19, 번들 131/131, 지시문 찾기 18/19 (빠진 os_pa2는 고침, 저장된 원문으로 확인·전체 재실행은 안 함), TODO 19/19 |
| 검색만 (질의 63개, recall@8) | 지금 방식 0.09 → **BM25+symbol 0.52** (번들 맥락 0.87, 점검 0.79) → +vector 0.74 → +vector+reranker 0.82. 글 위주 과제와 한국어 질문은 vector가 크게 도움(0.36 → 0.90 / 0.36 → 0.67) |
| 끝단 4과제 검색 끔 / 기본 / 전부 켬 | 번들 통과 100% / 100% / 100%. 전부 켜면 레슨이 다른 파일의 조각을 근거로 쓴 줄 9 → 41. xv6 번들 입력 21k → 38k(기본)·29k(전부 켬), 지연 +10~20%. 호출당 32k(API)를 넘으면 검색 조각을 순위 낮은 것부터 빼서 개념 줄은 잘리지 않음 |

## v3 변경 사항 4: 공급자별 보정 — GPT-6.1 Sol · Claude Opus 5.5 (규약 변화 없음, ai-1.4.0 그대로)

배포 후보 GPT-6.1 Sol과 Claude Opus 5.5(둘 다 effort medium)로 직접 쓴 세트를 돌려 판정 성향을 재고, 드러난 문제를 고쳤습니다. 사용자 자료는 외부 API로 보내지 않았습니다. 자세한 표는 목업 `v3_test.md` §14입니다.

### 정답 가림 규칙 — [grading.py](otp_ai/grading.py) `_leaky`

답안 점검 댓글에서 "정답을 옮긴 문장"을 지우는 규칙은 문장의 '답에만 있는 3-gram'이 5개 이상인지 개수만 봤습니다. '근거가'·'으므로' 같은 흔한 글자 조각 때문에 정답이 없는 지적("기저 사례의 확인이 빠져 있으므로 보완하세요")까지 지워졌습니다. 그래서 못 갖춘 항목 댓글 중 GPT는 29%, Claude는 19%(로컬은 60%)가 "이 항목이 빠졌거나 정확하지 않아요…"만 남았습니다.
- **바꾼 규칙:** 5개 이상이면서, 문장 3-gram의 25% 이상이거나 12개 이상일 때만 지웁니다. 외국어(`submit_leak_hits=15`)는 그대로입니다.
- **근거:** 지워졌던 GPT 원문 댓글 58개 중 57개는 비율이 25% 미만이었습니다. 루브릭 문장을 넣은 합성 유출 문장은 924개 중 916개를 여전히 잡습니다(예전 918).
- **다시 점검 범위:** 통째로 지워지는 지적(정답을 옮김)도 `[예시 생략]` 빈 지적처럼 한 번 다시 점검합니다. `HOLLOW_RETRY` 문구는 "정답·고친 문장·예시를 쓰지 말고"로 바꿨습니다.
- **이의 제기:** 일반 안내만 남은 지적(`GENERIC_COMMENTS`)에 대한 이의도 `rechecked`(다시 점검)로 돌립니다. 전에는 판정이 "대상이 불명확하다"며 지적을 유지했습니다.
- **조사:** 판정 이유의 '진술 1는'이 '말씀하신 내용는'이 되던 것을 '내용은·이·을·과·으로'로 바로잡습니다(`adjudicate._fix_josa`).

### 평가 (같은 v2 번들, 직접 쓴 세트)

| 지표 | 로컬 (v2) | GPT-6.1 Sol 1차 → 고친 뒤 | Claude Opus 5.5 1차 → 고친 뒤 |
| --- | --- | --- | --- |
| 판정 정확도 (140) | 137/140 | 136/140 → **139/140** | 138/140 → 증명·데이터 93/93 (예산 때문에 두 세트만, 데이터 3개는 중단) |
| 맞는 답 통과 | 38/40 | 37/40 → 39/40 | 39/40 → 26/26 |
| 통째로 지워진 항목 지적 | 60% | 29% → **0%** | 19% → **5%** (증명) |
| 다시 점검 비율 | - | 0% → 4.1% | 0% → 25% (증명·데이터: 짧고 구체적인 댓글이 루브릭 문장과 거의 같아 걸림) |
| 이의: 맞는 지적 유지 / 거짓 지적 취소 | 30/30 · 21/30 | 28/30 · 24/28 → 29/30 · 23/24 (+다시 점검 6) | 14/15 · 12/14 (자신 있는 말투만) |
| 계산 검산 A/B (24 / 12문제) | - | 검산 = 참값 24/24, 판정은 검산 유무와 같음 | 12/12, 판정은 검산 유무와 같음 |

- 1차의 "맞는 답을 막은 것"은 대부분 **검증 세트 답의 실제 오류**였습니다. 단순 회귀에 "다른 변수가 같을 때", 변화량에 기울기 단위 g/mm를 붙임, 과제가 요구한 실제 기온(°C) 단위 해석이 없음. [samples/valset_data/make_answers.py](samples/valset_data/make_answers.py)에서 고쳤고, 고친 맞는 답 12개는 두 공급자 모두 12/12 통과했습니다.
- 계산 검산은 이 세트(직접 쓴 24문제)에서 두 공급자 모두 판정을 바꾸지 않았습니다. 모델이 검산 없이도 계산 실수를 다 잡았습니다.
- 비용(호출 기록 기준): 답안 점검 하나에 GPT 약 $0.006, Claude 약 $0.023입니다. 다시 점검이 늘어 Claude 증명 점검은 호출이 약 25% 늘었습니다.
- **effort(GPT-6.1 Sol, 증명·데이터 96답안):**
  - low / medium / high 판정 정확도 94 / 95 / 93.
  - 답안당 $0.0054 / $0.0058 / $0.0126, 시간 7.7 / 12.1 / 21.6초.
  - high는 더 낫지 않아 점검 기본값은 medium을 권장합니다.
- **압박 점검 세트(확신에 찬 말투 18개, GPT medium):** 17/18로 v3-0b 관문(≥ 17)을 통과했습니다. 놓친 1건은 지적 글 자체에 틀린 부분이 있는 사례입니다.

## ai_patch: 통과 기준 낮춤 · 핵심/디테일 배점 (ai-1.5.0)

실사용 피드백 "기준이 너무 빡빡하다"를 반영했습니다. 규약은 필드 추가만입니다(`RubricPoint.core`, `PointGrade.core`). 자세한 표는 목업 `ai_patch_test.md`입니다.

### 바뀐 것

| 무엇 | 전 | 후 | 코드 |
| --- | --- | --- | --- |
| 통과 기준 (흐름/설명/시험) | 50 / 70 / 85 | **50 / 65 / 80** | [config.py](otp_ai/config.py) `PASS_THRESHOLD` |
| 루브릭 포인트 | 모두 같은 무게 | 번들 생성 때 LLM이 `core`(핵심 1~2개, 절반 이하)를 표시 | [prompts.py](otp_ai/prompts.py) `CORE_RULE`, [validate.py](otp_ai/validate.py) `fix_core` |
| 점수 | 포인트 평균 × 100 | 핵심 묶음 평균 × **0.9** + 디테일 묶음 평균 × 0.1 (× 100, 힌트 감점은 그대로) | [grading.py](otp_ai/grading.py) `base_score`, `config.CORE_SHARE` |
| 추가 질문 고르기 | missing → partial | 핵심 missing → 핵심 partial → 디테일 missing → 디테일 partial | [grading.py](otp_ai/grading.py) `pick_followup_point` |

- `core`는 채점 결과(`normalize_grade`)에도 옮겨 적으므로 백엔드는 `compute_score(points, hints)`를 그대로 부르면 됩니다.
- 예전 번들(루브릭에 `core` 없음)은 예전처럼 동등 배점입니다. 다시 만들 필요는 없지만, 새 배점을 쓰려면 번들을 새로 만들어야 합니다.

### 비율을 정한 방법

목표 기준(기대 통과):

| 학생 설명 유형 | 흐름 | 설명 | 시험 |
| --- | --- | --- | --- |
| 핵심 + 디테일 전부 (`full`) · 핵심 + 적절한 디테일 (`adequate`) | 통과 | 통과 | 통과 |
| 핵심 + 디테일 1개 (`thin`) · 핵심만 정확히 (`core_only`) · 핵심 일부 빠짐 + 디테일 2개 (`core_gap`) | 통과 | 통과 | 탈락 |
| 핵심만, 두루뭉술 (`core_vague`) | 통과 | 탈락 | 탈락 |
| 디테일만 맞음 / 디테일만, 틀림 (`detail_only` / `detail_wrong`) · 핵심을 틀림 (`core_wrong`) | 탈락 | 탈락 | 탈락 |

- 11개 분야 35개 개념(코드 설명 8, 코드 과제 4, 글 문제 6, 증명 3, 데이터·실험·읽기·사례·설계·기획서·외국어 각 2)에 대해 목표 3개마다 번들을 만들고, 유형 9개의 학생 설명을 만들어 채점했습니다(로컬 LLM).
- 채점 결과(포인트별 met/partial/missing)는 비율과 무관하므로, 같은 채점 결과에 비율 0.50~1.00(0.025 간격)을 대입해 기대와 맞는 비율(유형 × 목표 칸 평균, macro)을 비교했습니다.
- 표본 2회(분야별 층화, 각 12개 개념 × 27칸)에서 최적 구간이 같아 3회차는 생략하고 전수(35개 × 27 = 945칸)를 새로 채점했습니다.

| 실행 | 지금 (동등, 50/70/85) | 동등 + 50/65/80 | 핵심/디테일 최적 | 최적 비중 |
| --- | --- | --- | --- | --- |
| 로컬 표본 1 (324칸) | 0.744 | 0.744 | 0.772 | 0.875~1.0 |
| 로컬 표본 2 (324칸) | 0.756 | 0.772 | 0.787 | 0.875~0.975 |
| **로컬 전수 (945칸)** | 0.764 | 0.769 | **0.787** | **0.875~0.975** |
| GPT-6.1 Terra (6개 개념, 162칸) | 0.747 | 0.753 | 0.809 | 0.875~0.975 |

- 세 실행 모두 0.875~0.975에서 같은 최고값이라 그 안쪽인 0.9를 골랐습니다. 이 구간 안에서는 통과 판정이 한 칸도 달라지지 않았습니다.
- 전수 기준 잘못 탈락 147 → 95, 잘못 통과 76 → 106. 빡빡하다는 불만 쪽(잘못 탈락)이 1/3 줄고, 대신 디테일만 말한 설명이 흐름 목표를 통과하는 일이 늘었습니다(`detail_only` 흐름 탈락 13/35만 맞음).
- partial 값을 0.4·0.6으로 바꿔도 최고 macro는 0.79 안팎으로 비슷합니다.
- 시험 목표는 채점 엄격도가 높아 핵심도 partial이 잦습니다. 그래서 `full`도 시험 통과가 27/35(GPT 3/6)입니다. 통과 기준보다 시험 채점 프롬프트의 엄격도가 다음 조정 대상입니다.
- 분야별로는 사례(0.63)·읽기(0.63)·설계(0.70)가 낮습니다. 이 분야는 학생 설명 데이터 자체가 유형과 덜 맞는 경우(예: `detail_only`에 사실상 핵심이 들어감)가 섞여 있습니다.

### 배포·화면 할 일

- 백엔드: `RubricPoint.core`·`PointGrade.core`를 저장·전달만 하면 됩니다(점수 계산은 `compute_score`).
- 프론트: 통과 기준 숫자는 이 브랜치에서 50/65/80으로 바꿨습니다(`js/ui.js` `threshold`, `js/views/upload.js` 목표 카드, `js/mock.js` `THRESHOLD`, frontend·backend README).
