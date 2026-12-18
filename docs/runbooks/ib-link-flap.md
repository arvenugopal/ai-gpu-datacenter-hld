# Runbook: InfiniBand link flap or degraded rail

**Triggers**: UFM link-down or rising symbol-error alarm; prolog drain "n/8 IB rails active".

## 1. Find the port

```bash
ibstat                       # on the node: state and rate per mlx5 device
mlxlink -d mlx5_<n> -m       # eye, FEC and error counters
```

In UFM, open the port's history: link-down count, symbol errors, effective BER.

## 2. Decide

| Symptom | Likely cause | Action |
|---|---|---|
| Errors on one node port only | Transceiver or cable | Drain node, reseat both ends, then replace cable or optic |
| Errors on many ports of one leaf | Leaf switch | Raise vendor case; UFM reroutes, jobs keep running on remaining paths |
| Link up at lower rate | Bad optic or cable | Replace; never return a rail below 400G to service |

## 3. Act

1. Drain the node so no new job lands on it (`scontrol update ... state=drain`).
2. Let the running job finish or requeue it from its last checkpoint if it is stuck.
3. Replace the part, then confirm in UFM: port Active, 400G, no new symbol errors for 15 minutes.
4. Run `slurm/jobs/nccl-tests.sbatch` on the node and a neighbour; compare with the baseline.
5. Resume the node.

## Notes

- Rails map 1:1 to GPUs. One down rail slows every collective the node joins; do not run
  multi-node jobs on a node with a down rail.
- Keep spare optics and cables on site: at least 2% of each type.
