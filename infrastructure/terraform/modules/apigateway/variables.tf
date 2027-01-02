variable "name_prefix" {
  type = string
}

variable "cognito_issuer" {
  type = string
}

variable "cognito_app_client_id" {
  type = string
}

variable "lambda_invoke_arn" {
  type = string
}

variable "lambda_function_name" {
  type = string
}

variable "cors_allow_origins" {
  type = list(string)
}

variable "tags" {
  type    = map(string)
  default = {}
}
