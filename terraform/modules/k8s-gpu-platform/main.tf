locals {
  namespaces = {
    gpu_operator     = "gpu-operator"
    network_operator = "nvidia-network-operator"
    kueue            = "kueue-system"
    monitoring       = "monitoring"
  }
  common_labels = {
    "kestrel.ai/cluster"           = var.cluster_name
    "kestrel.ai/site"              = var.site
    "app.kubernetes.io/managed-by" = "terraform"
  }
}

resource "kubernetes_namespace_v1" "platform" {
  for_each = local.namespaces
  metadata {
    name   = each.value
    labels = local.common_labels
  }
}

# Monitoring goes first so the DCGM exporter ServiceMonitor CRD exists.
resource "helm_release" "kube_prometheus_stack" {
  name       = "kube-prometheus-stack"
  repository = "https://prometheus-community.github.io/helm-charts"
  chart      = "kube-prometheus-stack"
  version    = var.chart_versions.kube_prometheus_stack
  namespace  = kubernetes_namespace_v1.platform["monitoring"].metadata[0].name
  values     = [file("${var.values_dir}/monitoring/kube-prometheus-stack-values.yaml")]
  atomic     = true
  timeout    = 900
}

resource "kubernetes_config_map_v1" "mig_parted" {
  metadata {
    name      = "kestrel-mig-parted-config"
    namespace = kubernetes_namespace_v1.platform["gpu_operator"].metadata[0].name
    labels    = local.common_labels
  }
  data = {
    "config.yaml" = yamldecode(file("${var.values_dir}/gpu-operator/mig-parted-config.yaml")).data["config.yaml"]
  }
}

resource "helm_release" "gpu_operator" {
  name       = "gpu-operator"
  repository = "https://helm.ngc.nvidia.com/nvidia"
  chart      = "gpu-operator"
  version    = var.chart_versions.gpu_operator
  namespace  = kubernetes_namespace_v1.platform["gpu_operator"].metadata[0].name
  values     = [file("${var.values_dir}/gpu-operator/values.yaml")]
  atomic     = true
  timeout    = 1800

  depends_on = [helm_release.kube_prometheus_stack, kubernetes_config_map_v1.mig_parted]
}

resource "helm_release" "network_operator" {
  count      = var.enable_network_operator ? 1 : 0
  name       = "network-operator"
  repository = "https://helm.ngc.nvidia.com/nvidia"
  chart      = "network-operator"
  version    = var.chart_versions.network_operator
  namespace  = kubernetes_namespace_v1.platform["network_operator"].metadata[0].name
  values     = [file("${var.values_dir}/network-operator/values.yaml")]
  atomic     = true
  timeout    = 1200
}

resource "helm_release" "kueue" {
  name      = "kueue"
  chart     = "oci://registry.k8s.io/kueue/charts/kueue"
  version   = var.chart_versions.kueue
  namespace = kubernetes_namespace_v1.platform["kueue"].metadata[0].name
  atomic    = true
  timeout   = 600
}
