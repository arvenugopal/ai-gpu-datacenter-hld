terraform {
  required_version = ">= 1.6"
  required_providers {
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.17"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.38"
    }
  }
  # State lives in the site's own object store so it never leaves the country.
  backend "s3" {}
}

variable "kubeconfig_path" {
  description = "Kubeconfig for the infer-a cluster. Supplied by the pipeline, never committed."
  type        = string
  default     = "~/.kube/sin1-infer-a"
}

provider "kubernetes" {
  config_path = var.kubeconfig_path
}

provider "helm" {
  kubernetes {
    config_path = var.kubeconfig_path
  }
}

module "gpu_platform" {
  source       = "../../modules/k8s-gpu-platform"
  cluster_name = "infer-a"
  site         = "sin1"
  values_dir   = "${path.module}/../../../kubernetes"
}

output "chart_versions" {
  value = module.gpu_platform.chart_versions
}
