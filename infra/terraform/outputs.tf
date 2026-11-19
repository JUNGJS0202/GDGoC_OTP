# terraform apply가 끝나면 출력되는 값. GitHub 레포 > Settings > Secrets and variables > Actions > Variables에 넣는다
# 다시 보려면: terraform output github_variables

output "github_variables" {
  description = "GitHub Actions Variables에 넣을 값 (비밀값 아님)"
  value = {
    GCP_PROJECT_ID        = var.project_id
    GCP_REGION            = var.region
    GCP_WIF_PROVIDER      = google_iam_workload_identity_pool_provider.github.name
    GCP_DEPLOYER_SA       = google_service_account.deployer.email
    GCP_RUNTIME_SA        = google_service_account.runtime.email
    GCP_CLOUDSQL_INSTANCE = google_sql_database_instance.otp.connection_name
  }
}

output "image_repository" {
  description = "Docker 이미지 주소 앞부분"
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.otp.repository_id}"
}

output "cloudsql_connection_name" {
  description = "Cloud SQL 연결 이름 (database-url의 host=/cloudsql/<이 값>)"
  value       = google_sql_database_instance.otp.connection_name
}
