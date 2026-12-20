variable "aws_region" {
  type        = string
  description = "Primary AWS region (Cape Town af-south-1 for Nigeria/Africa latency, or eu-west-1)"
  default     = "af-south-1"
}

variable "environment" {
  type        = string
  description = "Deployment environment name (staging or production)"
  default     = "staging"
}

variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "db_username" {
  type    = string
  default = "dph_admin"
}

variable "db_password" {
  type      = string
  sensitive = true
}

variable "live_payments_enabled" {
  type        = bool
  description = "MUST remain false until licensed banking partner, legal, and security approvals exist"
  default     = false
}
