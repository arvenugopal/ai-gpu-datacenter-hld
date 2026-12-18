# Runbook: GPU XID errors

**Triggers**: `GpuXidError` alert, epilog drain reason "XID logged during job", `GpuTemperatureHigh`.

## 1. Identify

```bash
journalctl -k --since "-2h" | grep "NVRM: Xid"
nvidia-smi -q -d ECC,PAGE_RETIREMENT,ROW_REMAPPER,TEMPERATURE
dcgmi health --check --group 0
```

## 2. Classify

| XID | Usual meaning | Action |
|---|---|---|
| 13, 31, 43 | Application fault (bad memory access, kernel error) | Tell the tenant; resume the node if DCGM health passes |
| 48, 94 | ECC error, contained | Run DCGM diag level 3; resume if it passes |
| 63, 64 | Row remap pending or failed | Reset the GPU when idle to apply the remap; on failure follow node drain and RMA |
| 79 | GPU fell off the bus | Drain; power-cycle through the BMC; repeat once means RMA |
| 95 | Uncontained ECC error | Drain immediately; RMA after diag |
| Other | See NVIDIA's XID catalogue | Escalate to the platform on-call |

## 3. Act

```bash
# Slurm
scontrol update nodename=<node> state=drain reason="XID <n>, ticket <id>"
# Kubernetes
kubectl cordon <node> && kubectl drain <node> --ignore-daemonsets --delete-emptydir-data
dcgmi diag --run 3
```

## 4. Return to service

Only after DCGM diag level 3 passes and a two-node NCCL test reaches the baseline bus bandwidth:

```bash
scontrol update nodename=<node> state=resume
kubectl uncordon <node>
```

Record the XID, the GPU serial and the outcome in the ticket. Three XID drains on one GPU in 30
days means RMA even if diagnostics pass.
