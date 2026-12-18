variable "region" {
  description = "Регіон AWS"
  type        = string
  default     = "eu-central-1"
}

variable "kubernetes_version" {
  description = "Версія Kubernetes для Amazon EKS"
  type        = string
  default     = "1.34"
}

variable "github_repository" {
  description = "Репозиторій, workflow якого отримують роль через OIDC"
  type        = string
  default     = "Timulichka/taxilive"
}
