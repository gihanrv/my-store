variable "name_prefix" {
  type = string
}

variable "package_path" {
  type        = string
  description = "Path to lambda-api.zip artifact"
}

variable "memory_size" {
  type    = number
  default = 1024
}

variable "timeout_seconds" {
  type    = number
  default = 29
}

variable "environment_variables" {
  type    = map(string)
  default = {}
}

variable "subnet_ids" {
  type    = list(string)
  default = []
}

variable "security_group_ids" {
  type    = list(string)
  default = []
}

variable "tags" {
  type    = map(string)
  default = {}
}
