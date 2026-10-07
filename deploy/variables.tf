variable "tenancy_ocid" { type = string }
variable "user_ocid" { type = string }
variable "fingerprint" { type = string }
variable "private_key_path" { type = string }
variable "region" {
  type    = string
  default = "eu-marseille-1"
}
variable "compartment_ocid" { type = string }

variable "ssh_public_key" {
  description = "your key, for the REAL sshd on port 22222"
  type        = string
}

variable "admin_cidr" {
  description = "only this range can reach the real sshd (your home ip /32)"
  type        = string
}

variable "repo_url" {
  type    = string
  default = "https://github.com/ayouz0/honeypot-lab.git"
}
