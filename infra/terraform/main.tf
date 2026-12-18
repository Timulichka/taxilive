module "vpc" {
  source = "./modules/vpc"

  name               = local.name
  cidr               = local.s.vpc_cidr
  az_count           = local.s.az_count
  single_nat_gateway = local.s.single_nat_gateway
}

module "eks" {
  source = "./modules/eks"

  name                = local.name
  kubernetes_version  = var.kubernetes_version
  subnet_ids          = module.vpc.private_subnet_ids
  node_instance_types = local.s.node_instance_types
  node_min            = local.s.node_min
  node_desired        = local.s.node_desired
  node_max            = local.s.node_max
}

module "rds" {
  source = "./modules/rds"

  name                      = local.name
  vpc_id                    = module.vpc.vpc_id
  subnet_ids                = module.vpc.private_subnet_ids
  allowed_security_group_id = module.eks.cluster_security_group_id
  instance_class            = local.s.db_instance_class
  allocated_storage         = local.s.db_storage_gb
  multi_az                  = local.s.db_multi_az
  backup_retention_days     = local.s.db_backup_days
  deletion_protection       = local.s.db_deletion_protect
}
