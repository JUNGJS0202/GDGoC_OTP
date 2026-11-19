variable "project_id" {
  description = "GCP 프로젝트 ID"
  type        = string
  default     = "gdgoc-otp"
}

variable "region" {
  description = "리소스를 만들 리전"
  type        = string
  default     = "asia-northeast3" # 서울
}

variable "github_repo" {
  description = "배포를 허용할 GitHub 레포 (owner/name). GitHub 주소에 보이는 대소문자 그대로. WIF 조건은 대소문자를 구분한다"
  type        = string
  default     = "JUNGJS0202/GDGoC_OTP"
}

variable "image_keep_count" {
  description = "Artifact Registry에 남겨 둘 최근 이미지 개수 (나머지는 자동 삭제)"
  type        = number
  default     = 10
}
