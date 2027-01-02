variable "name_prefix" {
  type = string
}

variable "subnet_ids" {
  type = list(string)
}

variable "security_group_id" {
  type = string
}

variable "database_name" {
  type    = string
  default = "cerridwen"
}

variable "master_username" {
  type    = string
  default = "cerridwen_admin"
}

variable "engine_version" {
  type    = string
  default = "16.4"
}

variable "min_acu" {
  type    = number
  default = 0
}

variable "max_acu" {
  type    = number
  default = 2
}

variable "backup_retention_days" {
  type    = number
  default = 7
}

variable "skip_final_snapshot" {
  type    = bool
  default = true
}

variable "deletion_protection" {
  type    = bool
  default = false
}

variable "tags" {
  type    = map(string)
  default = {}
}
