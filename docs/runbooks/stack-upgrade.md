# Runbook: stack release upgrade and rollback

Scope: moving SU1 from one stack release to the next (KSA-DES-007 section 12), for example
26.4 to 27.1. A driver branch change uses the same steps with a 14-day canary.

Roles: infrastructure lead (node image, BCM), platform lead (charts, images), on-call
engineer (rollout batches). Change ticket opened and approved before step 3.

## 1. Prepare (platform lead)

1. Pull request that changes `su1/stack/stack-matrix.yaml`, `su1/stack/registry/images.txt`
   and, if charts move, `terraform/modules/k8s-gpu-platform/variables.tf`.
2. CI must pass, including `aidc stack-check`. Do not merge with a failing rule.
3. Run the mirror job: `mirror-images.sh images.txt images.lock`. Commit `images.lock`.

## 2. Build the node image (infrastructure lead, on the active BCM head node)

```bash
su1/stack/image/build-image.sh dgxos7-b200-r620-26.4 27.1
cmsh -c "softwareimage; list" | grep 27.1
```

The script stops if any version differs from the matrix. Keep the previous image.

## 3. Canary (7 days, 14 for a branch change)

Training canary, one DGX:

```bash
scontrol update nodename=dgx001 state=drain reason="stack 27.1 canary"
# wait until the node shows drained (running jobs finish)
cmsh -c "category; clone dgx-b200-train dgx-b200-train-canary; set softwareimage dgxos7-b200-r620-27.1; commit"
cmsh -c "device; use dgx001; set category dgx-b200-train-canary; commit; reboot dgx001"
ssh dgx001 'sudo /opt/ai-stack/node-acceptance.sh 3'
scontrol update nodename=dgx001 state=resume
```

Inference canary, one DGX:

```bash
kubectl drain dgx028 --ignore-daemonsets --delete-emptydir-data --timeout=30m
cmsh -c "category; clone dgx-b200-infer dgx-b200-infer-canary; set softwareimage dgxos7-b200-r620-27.1; commit"
cmsh -c "device; use dgx028; set category dgx-b200-infer-canary; commit; reboot dgx028"
ssh dgx028 'sudo /opt/ai-stack/node-acceptance.sh 3'
kubectl uncordon dgx028
```

If the release changes charts, apply them now with Terraform from the merged commit. The GPU
Operator does not touch the driver (driver.enabled=false), so a chart change restarts only the
Operator's pods.

## 4. Gate GS (end of canary)

| Check | Command or source | Pass |
|---|---|---|
| NCCL, 2 nodes incl. canary | `sbatch slurm/jobs/nccl-tests.sbatch` with `-w dgx001,dgx002` | Bus bandwidth at least 90% of baseline |
| Training | 70B reference step on 4 nodes incl. canary | MFU within 3% of the previous release |
| Serving | G1 load test against the canary's model copy | p95 time to first token within 10% |
| Faults | XID and Fabric Manager alerts for the canary over the canary period | None driver-related |

Record the results in the change ticket. Any failure: go to section 6.

## 5. Roll out

Training: batches of 4 DGX, each under a Slurm reservation that starts when the batch is due,
so running jobs finish first.

```bash
scontrol create reservation reservationname=stack-27.1-b1 nodes=dgx002,dgx003,dgx004,dgx005 \
  starttime=<window> duration=03:00:00 flags=maint,ignore_jobs users=root
cmsh -c "device; foreach -n dgx002..dgx005 (set category dgx-b200-train-canary); commit"
cmsh -c "device; reboot -n dgx002..dgx005"
pdsh -w dgx[002-005] 'sudo /opt/ai-stack/node-acceptance.sh 2'
```

When every training DGX is on the new image, set `dgx-b200-train` to the new image and move the
nodes back to it; delete the canary category. Inference DGX: one at a time with the steps of
section 3, so serving keeps at least three nodes.

## 6. Roll back

| What | How | Time |
|---|---|---|
| Node image | `cmsh -c "device; use <node>; set category dgx-b200-train; commit; reboot <node>"` (the category still points at the previous image until the rollout ends) | About 1 hour per batch with acceptance |
| Charts | Git revert of `variables.tf` and `terraform apply`, or `helm rollback <release> <revision> -n <namespace>` | Minutes |
| Containers | Git revert of `images.lock` and the manifests; Argo CD syncs | Minutes |
| Model | Git revert of `MODEL_VERSION` (R12) | Under 10 minutes |

After a rollback, open a problem ticket with the failing check and the node logs
(`nvidia-bug-report.sh`, `dcgmi diag -r 3` output, Fabric Manager log).
