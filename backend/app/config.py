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

    basic_auth: str = field(default_factory=lambda: _env("OTP_BASIC_AUTH", ""))          # "user:pass"면 HTTP Basic 인증
    debug_api: bool = field(default_factory=lambda: _env("OTP_DEBUG_API", "0") == "1")   # /api/debug, 세션 없는 전체 목록, 내부 오류 상세

    frontend_dir: Path = field(default_factory=lambda: Path(_env("OTP_FRONTEND_DIR", str(ROOT / "frontend"))))

    # 사용자 입력 제한 중 otp_ai.settings에 없는 것
    max_submit_chars: int = 20_000
    max_event_payload_chars: int = 5_000

    def snapshot(self) -> dict:
        """상태 확인용 (비밀값 제외)."""
        return {"db_pool_max": self.db_pool_max, "debug_api": self.debug_api,
                "auth_enabled": bool(self.basic_auth), "frontend_dir": str(self.frontend_dir)}


settings = BackendSettings()
