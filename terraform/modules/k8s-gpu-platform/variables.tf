variable "cluster_name" {
  description = "Name of the inference cluster, e.g. infer-a."
  type        = string
}

variable "site" {
  description = "Site code. Data residency label for tenant namespaces."
  type        = string
  validation {
    condition     = contains(["sin1", "maa1"], var.site)
    error_message = "site must be sin1 or maa1."
  }
}

variable "values_dir" {
  description = "Path to the kubernetes/ directory holding Helm values."
  type        = string
}

variable "chart_versions" {
  description = "Pinned Helm chart versions. Change only through a reviewed pull request."

  type = object({
    gpu_operator          = string
    network_operator      = string
    kueue                 = string
    kube_prometheus_stack = string
  })

  default = {
    gpu_operator          = "v26.7.3"
    network_operator      = "26.10.1"
    kueue                 = "0.21.2"
    kube_prometheus_stack = "96.7.0"
  }
}

variable "enable_network_operator" {
  description = "Install the NVIDIA Network Operator for RoCE storage networking."
  type        = bool
  default     = true
}
