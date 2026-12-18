# Runbook: Firmware and driver upgrade

**When**: monthly maintenance window, or a vendor security advisory.

1. **Bundle**: take the matching set from the vendor release (BMC, BIOS, GPU and NVSwitch
   firmware, ConnectX and BlueField firmware, driver, DOCA). Verify checksums. Never mix versions
   from different bundles on one node.
2. **Stage**: upgrade one training node and one inference node first. Run DCGM diag level 3, the
   NCCL test and a storage read test.
3. **Roll out by rack**: drain a rack, upgrade, burn in, resume. For Slurm, use a maintenance
   reservation (`scontrol create reservation ... flags=maint`) so jobs finish before the rack drains.
4. **Kubernetes driver upgrades** go through the GPU Operator upgrade policy (one node at a time,
   drain enabled), set in `kubernetes/gpu-operator/values.yaml`.
5. **Switches**: upgrade one leaf at a time; UFM reroutes around it. Upgrade spines only when no
   multi-SU job runs.
6. **Record** the new versions in the asset inventory and the HLD version table.
