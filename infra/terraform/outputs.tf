output "environment" {
  value = local.env
}

output "vpc_id" {
  value = module.vpc.vpc_id
}

output "eks_cluster_name" {
  value = module.eks.cluster_name
}

output "eks_cluster_endpoint" {
  value = module.eks.cluster_endpoint
}

output "eks_oidc_provider_arn" {
  description = "Для IAM-ролей сервісних облікових записів (IRSA), зокрема External Secrets Operator"
  value       = module.eks.oidc_provider_arn
}

output "rds_endpoint" {
  value = module.rds.endpoint
}

output "rds_master_user_secret_arn" {
  description = "Секрет AWS Secrets Manager з паролем PostgreSQL (джерело для ExternalSecret у prod)"
  value       = module.rds.master_user_secret_arn
}
