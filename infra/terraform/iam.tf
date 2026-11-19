# 서비스 계정 두 개와 권한
#   otp-deployer: GitHub Actions가 빌려 쓰는 계정. 이미지 push, Cloud Run 배포
#   otp-runtime : Cloud Run 앱이 실행될 때의 신분. 시크릿 읽기 (secrets.tf), Cloud SQL 접속 (cloudsql.tf)

resource "google_service_account" "deployer" {
  account_id   = "otp-deployer"
  display_name = "OTP deployer (GitHub Actions)"
  depends_on   = [google_project_service.this]
}

resource "google_service_account" "runtime" {
  account_id   = "otp-runtime"
  display_name = "OTP runtime (Cloud Run)"
  depends_on   = [google_project_service.this]
}

# Cloud Run 서비스 생성·수정, 공개 접근(--allow-unauthenticated) 설정까지 하려면 run.admin이 필요하다
resource "google_project_iam_member" "deployer_run_admin" {
  project = var.project_id
  role    = "roles/run.admin"
  member  = "serviceAccount:${google_service_account.deployer.email}"
}

# 이미지 push는 이 저장소에만
resource "google_artifact_registry_repository_iam_member" "deployer_push" {
  location   = google_artifact_registry_repository.otp.location
  repository = google_artifact_registry_repository.otp.name
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${google_service_account.deployer.email}"
}

# Cloud Run 서비스에 otp-runtime 계정을 지정할 수 있게 (그 계정 하나에만)
resource "google_service_account_iam_member" "deployer_acts_as_runtime" {
  service_account_id = google_service_account.runtime.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.deployer.email}"
}
