output "chart_versions" {
  description = "Chart versions installed on this cluster."
  value       = var.chart_versions
}

output "namespaces" {
  description = "Platform namespaces created by this module."
  value       = { for k, ns in kubernetes_namespace_v1.platform : k => ns.metadata[0].name }
}
