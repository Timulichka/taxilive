variable "name" {
  description = "Ім'я кластера (taxilive-<середовище>)"
  type        = string
}

variable "kubernetes_version" {
  description = "Версія Kubernetes"
  type        = string
}

variable "subnet_ids" {
  description = "Приватні підмережі для вузлів і мережевих інтерфейсів кластера"
  type        = list(string)
}

variable "node_instance_types" {
  description = "Типи інстансів керованої групи вузлів"
  type        = list(string)
}

variable "node_min" {
  type = number
}

variable "node_desired" {
  type = number
}

variable "node_max" {
  type = number

  validation {
    condition     = var.node_max >= 1
    error_message = "node_max має бути не менше 1."
  }
}
