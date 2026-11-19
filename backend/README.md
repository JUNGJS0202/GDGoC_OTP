# 백엔드 (`backend/`)

FastAPI 앱 하나가 API, 백그라운드 job 워커, 프론트 정적 파일을 모두 맡습니다. AI 기능은 `ai/`의 `otp_ai` 패키지를 import해서 쓰고, 데이터는 PostgreSQL(배포: Cloud SQL)에 저장합니다.

- **AI ↔ 백엔드 규약은 [`schemas/ai_backend.py`](../schemas/ai_backend.py)가 기준**입니다. 백엔드는 AI 출력(개념, 레슨, 루브릭, 채점 결과 등)을 고치지 않고 JSONB 열에 그대로 저장하고, API로도 그 모양 그대로 돌려줍니다. 백엔드가 붙이는 값(번들 상태, 시도 번호 등)은 그 옆에 필드를 추가하는 식으로만 붙입니다.
- 테스트(`tests/test_api.py`)가 API 응답을 규약 모델로 검증합니다.
- 목업(`BDUCKYEE/OTP_mockup`)의 `main.py`, `pipeline.py`, `db.py`를 옮긴 것입니다. 바뀐 점은 맨 아래에 정리했습니다.

## 구조

```
backend/
├── app/
│   ├── main.py       API (엔드포인트 목록은 아래), Basic Auth, 프론트 정적 파일
│   ├── pipeline.py   job 워커: otp_ai.run_job을 돌리고 콜백마다 DB에 저장, 재시작 복구
│   ├── db.py         PostgreSQL 스키마(테이블 11개)와 접근 함수 (asyncpg)
│   └── config.py     백엔드 설정 (AI 설정은 otp_ai.settings)
├── tests/            API 전체 흐름 테스트 (가짜 LLM + 테스트용 PostgreSQL)
├── requirements.txt      실행 의존성
└── requirements-dev.txt  테스트 의존성
```

## 로컬 실행

PostgreSQL이 필요합니다. Docker가 있으면 레포 루트의 `docker-compose.yml`을 쓰면 됩니다.

```bash
# 방법 1: DB와 앱을 모두 컨테이너로 (가짜 LLM)
docker compose up --build                     # → http://localhost:8080

# 방법 2: DB만 컨테이너, 앱은 직접 실행 (코드 고치면서 볼 때)
docker compose up -d db
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ai -r backend/requirements-dev.txt     # 레포 루트에서
cd backend
OTP_DATABASE_URL=postgresql://otp:otp@localhost:5432/otp OTP_LLM_PROVIDER=fake OTP_DEBUG_API=1 \
  uvicorn app.main:app --reload --port 8080
```

PowerShell에서는 환경 변수를 `$env:OTP_DATABASE_URL="postgresql://otp:otp@localhost:5432/otp"`처럼 따로 지정합니다. 실제 LLM을 쓰려면 `OTP_LLM_PROVIDER=openai`와 `OTP_LLM_BASE_URL`, `OTP_LLM_MODEL`, `OTP_LLM_API_KEY`를 환경 변수로 넣습니다(키는 파일에 쓰거나 커밋하지 않기).

## 테스트

```bash
docker compose up -d db
docker compose exec db createdb -U otp otp_test       # 처음 한 번
cd backend
OTP_TEST_DATABASE_URL=postgresql://otp:otp@localhost:5432/otp_test python -m pytest -q
```

- 테스트마다 테스트 DB의 테이블을 **모두 지우고** 새로 만듭니다. 개발용 DB(`otp`)와 다른 DB를 주세요.
- `OTP_TEST_DATABASE_URL`이 없으면 DB 테스트는 건너뜁니다(skip). CI는 PostgreSQL 서비스 컨테이너로 항상 돌립니다.

## 설정 (환경 변수)

| 변수 | 기본값 | 의미 |
|---|---|---|
| `OTP_DATABASE_URL` | (필수) | PostgreSQL 주소. 배포에서는 Secret Manager `database-url` |
| `OTP_DB_POOL_MAX` | `5` | 연결 풀 크기 |
| `OTP_BASIC_AUTH` | 없음 | `user:pass`면 모든 요청에 HTTP Basic 인증. 배포에서는 Secret Manager `basic-auth` |
| `OTP_DEBUG_API` | `0` | `1`이면 `/api/debug/*`, 세션 없는 전체 job 목록, 내부 오류 상세를 연다. 공개 배포에서는 `0` |
| `OTP_FRONTEND_DIR` | `<레포>/frontend` | 정적 파일 폴더 |
| `OTP_LLM_*` 등 | | AI 설정. [ai/README.md "설정"](../ai/README.md#설정) |

## API

모든 응답은 JSON, 오류는 `{"error": {"code", "message"}}`입니다. `session_id`는 `POST /api/sessions`로 받고, 같은 사람의 힌트·설명 시도를 묶는 데 씁니다(없으면 "세션 없음"끼리 묶임).

| 메서드 · 경로 | 용도 | 응답 (AI 규약 모델) |
|---|---|---|
| `POST /api/sessions` `{pet?: "on"\|"off"}` | 세션 시작. pet 없으면 무작위 (펫 A/B 비교) | `{session_id, pet_enabled}` |
| `GET /api/sessions/{sid}` | 세션 조회 | |
| `POST /api/events` `{type, session_id?, job_id?, concept_id?, payload?}` | 화면 이벤트 기록 | `{ok}` |
| `GET /api/health` | 상태 (DB, LLM, 워커, 큐, 설정) | |
| `POST /api/jobs` (multipart) `file` 또는 `code`(+`filename`), `goal`, `scope`, `instructions`, `session_id` | 업로드 → 백그라운드 생성 시작 (202) | `{job_id}` |
| `GET /api/jobs?session_id=` | 내 과제 목록 | |
| `GET /api/jobs/{id}` | 대기·개념 목록 화면. 개념은 준비되는 대로 `status: ok` | `concepts[]` = `Concept` + `status`·`attempts`·`ready_at`, `error` = `{code: ErrorCode, message}`, `progress.stages[]` |
| `GET /api/jobs/{id}/source` | 원문 뷰어 | `Source`의 `filename`, `kind`, `lines`, `cells` |
| `POST /api/jobs/{id}/retry` | 실패한 job·번들 다시 생성 (보여 준 번들은 그대로) | |
| `DELETE /api/jobs/{id}` | 과제와 관련 기록(LLM 호출 기록 포함) 삭제 | |
| `GET /api/jobs/{id}/concepts/{cid}?session_id=` | 학습 화면. **루브릭 포인트는 채점 전 숨김** | `concept`: `Concept`, `lesson`: `Lesson`, `task`: `Rubric.task`, `n_points`, `n_hints`, `hint_levels`, `hints_used`, `needs`/`used_by`, `last_attempt`, `last_check` |
| `POST …/{cid}/hint` `{session_id}` | 다음 힌트 (1회당 −10점) | `{hint, hints_used}` |
| `POST …/{cid}/ask` `{text}` | 레슨 근거 질문 (채점 안 함) | `{answer}` (마크다운) |
| `POST …/{cid}/explain` `{text, session_id}` | 1차 설명 채점 → 추가 질문 | 아래 "설명 시도" |
| `POST …/{cid}/followup` `{text, session_id}` | 추가 질문 답 → 2차 채점 | 아래 "설명 시도" |
| `POST …/{cid}/check` `{text, session_id}` | 구현 점검 (solve) | `ImplCheck` |
| `POST …/{cid}/submit` `{text}` | 자유 제출 피드백 | `{feedback}` |
| `GET /api/jobs/{id}/results?session_id=` | 결과 화면: 개념별 최근 시도 점수, 빠진 포인트, 복습 목록, 약점 | |
| `GET /api/debug/jobs/{id}/calls`, `…/attempts`, `…/error` | 개발용 (`OTP_DEBUG_API=1`) | |
| `GET /`, `/css/…`, `/js/…` | `frontend/` 정적 파일 | |

**설명 시도** (`explain`, `followup`, `last_attempt`):

```json
{
  "attempt_id": 12, "try_no": 1, "round": 1,
  "round1_text": "…", "round2_text": null,
  "points": [{"id": "p1", "result": "met", "reason": "…", "text": "루브릭 포인트 문장", "lines": [12, 18], "category": null}],
  "round1_points": [ … ],
  "followup": {"point_id": "p2", "question": "빈 리스트가 들어오면 뭘 돌려줘야 할까?"},
  "score": 62.5, "passed": false, "threshold": 70, "hints_used": 0,
  "feedback": "3개는 잘 짚었어. 그런데 '입출력' 부분이 조금 부족했어.",
  "misconceptions": []
}
```

- `points[]`는 `PointGrade`(`id`, `result`, `reason`)에 루브릭 포인트의 `text`, `lines`, `category`를 붙인 것입니다(채점 후에는 공개).
- `score`는 0~100(`compute_score`, 힌트 감점 포함), `passed`는 학습 목표별 기준(50/70/85) 이상인지입니다. **0~1이 아니므로 화면에서 ×100 하지 않습니다.**
- 추가 질문이 없으면(`followup: null`, 전부 met) 2차는 없습니다. 2차 점수는 포인트별로 1차보다 낮아지지 않습니다.
- LLM이 만든 글(개념 이름, 레슨, 피드백, 추가 질문, 답변)은 화면에 `textContent`로 넣습니다([ai/README.md](../ai/README.md#프론트-화면--ai-출력-대응)).

프론트 `mock.js`(옛 `models.py` 이름)와의 대응은 [ai/README.md "프론트 화면 ↔ AI 출력 대응"](../ai/README.md#프론트-화면--ai-출력-대응)에 있습니다. 예: `concept_id`→`id`, `title`→`name`, `explain_task.prompt`→`GET …/concepts/{cid}`의 `task`, `score` 0~1→0~100.

## 동작 방식

**job 처리** (`pipeline.py`): `POST /api/jobs` → `jobs`·`sources` 저장 → 큐 → 워커가 `otp_ai.run_job` 실행. 콜백마다 저장합니다.

| 콜백 | 저장 |
|---|---|
| `on_stage(job)` | `jobs.status`·`stage`·`stage_times`. ingest가 끝나면 `sources.source`(정규화된 원문). 실패면 `error_code`, `error_message` |
| `on_concepts(job)` | `concepts`(개념 목록, 트랜잭션 한 번), 번들 행(`pending`), `jobs`의 제목·실제 범위·TODO 위치·안내 |
| `on_bundle(job, b)` | `bundles` (`ok`가 되는 즉시 화면에 공개) |
| `on_attempt(job, rec)` | `attempt_log` |
| `LLM(log_hook=…)` | `llm_calls` (호출마다) |

- **직렬 처리**: 큐와 워커가 하나, LLM 잠금(채점 > 생성 우선순위)도 프로세스 안에 있습니다. 그래서 uvicorn 워커 1개, Cloud Run 인스턴스 최대 1개로 둡니다.
- **재시작 복구**: 앱이 뜨면 `ready`/`failed`가 아닌 job을 다시 큐에 넣습니다. 저장된 원문·개념 목록·끝난 번들을 `run_job`에 넘겨서 남은 번들만 만듭니다(개념 목록은 고정).
- **배포 중 겹침**: 새 리비전이 뜰 때 옛 인스턴스가 잠깐 같이 살아 있습니다. 워커는 PostgreSQL advisory lock(`db.WORKER_LOCK`)을 잡은 인스턴스에서만 돌고, 새 인스턴스는 옛 인스턴스가 꺼져 잠금이 풀린 뒤에 복구를 시작합니다. 그동안 API는 정상 응답하고, 새 업로드는 `queued`로 기다립니다.
- **스키마**: 앱이 뜰 때 `CREATE TABLE IF NOT EXISTS`로 만듭니다. 기존 DB에 열을 추가할 때는 `db.py`의 `MIGRATIONS`에 `ALTER TABLE … ADD COLUMN IF NOT EXISTS …`를 넣습니다.

## 목업에서 바뀐 점

| 목업 | 여기 |
|---|---|
| SQLite (aiosqlite), `?` 자리표시자, JSON은 TEXT | PostgreSQL (asyncpg), `$1`, AI 출력은 JSONB |
| `INTEGER PRIMARY KEY AUTOINCREMENT`, `lastrowid` | `BIGINT GENERATED ALWAYS AS IDENTITY`, `RETURNING id` |
| `IFNULL(session_id,'')=IFNULL(?,'')` | `session_id IS NOT DISTINCT FROM $3` |
| `pipeline.py`가 추출·번들 생성 함수를 직접 부름 | `otp_ai.run_job` + 콜백 저장 |
| `llm.py`가 `llm_calls`에 직접 기록 | `LLM(log_hook=save_llm_call)` |
| 개념을 열 여러 개로 저장 | `concepts.data`에 `Concept` 그대로 (`order` 포함) |
| `chunks` 테이블 | `sources.source`(Source 전체)에 포함 |
| job 삭제 시 테이블별로 DELETE, LLM 기록은 남음 | 외래 키 `ON DELETE CASCADE`, LLM 기록(원문 포함)도 삭제 |
| 피드백 문장 없음 | `make_feedback` 결과를 `feedback`으로 저장·응답 |
| `OTP_DEBUG_API` 기본 `1` | 기본 `0`. 내부 오류(traceback)는 디버그일 때만 응답에 노출 |
| 프론트 `/static` + `/` | `frontend/`를 `/`에 그대로 서빙 (상대 경로 `css/…`, `js/…`) |
| 워커는 인스턴스마다 | advisory lock으로 하나만 |
