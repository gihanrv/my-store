variable "frontend_bucket_name" {
  type = string
}

variable "invoices_bucket_name" {
  type = string
}

variable "tags" {
  type    = map(string)
  default = {}
}
