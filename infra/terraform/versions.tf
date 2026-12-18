terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    tls = {
      source  = "hashicorp/tls"
      version = "~> 4.0"
    }
  }

  # Віддалений стан у S3 з блокуванням через lock-файл у тому самому бакеті (use_lockfile).
  # Бакет задається при init: -backend-config=backend/<середовище>.s3.tfbackend.
  # Кожен робочий простір (dev, staging, prod) має окремий стан: env:/<простір>/taxilive/terraform.tfstate.
  backend "s3" {
    key          = "taxilive/terraform.tfstate"
    encrypt      = true
    use_lockfile = true
  }
}
