variable "name" {
  description = "Ім'я IAM-ролі"
  type        = string
}

variable "oidc_provider_arn" {
  description = "ARN OIDC-провайдера кластера EKS"
  type        = string
}

variable "oidc_provider_url" {
  description = "Адреса видавця OIDC без https://"
  type        = string
}

variable "namespace" {
  description = "Простір імен ServiceAccount"
  type        = string
}

variable "service_account" {
  description = "Ім'я ServiceAccount"
  type        = string
}

variable "secret_arn" {
  description = "Секрет, який роль може читати"
  type        = string
}

variable "kms_key_arn" {
  description = "Ключ KMS секрету"
  type        = string
}
