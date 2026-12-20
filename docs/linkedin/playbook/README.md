# LinkedIn post: my AI data center playbook

Venugopal A.R. · December 2026

Images to attach, in this order: `pbk-02-cost-per-gpu-hour.png`, `pbk-03-rack-feed.png`,
`pbk-01-plays.png`. They are drawn by `tools/playbook_figures.py` from the numbers in the HLD.

## Post

Aung Tun's AI Data Center Playbook covers the facility: power, cooling, controls, compliance and the market. It made me ask what the same playbook looks like from the other side of the contract.

Most architects will never build a data center. They rent a hall, and someone asks them for a cost, a date and a design they can sign.

So I wrote my own playbook from that seat. Twelve plays, in the order I take the decisions, with the numbers from my own reference design: 31 DGX B200 systems, 248 GPUs, one Singapore colocation hall.

Five things from it:

1. Decide build or rent first. My design costs USD 6.67 per GPU-hour at 70% utilisation. The cheapest on-demand B200 price I found was 6.25. Owning only wins above about 75% utilisation for four years.

2. Size from the workload. A 70B model on 1T tokens finishes in about 14 days at FP8 on 27 systems. At BF16 it takes about 29 days and misses the deadline. So FP8 became a requirement.

3. Check the feed as well as the rack. Two DGX per rack is 28.6 kW. With 2N power one PDU must carry all of it. A 32 A PDU carries about 17.7 kW. Every rack needs 63 A.

4. Pin versions against support dates. My own review found the driver branch, a 70B NIM and NeMo Microservices already at end of support. None of them would have failed a test on day one.

5. Get the support terms in writing. Running Kubernetes in place of Slurm moves a SuperPOD to different support terms. Licensing AI Enterprise on the 32 inference GPUs only saves about USD 0.97M a year.

The playbook ends with a 16-question checklist for the purchase order and a table of the mistakes my reviews caught.

Nothing here is deployed. Every number is sourced or marked as an assumption.

Playbook: https://github.com/arvenugopal/ai-gpu-datacenter-hld/blob/main/docs/PLAYBOOK.md

Thank you Aung Tun for the idea.

#AIInfrastructure #DataCenter #NVIDIA #GPU #Singapore
