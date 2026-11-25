"""PostgreSQL 스키마와 접근 함수 (asyncpg).

- AI 출력(개념, 레슨, 루브릭, 채점 결과 등)은 schemas/ai_backend.py 모양 그대로 JSONB 열에 저장한다.
  열로 꺼낸 것은 조회 조건(상태, 순서, id)뿐이다.
- 시각은 AI 규약과 같이 유닉스 초(DOUBLE PRECISION)로 저장한다.
- 스키마는 앱이 뜰 때 CREATE ... IF NOT EXISTS로 만든다. 동시에 두 인스턴스가 떠도 advisory lock으로 한 번에 하나만 실행.
  열을 바꾸면 MIGRATIONS에 ALTER 문을 추가한다(기존 DB에 그대로 적용됨).
"""
from __future__ import annotations

import json
import time
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

import asyncpg

# pg_advisory_lock 키 (아무 정수, 앱 안에서만 겹치지 않으면 됨)
SCHEMA_LOCK = 7_210_001
WORKER_LOCK = 7_210_002

SCHEMA = """
-- 사용자 (아이디·비밀번호 로그인, auth.py). 비밀번호는 scrypt 해시만 저장
CREATE TABLE IF NOT EXISTS users (
  id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  username      TEXT NOT NULL UNIQUE,            -- 소문자로 저장
  password_hash TEXT NOT NULL,                   -- scrypt$n$r$p$salt$hash
  pet_id        TEXT,                            -- 고른 학습 메이트 pet1|pet2|pet3|pet4|none, NULL = 아직 안 고름 (auth.PET_IDS)
  created_at    DOUBLE PRECISION NOT NULL,
  last_login_at DOUBLE PRECISION
);

-- 로그인 세션. 쿠키에는 랜덤 토큰을, DB에는 그 SHA-256만 둔다 (DB가 새도 세션을 훔칠 수 없게)
CREATE TABLE IF NOT EXISTS auth_sessions (
  token_hash TEXT PRIMARY KEY,
  user_id    BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
  created_at DOUBLE PRECISION NOT NULL,
  expires_at DOUBLE PRECISION NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_auth_user ON auth_sessions (user_id);

-- 업로드 1건 = job 1개. AI 규약 JobResult의 상태·제목·오류 + 백엔드 전용 값(goal, scope, 단계 시각)
CREATE TABLE IF NOT EXISTS jobs (
  id              TEXT PRIMARY KEY,
  user_id         BIGINT REFERENCES users (id) ON DELETE CASCADE,   -- 주인. 로그인 전에 만든 옛 job은 NULL(아무도 못 봄)
  title           TEXT,
  status          TEXT NOT NULL,                 -- JobStatus
  stage           TEXT,                          -- 마지막으로 들어간 단계 (failed일 때 어디서 멈췄는지)
  error_code      TEXT,                          -- ErrorCode
  error_message   TEXT,
  goal            TEXT NOT NULL,                 -- Goal
  scope           TEXT NOT NULL DEFAULT 'full',  -- 요청한 Scope
  scope_effective TEXT,                          -- ExtractResult.scope (실제로 적용된 범위)
  scope_note      TEXT,                          -- ExtractResult.note
  todo_sites      JSONB NOT NULL DEFAULT '[]',   -- ExtractResult.todo_sites
  rule_added      INTEGER NOT NULL DEFAULT 0,    -- ExtractResult.rule_added
  notes           JSONB NOT NULL DEFAULT '[]',   -- JobResult.notes
  instructions    TEXT,
  settings        JSONB,                         -- 생성 당시 AI 설정 스냅샷 (실험 추적용)
  stage_times     JSONB NOT NULL DEFAULT '{}',   -- {단계: 시작 시각}
  created_at      DOUBLE PRECISION NOT NULL,
  updated_at      DOUBLE PRECISION NOT NULL,
  finished_at     DOUBLE PRECISION
);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs (status);

-- 업로드 원본과 정규화된 원문. source는 ai_backend.Source 모양 (ingest 전에는 NULL)
CREATE TABLE IF NOT EXISTS sources (
  job_id   TEXT PRIMARY KEY REFERENCES jobs (id) ON DELETE CASCADE,
  filename TEXT,
  pasted   BOOLEAN NOT NULL DEFAULT FALSE,
  raw      BYTEA NOT NULL,
  source   JSONB
);

-- 개념 목록. data는 ai_backend.Concept 모양
CREATE TABLE IF NOT EXISTS concepts (
  job_id TEXT NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
  id     TEXT NOT NULL,
  ord    INTEGER NOT NULL,
  data   JSONB NOT NULL,
  PRIMARY KEY (job_id, id)
);

-- 개념별 번들. ai_backend.BundleState의 필드 + 화면 공개 여부
CREATE TABLE IF NOT EXISTS bundles (
  job_id      TEXT NOT NULL,
  concept_id  TEXT NOT NULL,
  status      TEXT NOT NULL,                     -- BundleStatus
  lesson      JSONB,                             -- Lesson (ok일 때)
  rubric      JSONB,                             -- Rubric (ok일 때)
  hints       JSONB NOT NULL DEFAULT '[]',
  attempts    INTEGER NOT NULL DEFAULT 0,
  fail_reason JSONB,
  ready_at    DOUBLE PRECISION,
  exposed     BOOLEAN NOT NULL DEFAULT FALSE,    -- 사용자에게 한 번이라도 보여 줬는지 (보여 준 번들은 재생성하지 않음)
  updated_at  DOUBLE PRECISION,
  PRIMARY KEY (job_id, concept_id),
  FOREIGN KEY (job_id, concept_id) REFERENCES concepts (job_id, id) ON DELETE CASCADE
);

-- 번들 생성 시도 기록 (ai_backend.AttemptRecord). 디버깅·평가용
CREATE TABLE IF NOT EXISTS attempt_log (
  id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  job_id     TEXT NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
  concept_id TEXT,
  attempt    INTEGER,
  verdict    TEXT,
  reasons    JSONB,
  absorbed   JSONB,
  raw        TEXT,
  created_at DOUBLE PRECISION NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_attempt_job ON attempt_log (job_id);

-- 설명 시도: 1차 설명 → (추가 질문 → 2차 답변). round1/round2는 PointGrade 목록
CREATE TABLE IF NOT EXISTS explain_attempts (
  id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  job_id         TEXT NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
  concept_id     TEXT NOT NULL,
  user_id        BIGINT REFERENCES users (id) ON DELETE CASCADE,
  try_no         INTEGER NOT NULL,
  round1_text    TEXT NOT NULL,
  round1         JSONB NOT NULL,
  followup       JSONB,                          -- {point_id, question} 또는 NULL(전부 met)
  round2_text    TEXT,
  round2         JSONB,                          -- merge_rounds 결과
  hints_used     INTEGER NOT NULL DEFAULT 0,
  score          DOUBLE PRECISION NOT NULL,      -- 0~100 (compute_score)
  passed         BOOLEAN NOT NULL,
  feedback       TEXT,                           -- make_feedback
  misconceptions JSONB NOT NULL DEFAULT '[]',
  absorbed       JSONB NOT NULL DEFAULT '[]',
  created_at     DOUBLE PRECISION NOT NULL,
  updated_at     DOUBLE PRECISION NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_explain_jc ON explain_attempts (job_id, concept_id, id DESC);

CREATE TABLE IF NOT EXISTS hints (
  id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  job_id     TEXT NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
  concept_id TEXT NOT NULL,
  user_id    BIGINT REFERENCES users (id) ON DELETE CASCADE,
  hint       TEXT NOT NULL,
  created_at DOUBLE PRECISION NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_hints_jc ON hints (job_id, concept_id);

-- 구현 점검 (ai_backend.ImplCheck)
CREATE TABLE IF NOT EXISTS impl_checks (
  id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  job_id     TEXT NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
  concept_id TEXT NOT NULL,
  user_id    BIGINT REFERENCES users (id) ON DELETE CASCADE,
  code       TEXT NOT NULL,
  result     JSONB NOT NULL,
  verdict    TEXT NOT NULL,
  created_at DOUBLE PRECISION NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_checks_jc ON impl_checks (job_id, concept_id, id DESC);

-- LLM 호출 기록 (ai_backend.LLMCallRecord). job 삭제 시 main.py가 같이 지운다 (원문이 들어 있음)
CREATE TABLE IF NOT EXISTS llm_calls (
  id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  purpose           TEXT NOT NULL,
  job_id            TEXT,
  concept_id        TEXT,
  attempt           INTEGER,
  model             TEXT,
  request           JSONB,
  output            TEXT,
  reasoning         TEXT,
  prompt_tokens     INTEGER,
  completion_tokens INTEGER,
  finish_reason     TEXT,
  latency_ms        INTEGER,
  error             TEXT,
  created_at        DOUBLE PRECISION NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_llm_job ON llm_calls (job_id);

-- 화면 이벤트 (펫 A/B 비교 등 분석용)
CREATE TABLE IF NOT EXISTS events (
  id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id    BIGINT REFERENCES users (id) ON DELETE CASCADE,
  job_id     TEXT,
  concept_id TEXT,
  type       TEXT NOT NULL,
  payload    JSONB NOT NULL DEFAULT '{}',
  created_at DOUBLE PRECISION NOT NULL
);
"""

# 이미 만들어진 DB에 적용할 변경. 순서대로, 여러 번 실행해도 안전하게 (IF NOT EXISTS 등)
MIGRATIONS: list[str] = [
    # 2026-11-24 로그인: 세션(session_id TEXT) → 사용자(user_id). 옛 session_id 열과 sessions 테이블은 남겨 두고 쓰지 않는다
    # (지우지 않는 이유: 마이그레이션이 데이터를 지우지 않게. 정리는 backend/README.md "로그인" 절의 SQL로 직접)
    *[f"ALTER TABLE {t} ADD COLUMN IF NOT EXISTS user_id BIGINT REFERENCES users (id) ON DELETE CASCADE"
      for t in ("jobs", "explain_attempts", "hints", "impl_checks", "events")],
    "CREATE INDEX IF NOT EXISTS idx_jobs_user ON jobs (user_id, created_at DESC)",
]

# 모든 테이블 (테스트가 지울 때 씀)
TABLES = ["events", "llm_calls", "impl_checks", "hints", "explain_attempts", "attempt_log",
          "bundles", "concepts", "sources", "jobs", "auth_sessions", "users", "sessions"]


def now() -> float:
    return time.time()


def _clean(v: Any) -> Any:
    """PostgreSQL TEXT/JSONB는 NUL 문자(\\x00)를 받지 않는다. LLM 출력·사용자 입력에서 지운다."""
    if isinstance(v, str):
        return v.replace("\x00", "") if "\x00" in v else v
    if isinstance(v, dict):
        return {_clean(k): _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    return v


def _json_encode(v: Any) -> str:
    return json.dumps(_clean(v), ensure_ascii=False)


async def _init_conn(conn: asyncpg.Connection) -> None:
    # JSONB 열에 파이썬 dict/list를 그대로 넣고 꺼낸다
    await conn.set_type_codec("jsonb", encoder=_json_encode, decoder=json.loads, schema="pg_catalog")


def _args(args: tuple) -> tuple:
    return tuple(_clean(a) if isinstance(a, str) else a for a in args)


class DB:
    def __init__(self, dsn: str, max_size: int = 5):
        if not dsn:
            raise RuntimeError("OTP_DATABASE_URL이 비어 있습니다. backend/README.md의 '로컬 실행'을 참고하세요.")
        self.dsn = dsn
        self.max_size = max_size
        self.pool: asyncpg.Pool | None = None

    async def open(self) -> None:
        self.pool = await asyncpg.create_pool(self.dsn, min_size=1, max_size=self.max_size, init=_init_conn)
        async with self.transaction() as c:
            await c.execute("SELECT pg_advisory_xact_lock($1)", SCHEMA_LOCK)
            await c.execute(SCHEMA)
            for sql in MIGRATIONS:
                await c.execute(sql)

    async def close(self) -> None:
        if self.pool:
            await self.pool.close()
            self.pool = None

    async def connect_raw(self) -> asyncpg.Connection:
        """풀 밖의 전용 연결 (워커 잠금처럼 오래 쥐고 있는 용도)."""
        return await asyncpg.connect(self.dsn)

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[asyncpg.Connection]:
        assert self.pool
        async with self.pool.acquire() as c:
            async with c.transaction():
                yield c

    # ---- 기본 접근 (SQL 자리표시자는 $1, $2, …) ----
    async def execute(self, sql: str, *args: Any) -> str:
        assert self.pool
        return await self.pool.execute(sql, *_args(args))

    async def fetchval(self, sql: str, *args: Any) -> Any:
        assert self.pool
        return await self.pool.fetchval(sql, *_args(args))

    async def fetchrow(self, sql: str, *args: Any) -> dict | None:
        assert self.pool
        r = await self.pool.fetchrow(sql, *_args(args))
        return dict(r) if r else None

    async def fetch(self, sql: str, *args: Any) -> list[dict]:
        assert self.pool
        return [dict(r) for r in await self.pool.fetch(sql, *_args(args))]

    # ---- job · 번들 ----
    async def set_job(self, job_id: str, **fields: Any) -> None:
        fields["updated_at"] = now()
        cols = ", ".join(f"{k}=${i}" for i, k in enumerate(fields, start=2))
        await self.execute(f"UPDATE jobs SET {cols} WHERE id=$1", job_id, *fields.values())

    async def mark_stage(self, job_id: str, status: str, **fields: Any) -> None:
        """상태를 바꾸고 단계별 시작 시각을 기록한다 (대기 화면 진행 단계·지연 지표용). 이미 기록된 단계는 처음 시각 유지."""
        t = now()
        extra = "".join(f", {k}=${i}" for i, k in enumerate(fields, start=4))
        await self.execute(
            "UPDATE jobs SET status=$2, stage=$2, updated_at=$3,"
            " stage_times = CASE WHEN stage_times ? $2 THEN stage_times"
            "                    ELSE stage_times || jsonb_build_object($2::text, $3::float8) END"
            f"{extra} WHERE id=$1",
            job_id, status, t, *fields.values())

    async def set_bundle(self, job_id: str, concept_id: str, **fields: Any) -> None:
        fields["updated_at"] = now()
        cols = ", ".join(f"{k}=${i}" for i, k in enumerate(fields, start=3))
        await self.execute(f"UPDATE bundles SET {cols} WHERE job_id=$1 AND concept_id=$2",
                           job_id, concept_id, *fields.values())
