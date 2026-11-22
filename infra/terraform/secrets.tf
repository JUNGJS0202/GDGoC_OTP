# 시크릿 "상자"만 만든다. 값(버전)은 Terraform 밖에서 넣는다 (README.md의 2단계)
# 값을 Terraform으로 넣으면 상태 파일에 평문으로 남기 때문이다
#
#   필수 (첫 배포 전에 값이 있어야 함)
#     basic-auth     : 앱 접속 "아이디:비밀번호"
#     database-url   : PostgreSQL 접속 주소 (비밀번호 포함)
#   선택 (LLM 공급자 키. 값이 있는 것만 배포 때 연결된다)
#     llm-api-key    : local — OpenAI 호환 서버(로컬 GPU 터널)의 키
#     gpt-api-key    : gpt — OpenAI API 키
#     claude-api-key : claude — Anthropic API 키

locals {
  required_secrets = ["basic-auth", "database-url"]
  optional_secrets = ["llm-api-key", "gpt-api-key", "claude-api-key"]
  secrets          = concat(local.required_secrets, local.optional_secrets)
}

resource "google_secret_manager_secret" "this" {
  for_each  = toset(local.secrets)
  secret_id = each.value

  replication {
    auto {}
  }

  depends_on = [google_project_service.this]
}

# 앱(otp-runtime)만 시크릿 값을 읽을 수 있다. 배포 계정(otp-deployer)은 값을 못 읽는다
resource "google_secret_manager_secret_iam_member" "runtime_reads" {
  for_each  = google_secret_manager_secret.this
  secret_id = each.value.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.runtime.email}"
}

# 배포 계정은 선택 시크릿에 값(버전)이 있는지만 볼 수 있다 (값은 못 읽음). deploy.yml이 있는 키만 연결하는 데 쓴다
resource "google_secret_manager_secret_iam_member" "deployer_lists_optional" {
  for_each  = toset(local.optional_secrets)
  secret_id = google_secret_manager_secret.this[each.value].id
  role      = "roles/secretmanager.viewer"
  member    = "serviceAccount:${google_service_account.deployer.email}"
}
