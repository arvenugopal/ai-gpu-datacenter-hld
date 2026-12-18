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
export NCCL_IB_HCA="=mlx5_0,mlx5_1,mlx5_2,mlx5_3,mlx5_4,mlx5_5,mlx5_6,mlx5_7"
srun --mpi=pmix all_reduce_perf -b 8M -e 16G -f 2 -g 1
