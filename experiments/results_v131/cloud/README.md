# Cloud-side results (v1.3.1)

Per-episode results computed in the cloud environment (same simulator, seeds 2001-2010 unless noted). Columns follow `tests/campaign_mobile.py` episode metrics.

| File | Paper item | Content |
|---|---|---|
| edge_mips_sweep.csv | Table "rw2 return versus edge-server capacity", figure of the meta-rule crossover | MA-EFM-R (efmR) and FogR-L at 3000-6000 MIPS edge servers, 10 seeds each |
| gate_main.csv, gate_weak.csv, gate_weak2.csv, gate_q.csv | Weak-edge study (host-utilization and queue gating of routine offloading) | efmR_u0.3/u0.5/u0.7, efmR_q* variants in main and weakedge |
| fogR_rules_cloud.csv | FogR-L rule reproduction of the 18-action MAPPO policy | fogR_local and variants per scenario |
| campaign_physionet_raw.csv, fogR_physionet_raw.csv | MIT-BIH labels without rescaling (saturation of every policy) | raw beat labels, 10.3% abnormal |
| campaign_physionet5_rescaled.csv | MIT-BIH labels rescaled to a 5% mean without clipping (still saturates) | |

Figure scripts (`scripts/figs.py`, `fig4.py`, `fig6.py`, run from `scripts/`, write to `scripts/figures/`) use the inputs in `figdata/` and `edge_mips_sweep.csv`.

Scripts (`scripts/`): `gate.py` (gating study and edge-capacity sweep: scenario `e<MIPS>`), `diag.py` (per-server diagnostics), `mk_mitdb.py` (builds `dataset/mitdb_abnormal_beats.txt` from the MIT-BIH annotations with `wfdb`). Set `EHEALTHFOG_REPO` to the repository root if the scripts are moved.
