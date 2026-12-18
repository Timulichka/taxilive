variable "name" {
  description = "Префікс імен (taxilive-<середовище>)"
  type        = string
}

variable "repository" {
  description = "Репозиторій GitHub у форматі власник/назва"
  type        = string
}

variable "github_environment" {
  description = "GitHub Environment, з якого дозволено отримати роль"
  type        = string
}

variable "cluster_arn" {
  description = "Кластер EKS, до якого надається доступ"
  type        = string
}
