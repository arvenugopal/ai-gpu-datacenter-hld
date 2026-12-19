#!/usr/bin/env bash
#SBATCH --job-name=nccl-allreduce
#SBATCH --partition=debug
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=8
#SBATCH --gpus-per-node=8
#SBATCH --exclusive
#SBATCH --time=00:30:00
# Acceptance test: all-reduce bus bandwidth across two nodes over the IB rails.
# Run on every new node pair at handover and after any fabric change.
set -euo pipefail
# The 8 compute rails of a DGX B200 (LLD 6.2). mlx5_0 to mlx5_3 are not compute rails.
export NCCL_IB_HCA="=mlx5_4,mlx5_7,mlx5_8,mlx5_9,mlx5_10,mlx5_13,mlx5_14,mlx5_15"
srun --mpi=pmix all_reduce_perf -b 8M -e 16G -f 2 -g 1
