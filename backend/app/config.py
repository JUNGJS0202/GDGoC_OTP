"""백엔드 설정. 모든 값은 환경 변수로 덮어쓴다.

AI 쪽 설정(LLM 주소·모델·입력 제한 등)은 `otp_ai.settings`에 있고, 여기에는 백엔드만의 값을 둔다.
비밀값(DB 주소, Basic Auth)은 코드·저장소에 쓰지 않는다. 배포에서는 Secret Manager → 환경 변수로 들어온다.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # 레포 루트 (Docker 이미지에서는 /app)


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass
class BackendSettings:
    # PostgreSQL 접속 주소 (필수)
    #   로컬:      postgresql://otp:otp@localhost:5432/otp
    #   Cloud Run: postgresql://otp:<비밀번호>@/otp?host=/cloudsql/<프로젝트>:<리전>:<인스턴스>
    database_url: str = field(default_factory=lambda: _env("OTP_DATABASE_URL", ""))
    db_pool_max: int = field(default_factory=lambda: int(_env("OTP_DB_POOL_MAX", "5")))

    # 앱 전체에 거는 공용 비밀번호(HTTP Basic). 로그인이 생겨서 배포에서는 쓰지 않는다. 비우면 꺼짐
    basic_auth: str = field(default_factory=lambda: _env("OTP_BASIC_AUTH", ""))
    debug_api: bool = field(default_factory=lambda: _env("OTP_DEBUG_API", "0") == "1")   # /api/debug, 내부 오류 상세, 상태 확인의 설정값

    # 로그인 (auth.py)
    session_days: int = field(default_factory=lambda: int(_env("OTP_SESSION_DAYS", "7")))          # 로그인 유지 기간
    cookie_secure: bool = field(default_factory=lambda: _env("OTP_COOKIE_SECURE", "1") == "1")      # HTTPS에서만 쿠키 전송 (로컬 http는 0)
    # 누구나 가입할 수 있어서 LLM 비용을 막는 한도
    max_jobs_per_day: int = field(default_factory=lambda: int(_env("OTP_MAX_JOBS_PER_DAY", "20")))  # 사용자당 24시간 업로드 수
    max_signups_per_hour: int = field(default_factory=lambda: int(_env("OTP_MAX_SIGNUPS_PER_HOUR", "30")))   # 서버 전체
    max_login_failures: int = 10        # 같은 아이디로 15분 안에 이만큼 틀리면 잠시 막음

    frontend_dir: Path = field(default_factory=lambda: Path(_env("OTP_FRONTEND_DIR", str(ROOT / "frontend"))))

    # 사용자 입력 제한 중 otp_ai.settings에 없는 것
    max_submit_chars: int = 20_000
    max_event_payload_chars: int = 5_000

    def snapshot(self) -> dict:
        """상태 확인용 (비밀값 제외)."""
        return {"db_pool_max": self.db_pool_max, "debug_api": self.debug_api, "basic_auth_enabled": bool(self.basic_auth),
                "session_days": self.session_days, "cookie_secure": self.cookie_secure,
                "max_jobs_per_day": self.max_jobs_per_day, "max_signups_per_hour": self.max_signups_per_hour,
                "frontend_dir": str(self.frontend_dir)}


settings = BackendSettings()
