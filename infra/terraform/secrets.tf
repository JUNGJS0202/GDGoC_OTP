# 시크릿 "상자"만 만든다. 값(버전)은 Terraform 밖에서 넣는다 (README.md의 2단계)
# 값을 Terraform으로 넣으면 상태 파일에 평문으로 남기 때문이다
#
#   basic-auth  : 앱 접속 "아이디:비밀번호". 첫 배포 전에 값이 있어야 한다
#   llm-api-key : 외부 LLM API 키. AI 파트가 API를 정한 뒤 넣는다 (fake로 배포할 때는 필요 없음)
#   database-url: PostgreSQL 접속 주소 (비밀번호 포함). 첫 배포 전에 값이 있어야 한다

locals {
  secrets = ["basic-auth", "llm-api-key", "database-url"]
}

resource "google_secret_manager_secret" "this" {
  for_each  = toset(local.secrets)
  secret_id = each.value

  replication {
    auto {}
  }

  depends_on = [google_project_service.this]
}

# 앱(otp-runtime)만 시크릿 값을 읽을 수 있다. 배포 계정(otp-deployer)은 못 읽는다
resource "google_secret_manager_secret_iam_member" "runtime_reads" {
  for_each  = google_secret_manager_secret.this
  secret_id = each.value.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.runtime.email}"
}
