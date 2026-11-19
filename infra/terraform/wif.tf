# Workload Identity Federation: GitHub Actions가 키 파일 없이 GCP에 로그인
#
#   GitHub가 발급한 OIDC 토큰 → (이 provider가 확인) → otp-deployer의 1시간짜리 임시 토큰
#   attribute_condition으로 var.github_repo 레포에서 온 토큰만 받는다
#
# 주의: pool과 provider는 삭제해도 30일 동안 같은 ID로 다시 만들 수 없다 (soft delete)

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "github"
  display_name              = "GitHub Actions"
  depends_on                = [google_project_service.this]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-oidc"
  display_name                       = "GitHub OIDC"

  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }
  attribute_condition = "assertion.repository == '${var.github_repo}'"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

# 이 레포에서 온 GitHub Actions만 otp-deployer를 빌려 쓸 수 있다
resource "google_service_account_iam_member" "github_impersonates_deployer" {
  service_account_id = google_service_account.deployer.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/${var.github_repo}"
}
