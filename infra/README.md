# 인프라 (GCP Cloud Run)

역할 나누기 (A안)
- **Terraform** (`infra/terraform/`): 기반 리소스. API, 이미지 저장소, 서비스 계정과 권한, WIF, 시크릿 상자
- **배포 워크플로** (`.github/workflows/deploy.yml`): 앱. 이미지 빌드·push, Cloud Run 서비스 생성·갱신

```
GitHub (PR, main push) ──▶ CI: 규약 확인 + AI 테스트 (가짜 LLM)                  .github/workflows/ci.yml
GitHub (수동)          ──▶ Deploy: 테스트 → 이미지 빌드·push → Cloud Run 배포 → 확인  .github/workflows/deploy.yml
                              │  WIF로 로그인 (키 파일 없음). 허용 레포: JUNGJS0202/GDGoC_OTP
                              ▼
GCP 프로젝트 gdgoc-otp (asia-northeast3)
 ├── [Terraform] Artifact Registry "otp"       Docker 이미지 (최근 10개 유지, 7일 넘은 것 자동 삭제)
 ├── [Terraform] 서비스 계정 otp-deployer, otp-runtime
 ├── [Terraform] WIF pool "github" / provider "github-oidc"
 ├── [Terraform] Secret Manager "basic-auth", "llm-api-key" (상자만. 값은 직접 넣음)
 └── [배포 워크플로] Cloud Run 서비스 "otp" (최대 인스턴스 1, 최소 0)
```

## 현재 상태

| 항목 | 상태 |
|---|---|
| GCP 기반 리소스 | 만들어져 있음 (목업 레포에서 apply). 상태 파일: `gs://gdgoc-otp-tfstate/otp` |
| CI | 동작. AI 테스트만 (백엔드 앱이 아직 없음) |
| Deploy | **아직 실행 불가.** 백엔드 앱과 루트 `Dockerfile`이 생기면 사용 |

## 목업 레포에서 이 레포로 옮길 때 (한 번만)

GCP 리소스는 그대로 쓰고, WIF가 허용하는 레포 이름만 바꾼다.

**1. Terraform 적용** (Cloud Shell에서)

```bash
git clone https://github.com/JUNGJS0202/GDGoC_OTP.git
cd GDGoC_OTP/infra/terraform
terraform init
terraform plan     # 예상: WIF provider 조건 변경(~), 레포 IAM 바인딩 교체(+/-). 다른 리소스가 바뀌면 멈추고 확인
terraform apply
```

- 상태 파일을 목업 레포와 같은 곳에서 읽으므로 새로 만들어지는 리소스는 없어야 한다.
- 적용 뒤에는 **목업 레포에서 Deploy가 더 이상 로그인되지 않는다** (의도한 동작).
- 이후 Terraform은 이 레포에서만 실행한다. 목업 레포의 `infra/terraform`으로 다시 apply하면 레포 이름이 되돌아간다.

**2. GitHub Variables 다시 등록**

```bash
terraform output github_variables
```

이 레포 > Settings > Secrets and variables > Actions > **Variables** 탭에 5개를 추가한다:
`GCP_PROJECT_ID`, `GCP_REGION`, `GCP_WIF_PROVIDER`, `GCP_DEPLOYER_SA`, `GCP_RUNTIME_SA`.
외부 LLM을 쓸 때는 `LLM_BASE_URL`, `LLM_MODEL`도 추가한다. 비밀값(Secrets)은 GitHub에 넣지 않는다.

시크릿 값(`basic-auth` 등)은 Secret Manager에 이미 들어 있으므로 다시 넣지 않아도 된다.

## 처음부터 만들 때 (새 GCP 프로젝트)

**0. 예산 알림과 상태 파일 버킷** (Terraform이 만들 수 없는 것)

- 예산 알림: 콘솔 > 결제 > 예산 및 알림 > 예산 만들기 (예: 5만 원, 50% / 90% / 100%)
- 상태 파일 버킷:
  ```bash
  gcloud config set project gdgoc-otp
  gcloud storage buckets create gs://gdgoc-otp-tfstate --location=asia-northeast3 --uniform-bucket-level-access
  gcloud storage buckets update gs://gdgoc-otp-tfstate --versioning
  ```
  버킷 이름이 이미 쓰이고 있으면 다른 이름으로 만들고 `versions.tf`의 `bucket`을 바꾼다.

**1. Terraform 적용**: `terraform init` → `plan` → `apply`

**2. 시크릿 값 넣기** (Terraform 밖에서. 상태 파일에 비밀값을 남기지 않기 위해)

```bash
printf '%s' 'team:비밀번호' | gcloud secrets versions add basic-auth --data-file=-
# 외부 LLM을 쓸 때
printf '%s' '실제_API_키' | gcloud secrets versions add llm-api-key --data-file=-
```

**3. GitHub Variables**: 위와 같음

**4. 첫 배포**: Actions 탭 > Deploy > Run workflow > `fake`. 끝나면 실행 요약에 서비스 주소가 나온다.
(`workflow_dispatch` 워크플로는 기본 브랜치에 있어야 버튼이 보인다)

## 백엔드가 생기면 할 일

- 루트 `Dockerfile`: `ai/` 패키지 설치(`pip install ./ai`) + `backend/` + `frontend/`. 포트는 `$PORT`(8080), `uvicorn --workers 1`
- `.dockerignore`: `.git`, `.env*`, 테스트·평가·샘플, 로컬 DB 제외
- CI: backend 테스트 잡, Docker 빌드 후 `/api/health` 확인 잡 추가. `deploy.yml`의 test 잡에도 backend 테스트 추가
- DB: Cloud SQL(PostgreSQL)로 갈 때 Terraform에 인스턴스·DB·사용자·`database-url` 시크릿·`roles/cloudsql.client` 추가, 배포에 `--add-cloudsql-instances`

## 알아 둘 것

- `--max-instances 1`인 이유: 작업 큐와 LLM 잠금이 프로세스 안에 있다. 인스턴스가 2개가 되면 큐가 나뉜다.
- 인프라를 바꿀 때는 `.tf`를 고치고 `terraform plan`으로 확인한 뒤 `apply`. 콘솔에서 손으로 바꾸면 다음 `plan`에서 차이로 드러난다.
- WIF pool/provider는 삭제해도 30일 동안 같은 ID로 다시 만들 수 없다.
- 롤백: `gcloud run services update-traffic otp --region asia-northeast3 --to-revisions=<이전 리비전>=100`
- 정리: 실습이 끝나면 Cloud Run 서비스를 지우고(`gcloud run services delete otp --region asia-northeast3`) `terraform destroy`. Cloud SQL을 만들었다면 켜져 있는 동안 계속 과금된다. 크레딧은 2026년 말까지.
