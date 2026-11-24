# 인프라 (GCP Cloud Run)

역할 나누기 (A안)
- **Terraform** (`infra/terraform/`): 기반 리소스. API, 이미지 저장소, 서비스 계정과 권한, WIF, 시크릿 상자
- **배포 워크플로** (`.github/workflows/deploy.yml`): 앱. 이미지 빌드·push, Cloud Run 서비스 생성·갱신

```
GitHub (PR, main push) ──▶ CI: AI 테스트 · 백엔드 테스트(PostgreSQL) · 이미지 빌드·실행 확인   .github/workflows/ci.yml
GitHub (수동)          ──▶ Deploy: CI → 이미지 빌드·push → Cloud Run 배포 → 확인                  .github/workflows/deploy.yml
                              │  WIF로 로그인 (키 파일 없음). 허용 레포: JUNGJS0202/GDGoC_OTP
                              ▼
GCP 프로젝트 gdgoc-otp (asia-northeast3)
 ├── [Terraform] Artifact Registry "otp"       Docker 이미지 (최근 10개 유지, 7일 넘은 것 자동 삭제)
 ├── [Terraform] 서비스 계정 otp-deployer, otp-runtime
 ├── [Terraform] WIF pool "github" / provider "github-oidc"
 ├── [Terraform] Secret Manager 필수 "basic-auth", "database-url" / 선택 "llm-api-key", "gpt-api-key", "claude-api-key" (상자만. 값은 직접 넣음)
 ├── [Terraform] Cloud SQL "otp-db" (PostgreSQL 17, db-f1-micro) / DB "otp"   사용자는 직접 만듦
 └── [배포 워크플로] Cloud Run 서비스 "otp" (최대 인스턴스 1, 최소 0) ──Unix 소켓──▶ Cloud SQL
```

## 현재 상태

| 항목 | 상태 |
|---|---|
| GCP 기반 리소스 | 만들어져 있음. 상태 파일: `gs://gdgoc-otp-tfstate/otp`. Cloud SQL은 아래 "데이터베이스"로 추가 |
| CI | AI 테스트, 백엔드 테스트(PostgreSQL 서비스 컨테이너), Docker 이미지 빌드·실행 |
| Deploy | "데이터베이스" 단계를 마치면 실행 가능 |

## 데이터베이스 (Cloud SQL, 한 번만)

**1. Terraform 적용** (Cloud Shell, `infra/terraform`에서)

```bash
git pull && terraform init && terraform plan
# 예상: Cloud SQL 인스턴스·DB, sqladmin API, database-url 시크릿 상자와 읽기 권한, runtime의 cloudsql.client 추가
terraform apply     # 인스턴스 생성에 5~10분 걸린다
```

**2. DB 사용자와 접속 주소 시크릿** (비밀번호를 Terraform 상태 파일에 남기지 않으려고 직접 만든다)

```bash
PW=$(openssl rand -hex 24)        # 영문·숫자만 → 주소에 넣을 때 따로 인코딩할 필요 없음
gcloud sql users create otp --instance=otp-db --password="$PW"
CONN=$(terraform output -raw cloudsql_connection_name)     # gdgoc-otp:asia-northeast3:otp-db
printf '%s' "postgresql://otp:${PW}@/otp?host=/cloudsql/${CONN}" | gcloud secrets versions add database-url --data-file=-
unset PW
```

비밀번호를 바꿀 때는 `gcloud sql users set-password otp --instance=otp-db --password=…` 후 `database-url`에 새 버전을 넣고 다시 배포한다.

**3. GitHub Variable 추가**: `GCP_CLOUDSQL_INSTANCE` = 위의 연결 이름 (`terraform output github_variables`에도 나온다)

**4. 배포**: Actions > Deploy > Run workflow > `fake`. 앱이 뜰 때 테이블을 만든다.

DB 직접 보기: `gcloud sql connect otp-db --user=otp --database=otp` (Cloud Shell. 잠깐 Cloud Shell IP를 허용 목록에 넣는다)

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

이 레포 > Settings > Secrets and variables > Actions > **Variables** 탭에 추가한다:
`GCP_PROJECT_ID`, `GCP_REGION`, `GCP_WIF_PROVIDER`, `GCP_DEPLOYER_SA`, `GCP_RUNTIME_SA`, `GCP_CLOUDSQL_INSTANCE`.
LLM 설정(선택)은 아래 "LLM 공급자"를 본다. 비밀값(Secrets)은 GitHub에 넣지 않는다.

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
# database-url: 위 "데이터베이스" 2단계
# LLM 공급자 키: 아래 "LLM 공급자"
```

**3. GitHub Variables**: 위와 같음

**4. 첫 배포**: Actions 탭 > Deploy > Run workflow > `fake`. 끝나면 실행 요약에 서비스 주소가 나온다.
(`workflow_dispatch` 워크플로는 기본 브랜치에 있어야 버튼이 보인다)

## LLM 공급자

AI 모듈(ai-0.3.0~)의 공급자는 `local`(OpenAI 호환 서버, 로컬 GPU 터널), `gpt`(OpenAI API), `claude`(Anthropic API), `fake`(가짜)다. Deploy를 실행할 때 고르는 `llm_provider`는 **기본 공급자**이고, 키가 연결된 공급자는 과제마다 따로 고를 수 있다(백엔드가 job별 공급자를 지원한 뒤).

| 공급자 | 시크릿 (값은 직접 넣음) | GitHub Variables (선택) |
|---|---|---|
| `local` | `llm-api-key` (서버가 키를 요구할 때) | `LLM_BASE_URL`(필수, 예: `https://…/v1`), `LLM_MODEL` |
| `gpt` | `gpt-api-key` | `GPT_MODEL` (비우면 AI 모듈 기본값) |
| `claude` | `claude-api-key` | `CLAUDE_MODEL` (비우면 AI 모듈 기본값) |

```bash
printf '%s' 'sk-...' | gcloud secrets versions add gpt-api-key --data-file=-
printf '%s' 'sk-ant-...' | gcloud secrets versions add claude-api-key --data-file=-
```

- Deploy는 **값(버전)이 들어 있는 키 시크릿만** Cloud Run에 연결한다(버전 없는 시크릿을 연결하면 배포가 실패하므로). 이를 위해 배포 계정은 이 세 시크릿의 메타데이터만 볼 수 있다(`secretmanager.viewer`, 값은 못 읽음).
- 기본 공급자를 `gpt`/`claude`로 골랐는데 그 키가 없으면, `local`인데 `LLM_BASE_URL`이 없으면 배포 전에 멈춘다.
- 키를 새로 넣거나 바꾼 뒤에는 다시 배포해야 앱에 반영된다(시크릿은 인스턴스가 뜰 때 읽음).
- 외부 API를 고르면 업로드한 과제(이미지·스캔 PDF 포함)가 그 회사로 전송된다. 긴 입력(30쪽·약 30k 토큰 초과)은 AI 모듈이 로컬로 돌리므로, 로컬 서버가 없으면 `E_TOO_LARGE`가 된다.

## 알아 둘 것

- `--max-instances 1`인 이유: 작업 큐와 LLM 잠금이 프로세스 안에 있다. 인스턴스가 2개가 되면 큐가 나뉜다.
- 인프라를 바꿀 때는 `.tf`를 고치고 `terraform plan`으로 확인한 뒤 `apply`. 콘솔에서 손으로 바꾸면 다음 `plan`에서 차이로 드러난다.
- WIF pool/provider는 삭제해도 30일 동안 같은 ID로 다시 만들 수 없다.
- 롤백: `gcloud run services update-traffic otp --region asia-northeast3 --to-revisions=<이전 리비전>=100`
- Cloud SQL은 요청이 없어도 켜져 있는 동안 계속 과금된다 (db-f1-micro 약 $0.0105/시간 ≈ 월 $8 + SSD 10GB). 오래 안 쓸 때는 `gcloud sql instances patch otp-db --activation-policy=NEVER`로 멈출 수 있다(디스크 요금은 남음).
- 정리: 실습이 끝나면 Cloud Run 서비스를 지우고(`gcloud run services delete otp --region asia-northeast3`) `terraform destroy`. Cloud SQL 데이터와 백업도 같이 사라진다. 크레딧은 2026년 말까지.
