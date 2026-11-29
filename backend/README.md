# 백엔드 (`backend/`)

FastAPI 앱 하나가 API, 백그라운드 job 워커, 프론트 정적 파일을 모두 맡습니다. AI 기능은 `ai/`의 `otp_ai` 패키지를 import해서 쓰고, 데이터는 PostgreSQL(배포: Cloud SQL)에 저장합니다.

- **AI ↔ 백엔드 규약은 [`schemas/ai_backend.py`](../schemas/ai_backend.py)가 기준**입니다. 백엔드는 AI 출력(개념, 레슨, 루브릭, 채점 결과 등)을 고치지 않고 JSONB 열에 그대로 저장하고, API로도 그 모양 그대로 돌려줍니다. 백엔드가 붙이는 값(번들 상태, 시도 번호 등)은 그 옆에 필드를 추가하는 식으로만 붙입니다.
- 테스트(`tests/test_api.py`)가 API 응답을 규약 모델로 검증합니다.
- 목업(`BDUCKYEE/OTP_mockup`)의 `main.py`, `pipeline.py`, `db.py`, `config.py`를 옮긴 것입니다. 바뀐 점은 맨 아래 [목업에서 바뀐 점](#목업에서-바뀐-점)에 정리했습니다.

## 구조

```
backend/
├── app/
│   ├── main.py       API (엔드포인트 목록은 아래), 프론트 정적 파일
│   ├── auth.py       아이디·비밀번호 로그인, 세션 쿠키, 로그인 필수 의존성(current_user), 한도
│   ├── pipeline.py   job 워커: otp_ai.run_job을 돌리고 콜백마다 DB에 저장, 재시작 복구
│   ├── progress.py   출석 · 스트릭 · 정지권 · 개념 보상 · 하루 상한 · 완주 보너스 · 뱃지 (아래 "보상")
│   ├── reward.py     보상 공식 (순수 함수, 프론트 js/reward.js와 같은 식 · 같은 값)
│   ├── shop.py       상점: 상품 목록 · 구매 · 액세서리 착용 · 프로필 이미지
│   ├── db.py         PostgreSQL 스키마(테이블 17개)와 접근 함수 (asyncpg)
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
OTP_DATABASE_URL=postgresql://otp:otp@localhost:5432/otp OTP_LLM_PROVIDER=fake OTP_DEBUG_API=1 OTP_COOKIE_SECURE=0 \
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
| `OTP_SESSION_DAYS` | `7` | 로그인 유지 기간(일) |
| `OTP_COOKIE_SECURE` | `1` | 세션 쿠키를 HTTPS에서만 보냄. 로컬 http 개발은 `0` |
| `OTP_MAX_JOBS_PER_DAY` | `20` | 사용자당 24시간 업로드 수 (넘으면 429 `E_QUOTA`) |
| `OTP_MAX_SIGNUPS_PER_HOUR` | `30` | 서버 전체 시간당 가입 수 (넘으면 429) |
| `OTP_BASIC_AUTH` | 없음 | `user:pass`면 앱 전체에 HTTP Basic. 로그인이 생겨서 배포에서는 쓰지 않음 |
| `OTP_DEBUG_API` | `0` | `1`이면 `/api/debug/*`, 내부 오류 상세, 상태 확인의 설정값을 연다. 공개 배포에서는 `0` |
| `OTP_FRONTEND_DIR` | `<레포>/frontend` | 정적 파일 폴더 |
| `OTP_LLM_*` 등 | | AI 설정. [ai/README.md "설정"](../ai/README.md#설정) |

## API

모든 응답은 JSON, 오류는 `{"error": {"code", "message"}}`입니다. **`/api/health`와 `/api/auth/signup·login·logout`을 뺀 모든 API는 로그인이 필요**합니다(세션 쿠키가 없거나 만료면 401 `E_AUTH_REQUIRED`). 과제는 올린 사람만 볼 수 있고, 남의 과제는 404입니다. 자세한 내용은 아래 "로그인".

| 메서드 · 경로 | 용도 | 응답 (AI 규약 모델) |
|---|---|---|
| `POST /api/auth/signup` `{username, password, pet_id?}` | 가입 + 바로 로그인(쿠키) | 201 `{user_id, username, pet_id, pet_enabled}` |
| `POST /api/auth/login` `{username, password}` | 로그인(쿠키) | `{user_id, username, pet_id, pet_enabled}` |
| `POST /api/auth/logout` | 로그아웃 (세션 삭제, 쿠키 지움) | `{ok}` |
| `GET /api/auth/me` | 지금 로그인한 사용자 | `{user_id, username, pet_id, pet_enabled}` |
| `PATCH /api/auth/me` `{pet_id}` | 학습 메이트(펫) 고르기·바꾸기 | 같음 |
| `POST /api/events` `{type, job_id?, concept_id?, payload?}` | 화면 이벤트 기록 | `{ok}` |
| `GET /api/health` | 상태 (DB, LLM, 워커, 큐). 로그인 불필요, 설정값은 디버그일 때만 | |
| `POST /api/jobs` (multipart) `file` 또는 `code`(+`filename`), `goal`, `scope`, `instructions` | 업로드 → 백그라운드 생성 시작 (202). 하루 한도를 넘으면 429 `E_QUOTA` | `{job_id}` |
| `GET /api/jobs` | 내 과제 목록 | |
| `GET /api/jobs/{id}` | 대기·개념 목록 화면. 개념은 준비되는 대로 `status: ok` | `concepts[]` = `Concept` + `status`·`attempts`·`ready_at`, `error` = `{code: ErrorCode, message}`, `progress.stages[]` |
| `GET /api/jobs/{id}/source` | 원문 뷰어 | `Source`의 `filename`, `kind`, `lines`, `cells` |
| `POST /api/jobs/{id}/retry` | 실패한 job·번들 다시 생성 (보여 준 번들은 그대로) | |
| `DELETE /api/jobs/{id}` | 과제와 관련 기록(LLM 호출 기록 포함) 삭제 | |
| `GET /api/jobs/{id}/concepts/{cid}` | 학습 화면. **루브릭 포인트는 채점 전 숨김** | `concept`: `Concept`, `lesson`: `Lesson`, `task`: `Rubric.task`, `n_points`, `n_hints`, `hint_levels`, `hints_used`, `issued_hints`, `needs`/`used_by`, `last_attempt`, `last_check` |
| `POST …/{cid}/hint` | 다음 힌트 (1회당 −10점) | `{hint, hints_used}` |
| `POST …/{cid}/ask` `{text}` | 레슨 근거 질문 (채점 안 함) | `{answer}` (마크다운) |
| `POST …/{cid}/explain` `{text}` | 1차 설명 채점 → 추가 질문 | 아래 "설명 시도" |
| `POST …/{cid}/followup` `{text}` | 추가 질문 답 → 2차 채점 | 아래 "설명 시도" |
| `POST …/{cid}/check` `{text}` | 구현 점검 (solve) | `ImplCheck` |
| `POST …/{cid}/submit` `{text}` | 자유 제출 피드백 | `{feedback}` |
| `GET /api/jobs/{id}/results` | 결과 화면: 개념별 최근 시도 점수, 빠진 포인트, 복습 목록, 약점 | |
| `GET /api/progress?days=105` | 포인트 · 정지권 · 스트릭 · 잔디 · 뱃지 · 친밀도 · 가진 상품 · 오늘 받은 수 | 아래 "보상" |
| `GET /api/shop` | 상점: 상품마다 가격 · 가진 수 · 착용 · 살 수 있는지(`can_buy`, `reason`) | 아래 "상점" |
| `POST /api/shop/buy` `{item_id}` | 구매 | 상점 상태 (`GET /api/shop`과 같은 모양) |
| `POST /api/shop/equip` `{item_id, on}` | 액세서리 착용 · 벗기 (같은 메이트 · 같은 자리는 바꿔 입음) | 같음 |
| `POST /api/shop/avatar` `{item_id \| null}` | 프로필 이미지 사용 (`null` = 기본) | 같음 |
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
  "misconceptions": [],
  "reward": { … }
}
```

`reward`는 아래 "보상"의 지급 결과입니다(처리에 실패하면 `null`, 채점 결과는 그대로).

- `points[]`는 `PointGrade`(`id`, `result`, `reason`)에 루브릭 포인트의 `text`, `lines`, `category`를 붙인 것입니다(채점 후에는 공개).
- `score`는 0~100(`compute_score`, 힌트 감점 포함), `passed`는 학습 목표별 기준(50/65/80) 이상인지입니다. **0~1이 아니므로 화면에서 ×100 하지 않습니다.**
- 추가 질문이 없으면(`followup: null`, 전부 met) 2차는 없습니다. 2차 점수는 포인트별로 1차보다 낮아지지 않습니다.
- LLM이 만든 글(개념 이름, 레슨, 피드백, 추가 질문, 답변)은 화면에 `textContent`로 넣습니다([ai/README.md](../ai/README.md#프론트-화면--ai-출력-대응)).

**보상** (`progress.py`, 공식은 `reward.py`): 프론트 `js/progress.js` · `js/badges.js`의 규칙을 서버로 옮긴 것입니다.

- 출석: `explain` · `followup`을 제출하면 그날(한국 시간)이 출석입니다(통과 여부와 무관).
- 개념 보상: 통과한 개념마다 한 번. 하루 30개를 넘으면 0점으로 기록됩니다(`capped: true`). 과제의 모든 개념(실패한 번들 제외)을 통과하면 완주 보너스가 한 번 붙습니다.
- 스트릭: 오늘(아직이면 어제)부터 이어진 출석 일수. 정지권으로 메운 날은 이어 주되 세지 않습니다. 정지권은 `GET /api/progress`나 설명 제출 때 마지막 출석일 ~ 어제의 빈 날에 자동으로 씁니다.
- 친밀도: 학습 메이트를 켠 사용자(`pet_id`가 `pet1~4`)가 개념을 처음 통과하면 +3(0에서 시작). 부스터가 남아 있으면 1회 쓰고 +6. 펫 없이 쓰면 오르지도 부스터를 쓰지도 않습니다.
- 뱃지(한 번 받으면 영구, 이름 · 그림은 프론트 `js/badges.js` · `js/badge-art-extra.js`):
  - 연속 학습: 최장 · 현재 연속이 1 · 3 · 30 · 100 · 183 · 365일 (`newbie` · `three` · `month` · `d100` · `half` · `year`)
  - 번들 해결: 처음 통과한 개념 수가 10 · 50 · 100 · 250 · 500 · 1000 (`brain_wake` · `brain_walk` · `brain_run` · `brain_spark` · `brain_fresh` · `brain_goat`). 하루 상한으로 0점이었던 개념도 셈
  - 복귀: 마지막 출석 뒤 3일 이상 쉬었다가(정지권으로 메운 날 제외) 그날 처음 제출하면 `sunbath`(일광욕)
  - 상점: `shop_oti` · `shop_oti_crossed`(각 5,000P) · `shop_bokchi`(8,000P)를 사면
- 한 사용자의 지급은 `user_progress` 행을 잠근 트랜잭션에서만 해서, 요청이 동시에 와도 개념당 한 번 · 하루 상한이 지켜집니다.

```json
// explain · followup 응답의 "reward"
{"balance": 1869, "streak_days": 3,
 "bundle": {"points": 623, "capped": false, "factors": {"base": 500, "goal": 1.2, "kind": 1.0, "streak": 1.038, "attempt": 1.0}},
 "completion": {"points": 750},                      // 이번에 완주했을 때만, 아니면 null
 "job_summary": {"bundles": 1875, "count": 3, "completion": 750},   // 완주했을 때만 (완주 축하 카드)
 "new_badges": ["three"],                            // 이번 제출로 새로 받은 뱃지
 "bond": {"from": 3, "to": 9, "boosted": true, "boosts_left": 2}}   // 처음 통과 + 펫을 켠 사용자일 때만, 아니면 null
// bundle: null = 통과하지 못했거나 이미 보상받은 개념

// GET /api/progress
{"balance": 1869, "freezes": 0, "freeze_max": 2, "boosts": 0, "bond": 9, "today": "2026-11-27",
 "avatar": "avatar_popo", "owned": ["cap", "avatar_popo"], "equipped": ["cap"],
 "streak": {"current": 3, "best": 5},
 "days": [{"day": "2026-11-25", "status": "active", "passed": 2}, {"day": "2026-11-26", "status": "frozen", "passed": 0}],
 "frozen_now": [],                                   // 이번 조회에서 정지권으로 메운 날
 "badges": [{"id": "newbie", "group": "streak", "days": 1, "earned_at": 1795700000.0}, …,
            {"id": "brain_wake", "group": "bundle", "need": 10, "earned_at": null}, …,
            {"id": "sunbath", "group": "return", "rest_days": 3, "earned_at": null},
            {"id": "shop_oti", "group": "shop", "earned_at": null}, …],   // 16개
 "bundles_solved": 7,                                // 처음 통과한 개념 수
 "today_counts": {"bundles": 2, "bundle_cap": 30, "reports": 0, "report_cap": 5}}
```

`days`는 최근 `days`일 중 기록이 있는 날만 옵니다(없는 날 = 쉼). 오류 신고 API는 아직 없습니다.

**상점** (`shop.py`): 상품 id · 가격은 프론트 `js/progress.js` `ITEMS`와 같고(`test_shop.py`가 비교), 서버 값이 기준입니다. 프론트는 이름 · 설명 · 그림만 두고 `price` · `can_buy` · `reason`은 응답을 씁니다.

| 상품 | 규칙 |
|---|---|
| `freeze` 정지권 1500P | 최대 2개 (`409 E_FREEZE_FULL`). 빈 날에 자동으로 씀 |
| `booster` 친밀도 부스터 1200P | 3회. 남아 있으면 못 삼 (`409 E_BOOST_LEFT`). 개념을 처음 통과할 때 1회씩 씀 |
| 액세서리 12종 (메이트마다 3개: 오티 `cap` · `santa_hat` · `sprout_beanie` / 실피 `pixel_shades` · `winter_earmuffs` · `flower_headband` / 포포 `ribbon` · `winter_scarf` · `bandage` / 복치 `propeller` · `reindeer_band` · `fish_pin`) | 한 번만 (`409 E_OWNED`). 그 메이트에게만 보이고, 메이트 · 자리(head/face/neck)마다 하나 착용 |
| `avatar_oti` · `avatar_silpi` · `avatar_popo` · `avatar_bokchi` 프로필 이미지 | 한 번만 |
| `shop_oti` · `shop_oti_crossed` 5000P · `shop_bokchi` 8000P 뱃지 | 한 번만. 사면 `user_badges`에도 기록 (뱃지 모음) |

그 밖의 오류: `400 E_BAD_ITEM`(없는 상품 · 맞지 않는 종류, `field: "item_id"`), `409 E_NOT_ENOUGH_POINTS`("포인트가 NP 모자라요."), `409 E_NOT_OWNED`(안 가진 것을 착용 · 사용). 구매는 `user_progress` 행을 잠그고 처리해서 여러 번 눌러도 한 번만 빠집니다.

프론트 `mock.js`(옛 `models.py` 이름)와의 대응은 [ai/README.md "프론트 화면 ↔ AI 출력 대응"](../ai/README.md#프론트-화면--ai-출력-대응)에 있습니다. 예: `concept_id`→`id`, `title`→`name`, `explain_task.prompt`→`GET …/concepts/{cid}`의 `task`, `score` 0~1→0~100.

## 로그인

아이디·비밀번호 + 세션 쿠키입니다 (`app/auth.py`). 시연용 서비스라 비밀번호 재설정·이메일 인증·탈퇴는 없습니다.

| 항목 | 방식 | 이유 |
|---|---|---|
| 비밀번호 | `hashlib.scrypt`(N=2^14, r=8)로 해시만 저장, 비교는 `hmac.compare_digest` | 평문·단순 해시는 DB가 새면 그대로 풀림. scrypt는 메모리를 많이 써서 GPU 대입이 비쌈. 표준 라이브러리라 의존성 없음 |
| 해시 계산 | `asyncio.to_thread` | 수십 ms의 CPU 작업이 이벤트 루프(다른 요청·워커)를 막지 않게 |
| 세션 | 랜덤 토큰(32바이트)을 쿠키로, DB(`auth_sessions`)에는 SHA-256만 | DB가 새도 세션을 훔칠 수 없음 |
| 쿠키 | `HttpOnly; Secure; SameSite=Lax; Max-Age=7일` | JS가 못 읽음(XSS로 탈취 어려움), HTTPS만, 다른 사이트에서 온 POST·DELETE에는 안 붙음(CSRF) |
| 로그인 필수 | 경로 함수의 `user: dict = Depends(current_user)` | 빠뜨리면 `test_every_api_requires_login`이 잡음 |
| 주인 확인 | `_job_or_404(job_id, user)` = `WHERE id=$1 AND user_id=$2` | 남의 과제는 403이 아니라 404 (있는지조차 모르게) |
| 아이디 | 소문자로 저장, 영문 소문자·숫자·`_ . -` 3~32자. 없는 아이디도 해시를 한 번 계산 | 대소문자 중복 방지. 응답 시간으로 아이디 존재를 알 수 없게 |

**누구나 가입할 수 있어서 둔 한도** (LLM 비용 방어, 인스턴스가 1개라 메모리 카운터):

| 한도 | 기본값 | 넘으면 |
|---|---|---|
| 사용자당 24시간 업로드 | 20개 (`OTP_MAX_JOBS_PER_DAY`) | 429 `E_QUOTA` |
| 서버 전체 시간당 가입 | 30명 (`OTP_MAX_SIGNUPS_PER_HOUR`) | 429 `E_RATE_LIMIT` |
| 같은 아이디 로그인 실패 | 15분에 10번 | 429 `E_RATE_LIMIT` (15분 뒤 풀림) |

OpenAI·Anthropic 콘솔의 월 사용 한도도 같이 걸어 두세요. 업로드 한도는 과제 수만 막고, 과제 하나 안의 설명·질문 횟수는 막지 않습니다.

**DB 변경** (앱이 뜰 때 자동, `db.MIGRATIONS`): `users`, `auth_sessions` 테이블 추가, `jobs`·`explain_attempts`·`hints`·`impl_checks`·`events`에 `user_id`. 예전 `sessions` 테이블과 `session_id` 열은 남겨 두고 쓰지 않습니다(마이그레이션이 데이터를 지우지 않게). 로그인 전에 만든 과제는 `user_id`가 비어 있어 아무에게도 보이지 않습니다. 정리하려면 직접:

```sql
DELETE FROM jobs WHERE user_id IS NULL;   -- 원문·개념·번들·시도는 CASCADE로 같이 지워짐
DELETE FROM llm_calls WHERE job_id NOT IN (SELECT id FROM jobs);
DROP TABLE IF EXISTS sessions;
```

**프론트가 바꿀 것:** `/api/sessions`가 없어졌습니다. 로그인·가입 화면을 만들고, 앱을 열 때 `GET /api/auth/me`가 401이면 로그인 화면으로 보냅니다. 요청에는 쿠키가 자동으로 붙으므로 `api.js`의 요청 코드는 그대로 두고 `session_id`만 빼면 됩니다(남겨 보내도 무시). 학습 메이트(펫)는 `me.pet_id`로 판단합니다: `null` = 아직 안 고름(선택 화면), `pet1`·`pet2`·`pet3` = 고른 캐릭터, `none` = 펫 없이. 고르기·바꾸기는 `PATCH /api/auth/me {pet_id}`(없는 값은 400 `E_BAD_PET`). 이름·그림·성격은 프론트에 두고 백엔드는 ID만 저장합니다. `pet_enabled`는 `pet_id`가 `pet1~3`이면 `true`인 편의 값입니다(예전 서버 무작위 A/B는 없앰). 새 캐릭터는 `auth.PET_IDS`에 `pet4`처럼 뒤에 추가하고, 쓰던 ID를 다른 캐릭터에 다시 쓰지 않습니다. **이 백엔드를 배포하기 전에 프론트 변경이 같이 들어가야 화면이 동작합니다.**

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

목업(`BDUCKYEE/OTP_mockup`)의 `backend/app/{main,pipeline,db,config}.py`를 옮긴 것입니다. API 흐름은 그대로이고, 아래 네 가지 이유로 바뀌었습니다.

### 1. PostgreSQL 전환 (`db.py`)

| 목업 (SQLite, aiosqlite) | 여기 (PostgreSQL, asyncpg) | 이유 |
|---|---|---|
| 연결 1개 | 연결 풀 (`OTP_DB_POOL_MAX`, 기본 5) | asyncpg 연결 하나는 동시에 쿼리 하나만 처리. 워커와 API가 같이 씀 |
| `?` 자리표시자 | `$1, $2, …` | PostgreSQL 문법 |
| JSON을 TEXT에 넣고 `dumps`/`loads` | JSONB + 연결별 코덱 | dict/list를 그대로 넣고 꺼냄 |
| `AUTOINCREMENT`, `lastrowid` | `GENERATED ALWAYS AS IDENTITY`, `RETURNING id` | asyncpg에는 `lastrowid`가 없음 |
| 0/1 정수 | `BOOLEAN` (`pet_enabled`, `exposed`, `passed`) | |
| `REAL` 시각 | `DOUBLE PRECISION` (유닉스 초) | PostgreSQL `REAL`은 4바이트라 유닉스 초가 약 2분(128초) 단위로 뭉개짐 |
| `IFNULL(x,'')=IFNULL(?,'')` | `x IS NOT DISTINCT FROM $n` | NULL끼리 같다고 보는 표준 비교 |
| `PRAGMA` (WAL, `table_info`로 열 추가) | 삭제. 열 변경은 `MIGRATIONS`에 `ALTER … IF NOT EXISTS` | |
| 스키마 생성에 잠금 없음 | `pg_advisory_xact_lock` 안에서 생성 | 배포 중 두 인스턴스가 동시에 만드는 것 방지 |
| (없음) | 문자열의 NUL(`\x00`) 제거 | PostgreSQL TEXT/JSONB는 NUL을 거부 → LLM 출력에 섞이면 INSERT 실패 |
| `mark_stage`: 읽고 고쳐서 다시 씀 | SQL 한 문장 (`stage_times || jsonb_build_object(…)`) | 읽기·쓰기 사이에 끼어들 틈 없음 |

테이블 구조:

| 테이블 | 변경 |
|---|---|
| `chunks` | 삭제. `sources.source`에 `Source` 전체(줄·셀·청크·meta)를 JSONB로 저장 |
| `sources` | `pasted` 열 추가 (목업은 meta 안) |
| `concepts` | 열 8개 → `data` JSONB 하나. `Concept`를 규약 모양 그대로 (`order` 포함) |
| `jobs` | `rule_added`, `notes`, `finished_at` 추가. `todo_sites`, `settings`, `stage_times`는 JSONB |
| `explain_attempts` | `feedback`, `misconceptions`, `absorbed` 추가 |
| `impl_checks` | `syntax` 열 삭제 (`result` 안에 있음) |
| 전체 | job을 가리키는 테이블에 `ON DELETE CASCADE`, 조회용 인덱스 추가 |

### 2. AI 모듈 분리 (`otp_ai`)에 맞춤

| 목업 | 여기 |
|---|---|
| `pipeline.process()`가 `ingest`·`extract_concepts`·`generate_bundle`을 직접 부르고 단계마다 저장 | `otp_ai.run_job` 한 번 + 콜백 저장 (`on_stage`, `on_concepts`, `on_bundle`, `on_attempt`). 단계 진행 로직은 `ai/otp_ai/runner.py` |
| 재시작 복구: DB를 보고 끝난 단계 건너뜀 | 저장한 `source`·`concepts`·`done`(끝난 번들)을 `run_job`에 넘김 |
| `llm.py`가 `llm_calls`에 직접 기록 | `LLM(log_hook=save_llm_call)` |
| `config.py`에 LLM·백엔드 설정이 섞임, strata 설정 파일에서 API 키를 읽음 | AI 설정은 `otp_ai.settings`, 여기는 DB·인증·디버그·프론트 경로만. 키는 환경 변수로만 |
| 개념 추출 안내를 `attempt_log`에 `verdict='extract_note'`로 저장 | `jobs.notes` (`JobResult.notes`) |
| 예상 못 한 오류의 traceback을 `attempt_log`에 저장 | `run_job`이 채운 `jobs.error_message` |
| (해당 없음) | 제목은 `extracting` 단계에서 파일명, `on_concepts`에서 LLM 제목. `run_job`이 재시작 때 제목을 파일명으로 되돌리는 것을 DB에 덮어쓰지 않음 |

### 3. 목업의 버그·위험한 동작 수정

| 목업 | 문제 | 여기 |
|---|---|---|
| 개념을 한 줄씩 INSERT (트랜잭션 없음) | 중간에 죽으면 개념 목록이 반만 남고, 재시작 복구가 "개념이 있으면 추출 생략"이라 반쪽 목록으로 진행 | 개념·번들 행을 트랜잭션 한 번으로 저장 |
| job 생성 시 `jobs`, `sources`를 따로 INSERT | 사이에 실패하면 원문 없는 job | 트랜잭션 |
| job 삭제가 테이블 5개만 지우고, 없는 job에도 `ok` | `attempt_log`(LLM 원문), 설명·힌트·점검 기록, `llm_calls`(사용자 코드 포함)가 남음 | cascade + `llm_calls` 삭제, 없으면 404 |
| 이벤트 payload JSON 문자열을 `[:5000]`으로 자름 | 깨진 JSON 저장 | 넘으면 400 `E_TOO_LARGE` |
| 처리 중인 job도 `retry` 허용 | 처리 중 상태를 `queued`로 덮어씀 | 처리 중이면 409 `E_BUSY` |
| Basic Auth를 `compare_digest(str, str)`로 비교 | 헤더에 ASCII 아닌 글자가 오면 `TypeError` → 500 | bytes로 비교 |
| LLM·채점 오류 응답에 `str(e)` | LLM 서버 주소·응답 원문 노출 가능 | 고정 안내 문구 (상세는 로그·`llm_calls`) |
| `E_INTERNAL` 메시지(traceback)를 그대로 응답 | 내부 경로·코드 노출 | `OTP_DEBUG_API=1`일 때만 |
| `OTP_DEBUG_API` 기본 `1` | 설정을 빠뜨리면 디버그 API와 전체 job 목록이 공개 | 기본 `0` |
| `ask` 질문이 길면 조용히 자름 | 사용자는 잘린 걸 모름 | 400 `E_TOO_LARGE` |
| `pet`에 잘못된 값이 와도 `forced`로 기록 | 펫 A/B 분석 데이터 오염 | `on`/`off`일 때만 `forced` |
| 대기 순번: 큐에 있으면 항상 1 | 실제 순번이 아님 | 큐 순서대로 |

### 4. 추가

- **워커 잠금**: PostgreSQL advisory lock(`WORKER_LOCK`)을 잡은 인스턴스에서만 워커가 돈다. 배포 중 옛·새 인스턴스가 같은 job을 동시에 처리하는 것을 막고, 재시작 복구도 잠금을 잡은 뒤에 한다. (목업은 SQLite 파일이 인스턴스마다 따로라 이 문제가 없었음)
- **피드백 문장**: `make_feedback` 결과를 저장·응답 (`feedback`)
- **`/api/health`**: DB 확인, 워커 상태(`waiting_lock`/`running`), 설정을 AI·백엔드로 나눠 표시
- **응답 필드**: `GET /api/jobs/{id}`에 `notes`, `finished_at`, `processing`, 개념별 `ready_at` / 결과에 `order`, `feedback`, `n_passed` / 설명 시도에 `attempt_id`, `feedback`, `misconceptions`
- **디버그**: `/api/debug/jobs/{id}/error` (숨긴 내부 오류 원문)
- **테스트**: 목업 API 테스트 5개를 옮기고, 재시작 복구·재시도·삭제·워커 잠금·프론트 서빙·규약 모델 검증을 추가 (ingest·검증 단위 테스트는 `ai/tests`로 감)
- **실행 환경**: Dockerfile(`ai/`를 패키지로 설치, SQLite용 `/app/data` 제거), `docker-compose.yml`, CI 백엔드·Docker 잡, Deploy의 Cloud SQL 연결, `infra/terraform/cloudsql.tf`

### 옮기지 않은 것

| 목업 | 이유 |
|---|---|
| `frontend/` (업로드~결과 전체 화면) | 팀 프론트가 따로 있음. 팀 `frontend/`를 `/`에 서빙 (목업은 `/static` + `/`) |
| `scripts/` (로컬 LLM 실행, 공개 터널) | Cloud Run 배포로 대체. 로컬 LLM 터널은 AI 파트와 정할 일 |
| `eval/` | `ai/eval`로 감 |

### 목업 프론트 기준으로 달라진 응답

| 목업 | 여기 |
|---|---|
| 개념의 `lines` (`ranges` 별칭) | 삭제. `ranges` 사용 |
| 설명 시도의 `misconceptions_hit`, `absorbed` | `misconceptions`. `absorbed`는 응답에서 뺌 (디버깅용) |
| `round: 0` (시도 없음) | 없음. 시도가 없으면 `last_attempt: null` |
| 정적 파일 `/static/…` | `/css/…`, `/js/…` (팀 프론트의 상대 경로) |
| 긴 질문을 잘라서 처리 | 400 `E_TOO_LARGE` |
