# 이 프로젝트에서 쓸 GCP API 켜기
locals {
  services = [
    "run.googleapis.com",                  # Cloud Run
    "artifactregistry.googleapis.com",     # Docker 이미지 저장소
    "secretmanager.googleapis.com",        # 시크릿
    "iam.googleapis.com",                  # 서비스 계정, 권한
    "iamcredentials.googleapis.com",       # 서비스 계정 임시 토큰 발급 (WIF 로그인 마지막 단계)
    "sts.googleapis.com",                  # GitHub 토큰 → 구글 토큰 교환 (WIF)
    "cloudresourcemanager.googleapis.com", # 프로젝트 권한 조회·수정
    "sqladmin.googleapis.com",             # Cloud SQL (인스턴스 관리, Cloud Run 커넥터)
  ]
}

resource "google_project_service" "this" {
  for_each = toset(local.services)

  project = var.project_id
  service = each.value

  # terraform destroy를 해도 API는 끄지 않는다 (다른 리소스가 쓰고 있을 수 있음)
  disable_on_destroy = false
}
