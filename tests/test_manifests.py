"""Static checks on the Kubernetes, Slurm and Terraform files (no cluster needed)."""

import re
from pathlib import Path

import hcl2
import pytest
import yaml

# B200 MIG profiles: name -> (max instances per GPU, compute slices, memory GB).
B200_MIG = {
    "1g.23gb": (7, 1, 23),
    "1g.45gb": (4, 1, 45),
    "2g.45gb": (3, 2, 45),
    "3g.90gb": (2, 3, 90),
    "4g.90gb": (1, 4, 90),
    "7g.180gb": (1, 7, 180),
}


def _yaml_files(root: Path):
    return sorted(p for p in root.rglob("*.y*ml") if ".git" not in p.parts)


def test_every_yaml_file_parses(root):
    files = _yaml_files(root)
    assert files
    for path in files:
        list(yaml.safe_load_all(path.read_text()))


def _mig_configs(root):
    cm = yaml.safe_load((root / "kubernetes/gpu-operator/mig-parted-config.yaml").read_text())
    return yaml.safe_load(cm["data"]["config.yaml"])["mig-configs"]


def test_mig_layouts_fit_a_b200(root):
    for name, entries in _mig_configs(root).items():
        covered: set[int] = set()
        for entry in entries:
            devices = entry["devices"]
            ids = set(range(8)) if devices == "all" else set(devices)
            assert not covered & ids, f"{name}: GPU listed twice"
            covered |= ids
            if not entry["mig-enabled"]:
                continue
            slices = memory = 0
            for profile, count in entry["mig-devices"].items():
                assert profile in B200_MIG, f"{name}: {profile} is not a B200 profile"
                max_count, g, mem = B200_MIG[profile]
                assert count <= max_count, f"{name}: too many {profile}"
                slices += g * count
                memory += mem * count
            assert slices <= 7 and memory <= 180, f"{name}: layout exceeds one GPU"


def test_gpu_operator_uses_mixed_strategy_and_custom_config(root):
    values = yaml.safe_load((root / "kubernetes/gpu-operator/values.yaml").read_text())
    assert values["mig"]["strategy"] == "mixed"
    assert values["migManager"]["config"]["name"] == "kestrel-mig-parted-config"
    assert values["migManager"]["config"]["default"] in _mig_configs(root)


def test_kueue_mig_resources_exist_in_layouts(root):
    profiles = {
        p for entries in _mig_configs(root).values() for e in entries for p in e.get("mig-devices", {})
    }
    docs = yaml.safe_load_all((root / "kubernetes/kueue/flavors-and-queues.yaml").read_text())
    for doc in docs:
        if doc["kind"] != "ClusterQueue":
            continue
        for group in doc["spec"]["resourceGroups"]:
            for res in group["coveredResources"]:
                if res.startswith("nvidia.com/mig-"):
                    assert res.removeprefix("nvidia.com/mig-") in profiles


def test_tenant_namespace_is_locked_down(root):
    docs = list(yaml.safe_load_all((root / "kubernetes/security/tenant-namespace.yaml").read_text()))
    ns = next(d for d in docs if d["kind"] == "Namespace")
    assert ns["metadata"]["labels"]["pod-security.kubernetes.io/enforce"] == "restricted"
    deny = next(d for d in docs if d["metadata"]["name"] == "default-deny")
    assert deny["spec"]["podSelector"] == {}
    assert set(deny["spec"]["policyTypes"]) == {"Ingress", "Egress"}


def test_alerts_reference_existing_runbooks(root):
    rules = yaml.safe_load((root / "kubernetes/monitoring/dcgm-alerts.yaml").read_text())
    for group in rules["spec"]["groups"]:
        for rule in group["rules"]:
            runbook = rule.get("annotations", {}).get("runbook")
            if runbook:
                assert (root / runbook).exists(), runbook


@pytest.mark.parametrize("tf", ["modules", "envs"])
def test_terraform_parses(root, tf):
    files = list((root / "terraform" / tf).rglob("*.tf"))
    assert files
    for path in files:
        with path.open() as fh:
            hcl2.load(fh)


def test_chart_versions_pinned_and_documented(root):
    with (root / "terraform/modules/k8s-gpu-platform/variables.tf").open() as fh:
        variables = hcl2.load(fh)["variable"]
    pins = next(v for item in variables for k, v in item.items() if k.strip('"') == "chart_versions")
    hld = (root / "docs/HLD.md").read_text()
    for version in (str(x).strip('"') for k, x in pins["default"].items() if not k.startswith("__")):
        assert re.fullmatch(r"v?\d+\.\d+\.\d+", version)
        assert version in hld, f"{version} missing from the HLD version table"


def test_nccl_uses_every_compute_rail(root, design):
    rails = design.platforms["dgx-b200"].compute_nics
    text = (root / "slurm/jobs/llm-pretrain.sbatch").read_text()
    hcas = re.search(r'NCCL_IB_HCA="=([^"]+)"', text).group(1).split(",")
    assert len(hcas) == rails


def test_pretrain_job_uses_whole_pod(root, design):
    text = (root / "slurm/jobs/llm-pretrain.sbatch").read_text()
    nodes = int(re.search(r"#SBATCH --nodes=(\d+)", text).group(1))
    assert nodes == design.cluster("train-a").nodes


def test_slurm_conf_includes_generated_nodes(root):
    text = (root / "slurm/slurm.conf").read_text()
    assert "Include /etc/slurm/nodes.conf" in text
    assert "TopologyPlugin=topology/tree" in text
