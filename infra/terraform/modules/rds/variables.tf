variable "name" {
  description = "Префікс імен ресурсів (taxilive-<середовище>)"
  type        = string
}

variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  description = "Приватні підмережі для групи підмереж БД (щонайменше дві зони)"
  type        = list(string)
}

variable "allowed_security_group_id" {
  description = "Група безпеки, з якої дозволено підключення до PostgreSQL (вузли EKS)"
  type        = string
}

variable "engine_version" {
  description = "Основна версія PostgreSQL (PostGIS доступний як розширення)"
  type        = string
  default     = "16"
}

variable "instance_class" {
  type = string
}

variable "allocated_storage" {
  description = "Початковий розмір диска, ГБ (автозбільшення до подвійного)"
  type        = number
}

variable "multi_az" {
  type = bool
}

variable "backup_retention_days" {
  type = number
}

variable "deletion_protection" {
  type = bool
}
