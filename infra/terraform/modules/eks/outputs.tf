output "cluster_name" {
  value = aws_eks_cluster.this.name
}

output "cluster_endpoint" {
  value = aws_eks_cluster.this.endpoint
}

output "cluster_security_group_id" {
  description = "Група безпеки, яку EKS призначає вузлам і площині керування"
  value       = aws_eks_cluster.this.vpc_config[0].cluster_security_group_id
}

output "oidc_provider_arn" {
  value = aws_iam_openid_connect_provider.this.arn
}

output "node_role_arn" {
  value = aws_iam_role.node.arn
}

output "cluster_arn" {
  value = aws_eks_cluster.this.arn
}

output "oidc_provider_url" {
  description = "Адреса видавця OIDC без https:// (для умов довіри IRSA)"
  value       = replace(aws_iam_openid_connect_provider.this.url, "https://", "")
}
