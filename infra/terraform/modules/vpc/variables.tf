variable "name" {
  description = "Префікс імен ресурсів (taxilive-<середовище>)"
  type        = string
}

variable "cidr" {
  description = "CIDR-блок VPC"
  type        = string
}

variable "az_count" {
  description = "Кількість зон доступності (2 або 3)"
  type        = number

  validation {
    condition     = var.az_count >= 2 && var.az_count <= 3
    error_message = "az_count має бути 2 або 3: EKS і RDS потребують щонайменше двох зон."
  }
}

variable "single_nat_gateway" {
  description = "true: один NAT Gateway на середовище, false: окремий у кожній зоні"
  type        = bool
}
