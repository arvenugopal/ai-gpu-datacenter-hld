# Runbook: Training job fails to resume from checkpoint

**Triggers**: requeued job fails at start, tenant reports loss divergence after resume.

1. Find the job and its checkpoint directory: `sacct -j <job> -o JobID,State,ExitCode,NodeList`
   and `/pfs/tenants/<account>/checkpoints/<job-name>`.
2. Check the latest checkpoint is complete: the trainer writes a completion marker after all ranks
   finish. A checkpoint without the marker is partial; delete it or move it aside.
3. Check the file system: free space and quota (the file system quota tool for `/pfs/tenants/<account>`), and any storage target
   errors in the storage console.
4. Resume from the previous complete checkpoint by restarting the job; `--resume-latest` picks the
   newest complete one.
5. If the parallel file system copy is damaged, restore the newest archived checkpoint from object
   storage (every sixth checkpoint) into the job directory and resume.
6. Record lost GPU-hours against the goodput target.
