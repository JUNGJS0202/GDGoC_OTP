# Terraform과 provider 버전, 상태 파일 위치
#
# 상태 파일(state)은 "지금 무엇을 만들어 놨는지"의 기록이다. 팀이 같이 쓰도록 GCS 버킷에 둔다.
# 이 버킷은 Terraform이 스스로 만들 수 없어서 처음에 한 번 손으로 만든다 (README.md의 0단계).
# backend 블록에는 변수를 쓸 수 없어서 버킷 이름을 직접 적는다.

terraform {
  required_version = ">= 1.5"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 6.0, < 8.0"
    }
  }

  backend "gcs" {
    bucket = "gdgoc-otp-tfstate"
    prefix = "otp"
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}
