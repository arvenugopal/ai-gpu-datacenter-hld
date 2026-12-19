"""Software stack rules for SU1 (KSA-DES-007 section 5).

`aidc stack-check` loads su1/stack/stack-matrix.yaml and checks it, and the files that carry its
versions, against the rules in the design. Each check returns (name, passed, detail).
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import yaml

from aidc import su

MATRIX = Path("su1/stack/stack-matrix.yaml")

# Files that put software on nodes or into the clusters. Prose documents are not scanned: they
# may quote an old version on purpose, for example in a corrections table.
APPLIED_DIRS = ("kubernetes", "su1", "terraform", "slurm")
APPLIED_SUFFIXES = {".yaml", ".yml", ".tf", ".sh", ".sbatch", ".env", ".conf", ".cmsh", ".container"}
ALERT_DIRS = ("kubernetes/monitoring", "su1/monitoring")


def load(root: Path) -> dict:
    return yaml.safe_load((root / MATRIX).read_text(encoding="utf-8"))


def _month(value: str) -> date:
    year, month = (int(x) for x in value.split("-")[:2])
    return date(year, month, 1)


def months_between(start: str, end: str) -> int:
    a, b = _month(start), _month(end)
    return (b.year - a.year) * 12 + (b.month - a.month)


def _branch_number(branch: str) -> int:
    return int(branch.lstrip("Rr"))


def _cuda(value: str) -> tuple[int, int]:
    major, minor = value.split(".")[:2]
    return int(major), int(minor)


def _applied_files(root: Path):
    for top in APPLIED_DIRS:
        base = root / top
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file() and path.suffix in APPLIED_SUFFIXES and path != root / MATRIX:
                yield path


def branch_support(driver: dict, planning: dict) -> tuple[bool, str]:
    months = months_between(planning["service_start"], driver["end_of_life"])
    need = planning["min_branch_support_after_service_months"]
    ok = months >= need
    return ok, (
        f"{driver['branch']} {driver['version']} supported {months} months after service start "
        f"{planning['service_start']} (need {need})"
    )


def container_cuda(driver: dict, containers: list[dict]) -> list[tuple[str, bool, str]]:
    results = []
    dmaj, dmin = _cuda(driver["max_cuda"])
    for c in containers:
        if not c.get("cuda"):
            note = "CUDA level not published; NIM checks the driver at start"
            results.append((f"cuda {c['name']}", True, note))
            continue
        cmaj, cmin = _cuda(c["cuda"])
        if cmaj != dmaj:
            results.append((f"cuda {c['name']}", False, f"CUDA {c['cuda']} needs a CUDA {cmaj} driver"))
        elif cmin > dmin:
            results.append(
                (
                    f"cuda {c['name']}",
                    False,
                    f"CUDA {c['cuda']} newer than {driver['branch']} ({driver['max_cuda']}); "
                    "runs only under minor-version compatibility",
                )
            )
        else:
            results.append((f"cuda {c['name']}", True, f"CUDA {c['cuda']} native on {driver['branch']}"))
    return results


def find_out_of_support_pins(root: Path, branches: list[dict]) -> list[str]:
    hits = []
    for entry in branches:
        number = _branch_number(entry["branch"])
        pattern = re.compile(rf"\b(R{number}\b|{number}\.\d+\.\d+)")
        for path in _applied_files(root):
            for n, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                if pattern.search(line):
                    hits.append(f"{path.relative_to(root)}:{n}: {entry['branch']}")
    return hits


def find_images(root: Path, images: list[str]) -> list[str]:
    hits = []
    for path in _applied_files(root):
        text = path.read_text(encoding="utf-8", errors="ignore")
        for image in images:
            if image + "@" in text or image + ":" in text:
                hits.append(f"{path.relative_to(root)}: {image}")
    return hits


def find_renamed(text: str, metrics: dict[str, str], labels: dict[str, str]) -> list[str]:
    found = []
    for old in metrics:
        if re.search(rf"\b{re.escape(old)}\b(?!_)", text):
            found.append(old)
    for old in labels:
        if re.search(rf"(labels\.{old}\b|by \({old}\)|\b{old}=)", text):
            found.append(f"label {old}")
    return found


def parse_env(text: str) -> dict[str, str]:
    env = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.removeprefix("export ").partition("=")
        env[key.strip()] = value.strip().strip('"')
    return env


def rail_hcas() -> list[str]:
    return [rdma for _rail, _gpu, _osfp, _ifname, rdma in su.DGX_RAIL_PORTS]


def hca_list(value: str) -> list[str]:
    return [x for x in value.lstrip("=^").split(",") if x]


def stack_checks(root: Path) -> list[tuple[str, bool, str]]:
    m = load(root)
    out: list[tuple[str, bool, str]] = []

    ok, detail = branch_support(m["driver"], m["planning"])
    out.append(("driver branch support window", ok, detail))
    bad = [b["branch"] for b in m["branches_out_of_support"] if b["branch"] == m["driver"]["branch"]]
    out.append(("driver branch in support", not bad, f"{m['driver']['branch']} pinned"))

    out.extend(container_cuda(m["driver"], m["containers"]))

    dyn = m["phase2"]["dynamo"]
    ok = _branch_number(m["driver"]["branch"]) >= _branch_number(dyn["min_driver_branch"])
    out.append(("phase 2 Dynamo driver", ok, f"Dynamo {dyn['version']} needs {dyn['min_driver_branch']}+"))

    d = m["dcgm"]
    ok = d["host_version"] in d["exporter_tested_with"]
    detail = f"host {d['host_version']}, exporter {d['exporter_version']}"
    out.append(("DCGM host engine matches exporter", ok, detail))

    hits = find_out_of_support_pins(root, m["branches_out_of_support"])
    out.append(("no out-of-support driver pinned", not hits, "; ".join(hits) or "none in applied files"))

    hits = find_images(root, [x["image"] for x in m["not_allowed"]])
    out.append(("no end-of-support images", not hits, "; ".join(hits) or "none"))

    alert_hits = []
    for top in ALERT_DIRS:
        for path in sorted((root / top).glob("*.y*ml")):
            text = path.read_text(encoding="utf-8")
            for name in find_renamed(text, m["renamed_metrics"], m["renamed_labels"]):
                alert_hits.append(f"{path.relative_to(root)}: {name}")
    out.append(("alerts use DCGM exporter 4.9 names", not alert_hits, "; ".join(alert_hits) or "ok"))

    rails = rail_hcas()
    env = parse_env((root / m["nccl"]["env_file"]).read_text(encoding="utf-8"))
    got = hca_list(env.get("NCCL_IB_HCA", ""))
    out.append(("NCCL_IB_HCA is the 8 compute rails", got == rails, ",".join(got)))
    wrong = []
    for path in sorted((root / "slurm").rglob("*.sbatch")) + sorted((root / "su1").rglob("*.sbatch")):
        for line in path.read_text(encoding="utf-8").splitlines():
            mm = re.search(r"NCCL_IB_HCA=\"?([^\"\s]+)", line)
            if mm and hca_list(mm.group(1)) != rails:
                wrong.append(str(path.relative_to(root)))
    out.append(("batch scripts use the compute rails", not wrong, ", ".join(wrong) or "ok"))

    values = yaml.safe_load((root / "kubernetes/gpu-operator/values.yaml").read_text(encoding="utf-8"))
    flags = {k: values[k]["enabled"] for k in ("driver", "toolkit", "dcgm")}
    out.append(
        (
            "GPU Operator leaves driver, toolkit and DCGM to the image",
            not any(flags.values()),
            ", ".join(f"{k}={v}" for k, v in flags.items()),
        )
    )

    tf = (root / "terraform/modules/k8s-gpu-platform/variables.tf").read_text(encoding="utf-8")
    charts = m["kubernetes"]["charts"]
    for key, tf_key in (("gpu_operator", "gpu_operator"), ("kueue", "kueue")):
        mm = re.search(rf'{tf_key}\s*=\s*"([^"]+)"', tf)
        ok = bool(mm) and mm.group(1) == charts[key]
        detail = f"terraform {mm.group(1) if mm else '?'}, matrix {charts[key]}"
        out.append((f"Terraform pins {key}", ok, detail))
    return out
