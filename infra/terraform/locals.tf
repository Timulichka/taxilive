locals {
  # Середовище = робочий простір Terraform (terraform workspace select dev|staging|prod)
  settings = {
    dev = {
      vpc_cidr             = "10.10.0.0/16"
      az_count             = 2
      single_nat_gateway   = true
      node_instance_types  = ["t3.medium"]
      node_min             = 1
      node_desired         = 2
      node_max             = 3
      db_instance_class    = "db.t4g.micro"
      db_storage_gb        = 20
      db_multi_az          = false
      db_backup_days       = 1
      db_deletion_protect  = false
      secret_recovery_days = 7
    }
    staging = {
      vpc_cidr             = "10.20.0.0/16"
      az_count             = 2
      single_nat_gateway   = true
      node_instance_types  = ["t3.large"]
      node_min             = 2
      node_desired         = 2
      node_max             = 4
      db_instance_class    = "db.t4g.small"
      db_storage_gb        = 50
      db_multi_az          = false
      db_backup_days       = 7
      db_deletion_protect  = false
      secret_recovery_days = 7
    }
    prod = {
      vpc_cidr             = "10.30.0.0/16"
      az_count             = 3
      single_nat_gateway   = false
      node_instance_types  = ["m6i.large"]
      node_min             = 3
      node_desired         = 3
      node_max             = 6
      db_instance_class    = "db.m6g.large"
      db_storage_gb        = 100
      db_multi_az          = true
      db_backup_days       = 14
      db_deletion_protect  = true
      secret_recovery_days = 30
    }
  }

  workspace_ok = contains(keys(local.settings), terraform.workspace)
  env          = local.workspace_ok ? terraform.workspace : "dev"
  s            = local.settings[local.env]
  name         = "taxilive-${local.env}"
}

# Захист від запуску в просторі default: plan і apply зупиняються з поясненням
resource "terraform_data" "workspace_guard" {
  lifecycle {
    precondition {
      condition     = local.workspace_ok
      error_message = "Оберіть робочий простір dev, staging або prod: terraform workspace select <простір>."
    }
  }
}
