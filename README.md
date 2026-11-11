# OTP

AI로 만든 과제물(코드, PDF 보고서)을 펫에게 배우고, 펫에게 다시 설명해서 이해도를 확인받는 학습 서비스.

## 구조

```
.
├── docs/        문서 (스키마 구역별 역할 등)
├── schemas/     데이터 스키마 원본 (Pydantic v2)
├── backend/     백엔드
├── ai/          AI 모듈
└── frontend/    프론트엔드
```

## 규칙

- `schemas/models.py`가 데이터 양식의 유일한 원본이다. 양식을 바꿀 때는 이 파일부터 고친다.
- `main`에 직접 push하지 않는다. 브랜치를 만들고 PR로 머지한다.
- `schemas/`를 바꾸는 PR은 그 양식을 쓰는 쪽 담당의 승인을 받는다. (`docs/AI_스키마.md`의 구역별 합의 담당 참고)
- API 키 등 비밀 값은 커밋하지 않는다. `.env`는 `.gitignore`에 들어 있다.

## 스키마 확인

```bash
pip install "pydantic>=2.7,<3"
python schemas/models.py   # schemas/jsonschema/*.json 생성 (커밋하지 않음)
```
