# Runbook: InfiniBand partition left behind after a job

**Triggers**: node drained with the reason "ib-pkey cleanup failed job <id>"; a job fails in
the TaskProlog with "partition ... not found"; UFM shows a node in a tenant partition with no
running job.

Each training job's nodes join the tenant's PKey when the job starts and leave it when the job
ends (`slurm/ctld.d/ib-pkey.sh`). If the removal fails, the node is drained so that no other
tenant's job can land on it while it is still in the first tenant's partition.

## 1. Check

```bash
scontrol show node <node> | grep -i reason
squeue -w <node>                     # must be empty before cleanup
```

In UFM, open the partition for the tenant and confirm the node's GUIDs are still members.
Check the controller log: `journalctl -t ib-pkey | grep <job id>`.

## 2. Clean up

1. Remove the node's ports from the tenant partition in UFM (UI, or the same REST call the
   epilog makes, run as the slurm user on the controller).
2. Check on the node that the tenant PKey is gone from
   `/sys/class/infiniband/mlx5_*/ports/1/pkeys/*`.
3. Resume the node: `scontrol update nodename=<node> state=resume`.

## 3. Find the cause

| Cause | Fix |
|---|---|
| UFM API timed out or UFM failover during the epilog | Check UFM HA state; no further action if it recovered |
| Credentials in `/etc/slurm/ufm.netrc` rotated | Update the netrc on both controllers through the secrets manager |
| PKey missing from `slurm/ib-pkeys.csv` for a new tenant | Add the row through a pull request, regenerate and deploy |

A node must never return to service while it is still in another tenant's partition. If the
partition cannot be cleaned, keep the node drained and raise a severity 2 incident.
