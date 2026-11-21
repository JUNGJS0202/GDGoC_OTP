# OTP 앱 이미지: FastAPI 백엔드(backend/) + AI 모듈(ai/ → otp_ai 패키지) + 프론트 정적 파일(frontend/)
# 로컬 확인: docker compose up --build   (docker-compose.yml, PostgreSQL 포함)
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8080

WORKDIR /app

# 1) 의존성 먼저 (코드만 바뀌면 이 층은 캐시를 그대로 씀)
COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt

# 2) AI 모듈을 패키지로 설치하고 소스는 지운다 (site-packages에 들어감)
#    [api]: Claude 공급자용 anthropic 패키지 (GPT·로컬은 httpx로 충분)
COPY ai/ /tmp/ai/
RUN pip install "/tmp/ai[api]" && rm -rf /tmp/ai

# 3) 앱 코드
COPY backend/ backend/
COPY frontend/ frontend/

# root가 아닌 사용자로 실행. 앱은 디스크에 쓰지 않는다 (데이터는 전부 PostgreSQL)
RUN useradd --create-home --uid 10001 app
USER app
WORKDIR /app/backend

EXPOSE 8080
# --workers 1: 작업 큐와 LLM 잠금이 프로세스 안에 있어서 프로세스는 반드시 1개
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1"]
