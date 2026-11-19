# Cloud SQL (PostgreSQL): 앱 데이터 전부 (job, 개념, 번들, 설명 시도, LLM 호출 기록 …)
#
#   - 접속: Cloud Run의 --add-cloudsql-instances가 /cloudsql/<연결 이름> Unix 소켓을 열어 준다.
#     공개 IP는 켜 두지만 허용 네트워크가 없어서 직접 접속은 막혀 있고, Cloud SQL 커넥터(IAM 인증)로만 들어온다.
#   - DB 사용자 비밀번호는 Terraform 밖에서 만든다 (상태 파일에 평문으로 남기지 않기 위해). infra/README.md "데이터베이스"
#   - 과금: 인스턴스가 켜져 있는 동안 계속 나간다 (db-f1-micro 약 $0.0105/시간 + SSD 10GB). 실습이 끝나면 지운다.

resource "google_sql_database_instance" "otp" {
  name             = "otp-db"
  database_version = "POSTGRES_17"
  region           = var.region

  # 실습이 끝나면 terraform destroy로 지울 수 있게 끈다. 지우면 데이터와 자동 백업도 같이 사라진다
  deletion_protection = false

  settings {
    edition           = "ENTERPRISE"  # 공유 코어(db-f1-micro)는 Enterprise 에디션만 지원
    tier              = var.db_tier
    availability_type = "ZONAL"
    disk_type         = "PD_SSD"
    disk_size         = 10
    disk_autoresize   = false

    ip_configuration {
      ipv4_enabled = true # authorized_networks 없음 → 커넥터로만 접속
    }

    backup_configuration {
      enabled    = true
      start_time = "18:00" # UTC (한국 03:00)
      backup_retention_settings {
        retained_backups = 7
      }
    }

    deletion_protection_enabled = false
  }

  depends_on = [google_project_service.this]
}

resource "google_sql_database" "otp" {
  name     = "otp"
  instance = google_sql_database_instance.otp.name
}

# 앱(otp-runtime)이 Cloud SQL 커넥터로 접속할 수 있게
resource "google_project_iam_member" "runtime_cloudsql_client" {
  project = var.project_id
  role    = "roles/cloudsql.client"
  member  = "serviceAccount:${google_service_account.runtime.email}"
}
