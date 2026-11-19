# Docker 이미지 저장소. 배포 워크플로가 여기에 이미지를 push하고 Cloud Run이 여기서 pull한다
resource "google_artifact_registry_repository" "otp" {
  repository_id = "otp"
  location      = var.region
  format        = "DOCKER"
  description   = "OTP app images"

  # 이미지가 계속 쌓이면 저장 비용이 늘어나므로 정리 규칙을 둔다
  # KEEP 규칙이 DELETE보다 우선: 최근 N개는 남기고, 그 밖에 7일 넘은 것은 삭제
  cleanup_policy_dry_run = false

  cleanup_policies {
    id     = "keep-recent"
    action = "KEEP"
    most_recent_versions {
      keep_count = var.image_keep_count
    }
  }

  cleanup_policies {
    id     = "delete-old"
    action = "DELETE"
    condition {
      tag_state  = "ANY"
      older_than = "604800s" # 7일
    }
  }

  depends_on = [google_project_service.this]
}
