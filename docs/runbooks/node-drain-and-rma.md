# Runbook: Node drain and hardware replacement (RMA)

**Triggers**: `GpuRowRemapFailure`, `GpuMissing`, repeated XID, failed DCGM diag level 3, PSU or
fan failure from the BMC.

1. **Drain**: Slurm `scontrol update nodename=<node> state=drain reason="RMA <ticket>"`;
   Kubernetes `kubectl cordon` and `kubectl drain`. Running training jobs requeue from their last
   checkpoint; inference replicas move to the N+1 node.
2. **Collect evidence**: `nvidia-bug-report.sh`, DCGM diag level 3 log, BMC event log, GPU and
   node serial numbers.
3. **Open the vendor case** with the evidence. Target: parts on site within 4 business hours.
4. **Replace** under the site's change process. Update the asset record (rack, U, serials).
5. **Burn-in** before return: DCGM diag level 3, a 30-minute GPU stress run, NCCL test with a
   neighbour, IB rail check.
6. **Return to service** and close the ticket with the root cause.

If the node is one of the six full-GPU inference nodes in SIN1, the cluster runs without spare
capacity until it returns. Page the capacity owner if a second node fails.
