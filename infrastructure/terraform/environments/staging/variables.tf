variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "project_name" {
  type    = string
  default = "csha"
}

variable "environment" {
  type    = string
  default = "staging"
}

variable "github_org" {
  type    = string
  default = "YOUR_GITHUB_ORG"
}

variable "github_repo" {
  type    = string
  default = "online-shop"
}

variable "app_callback_urls" {
  type    = list(string)
  default = ["http://localhost:5173/callback", "https://app.cerridwenhealing.com/callback"]
}

variable "app_logout_urls" {
  type    = list(string)
  default = ["http://localhost:5173/", "https://app.cerridwenhealing.com/"]
}

variable "cors_allow_origins" {
  type = list(string)
  default = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://app.cerridwenhealing.com",
  ]
}

variable "enable_compute" {
  type        = bool
  default     = false
  description = "Set true only when lambda zip artifacts exist and AWS deploy is authorized"
}

variable "api_package_path" {
  type    = string
  default = ""
}

variable "worker_package_path" {
  type    = string
  default = ""
}

variable "aurora_min_acu" {
  type    = number
  default = 0
}

variable "aurora_max_acu" {
  type    = number
  default = 1
}
