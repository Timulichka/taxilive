variable "name" {
  description = "Префікс імен (taxilive-<середовище>)"
  type        = string
}

variable "recovery_window_days" {
  description = "Скільки днів видалений секрет можна відновити"
  type        = number
  default     = 30
}

variable "rotation_lambda_arn" {
  description = "ARN функції ротації; null - ротація вимкнена"
  type        = string
  default     = null
}

variable "rotation_days" {
  description = "Період автоматичної ротації"
  type        = number
  default     = 30
}
