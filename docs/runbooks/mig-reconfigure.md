# Runbook: Change a node's MIG layout

**When**: monthly quota review, or MIG queue wait time above target for a week.

1. Pick the layout from `kubernetes/gpu-operator/mig-parted-config.yaml`. To add a new layout,
   change that file in a pull request; CI checks it fits a B200.
2. Check the Kueue quotas still add up for the new slice counts
   (`kubernetes/kueue/flavors-and-queues.yaml`).
3. Cordon the node and wait for GPU pods to move or finish:

   ```bash
   kubectl cordon <node>
   kubectl drain <node> --ignore-daemonsets --delete-emptydir-data --pod-selector='!kestrel.ai/system'
   ```

4. Apply the layout:

   ```bash
   kubectl label node <node> nvidia.com/mig.config=<layout> --overwrite
   kubectl get node <node> -L nvidia.com/mig.config.state -w   # pending, then success
   ```

5. Confirm the new resources are advertised:

   ```bash
   kubectl describe node <node> | grep nvidia.com/mig-
   ```

6. Uncordon. If the state reaches `failed`, set the label back to the previous layout and open a
   ticket with the MIG Manager logs.

To move a node between pools, use `all-disabled` and change `kestrel.ai/gpu-pool` from `mig` to
`full` (or back).
