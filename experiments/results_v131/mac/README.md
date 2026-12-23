# Results behind the Future Internet manuscript (macOS side)

Per-episode results and analysis scripts for the tables and figures of the manuscript. "Where" says if the file is in
this folder, in `experiments/windows/results/review/`, or in the sibling folders `../pc/` (Windows PC) and `../cloud/` (cloud runs).
Labels are those of the LaTeX source.

| Table, figure or section | Content | Where | File | Note |
|---|---|---|---|---|
| tab:main | all policies except MA-EFM-R no limit | `review/` | `../../windows/results/review/logs.csv` | return and latencies over measured windows (1-10 s) |
| tab:main | returns, cross-check | here | `campaign_v2.csv` | latency columns cover all windows, not only 1-10 s |
| tab:main | MA-EFM-R no limit (n=7, 900 s limit) | `../pc/exp7/` | `results/exp7/campaign_v3.csv` | campaign_v2.csv has the same policy without the time limit (n=10, -405.1) |
| tab:scen | returns, except FogR-L | here | `campaign_v2.csv` |  |
| tab:scen | FogR-L (identical to MAPPO 18 actions + limit) | here | `mappo_v2.csv` | rule itself: campaign_v3.csv on PC |
| tab:scen | latencies over measured windows quoted in the text, all scenarios | `../pc/exp7/` | `results/exp7/campaign_v3.csv` |  |
| tab:sweep | 3000 and 6000 MIPS | here | `campaign_v2.csv` | FogR-L: eval_distilled_weak.csv |
| tab:sweep | 3500, 4000, 4500 and 5000 MIPS, per episode | `../cloud/edge_mips_sweep.csv` |  | all six capacities, both rules, 10 seeds; script `../cloud/scripts/gate.py` (scenario `e<MIPS>`) |
| fig:sweep | plot script (values typed in) | here | `scripts/fig7_t.py` | data: see tab:sweep |
| tab:distill | MAPPO 9 actions, MAPPO 18 actions + limit | here | `mappo_v2.csv` |  |
| tab:distill | MA-EFM rule | here | `campaign_v2.csv` |  |
| tab:distill | FogR-L rule, main and weakedge | here | `eval_distilled_weak.csv` |  |
| tab:distill | FogR-L rule, bg0, bg0.8, dev2700, fastmob | `../pc/exp7/` | `results/exp7/campaign_v3.csv` |  |
| tab:seeds | seeds 1-4 (10 episodes) and seed 5 (6 episodes) | here | `eval_seeds_greedy.csv` |  |
| tab:seeds | seed 5, remaining 4 episodes; action logs of seeds 4 and 5 (51.7/48.3 %) | `../pc/seed4/`, `../pc/seed5/` |  | run on the PC on 23 Dec 2026 |
| tab:scale | 50 patients | `review/` | `../../windows/results/review/logs.csv` |  |
| tab:scale | 25 and 100 patients | `../pc/exp7/` | `results/exp7/scalability.csv` | also scalability_summary.csv |
| tab:physionet | rules and baselines except MA-EFM-R no limit | `review/` | `../../windows/results/review/logs.csv` |  |
| tab:physionet | returns, cross-check | here | `campaign_physionet5c.csv` |  |
| tab:physionet | MAPPO 9 actions, MAPPO 18 actions + limit | here | `mappo_physionet5c.csv` |  |
| tab:physionet | MA-EFM-R no limit (n=7) | `../pc/exp7/` | `results/exp7/campaign_v3.csv` |  |
| sec:physionet | MAPPO on raw labels and on 5% labels without clipping | here | `mappo_physionet.csv` | 5%: mappo_physionet5.csv |
| sec:physionet | rules on raw labels and on 5% labels without clipping | `../cloud/campaign_physionet_raw.csv` |  | 5% without clipping: `../cloud/campaign_physionet5_rescaled.csv`; FogR-L raw: `../cloud/fogR_physionet_raw.csv` |
| sec:physionet | 18-action retraining on MIT-BIH labels, greedy and sampled (-394.1, -318.2) | `../pc/mitbih_retrain/` | `results/cap_train_eval.csv` | also cap_train_eval_stochastic.csv and the action/tree .txt files |
| tab:ablation | variants | `review/` | `../../windows/results/review/ablation.csv` |  |
| tab:ablation | reference MA-EFM-R | here | `campaign_v2.csv` | MIT-BIH: campaign_physionet5c.csv |
| tab:fresh | all | `review/` | `../../windows/results/review/fresh.csv` |  |
| tab:deadline | all | `review/` | `../../windows/results/review/logs.csv` |  |
| tab:mob1 | all | `review/` | `../../windows/results/review/mob1.csv` |  |
| sec:conservation | 1540 episodes | `review/` | `../../windows/results/review/logs.csv` | also ablation.csv, fresh.csv, mob1.csv |
| sec:conservation | MA-EFM-R no limit, 4.1% routine windows unfinished | `../pc/exp7/routine_unfinished.py` (+ CSV) |  | one episode (main, seed 2002): 7,792 of 189,341 routine windows |
| sec:admission | fixed limit of five windows, weakedge (-198) | here | `campaign_v1.csv` | 4 episodes (2001-2004), whereas -177 is over 10; the scaled limit gives -170.6 on the same 4 |
| sec:admission | no limit, all scenarios with the 900 s limit | `../pc/exp7/` | `results/exp7/campaign_v3.csv` |  |
| Weak edge servers | offloading restricted to host utilization < 0.3 (-172.6, -139, -203) | `../cloud/gate_main.csv`, `../cloud/gate_weak*.csv` |  | script `../cloud/scripts/gate.py` |
| Statistical significance | Wilcoxon-Holm | `../pc/exp7/` | `results/exp7/wilcoxon.csv` | also wilcoxon_summary.txt, campaign_v3.csv and the SciPy version |
| sec:cost | decision cost | `../pc/exp7/` | `results/exp7/decision_cost.csv` |  |
| sec:setup | QMIX, three seeds | `../pc/exp7/` | `results/exp7/qmix_eval.csv` | also qmix_*_trees.txt |
| fig:train | test curves of the 11 runs | here | `fig4_training_curves.csv` | plot script in `../cloud/scripts/` (figs.py, fig4.py, fig6.py); extraction: experiments/mac/fig4_extract.py |
| fig:tree | tree and fidelity report | here | `trees/tree_fidelity_s1_4001_4010.txt` | plot: scripts/fig5_tree_greedy.py |
| sec:distill | 100,000 greedy decisions of seed 1 | here | `trees/raw_s1_177000_greedy_seeds4001_4010.csv.gz` |  |
| sec:distill | 18-action policy, trees and action counts | here | `trees/distill_weak_trees.txt` | raw decisions (distill_weak.npz) not included |
| sec:distill | retraining with the limit, 6 runs | here | `cap_train_eval.csv` | actions: trees/cap_train_*_trees.txt |
| What MARL learns | 18 actions without the limit (22 of 60 unfinished) | here | `mappo_v2.csv` | status column |
| fig:cdf | latency of every critical window | here | `fig6_critical_latency_main.csv.gz` | plot script in `../cloud/scripts/` (figs.py, fig4.py, fig6.py); data script: experiments/mac/fig6_critical_cdf.py |
| fig:heatmap | returns | here | `campaign_v2.csv` | FogR-L: mappo_v2.csv; plot script in `../cloud/scripts/` (figs.py, fig4.py, fig6.py) |
| fig:loop | drawing | here | `scripts/fig2_loop.py` | no data |
| fig:arch | drawing | not available yet |  | no data; source script not found, only the PDF |

## Notes

- `scripts/summarize.py` prints the mean and the 95% Student t half-width per scenario and policy from the CSV files.
- Latency columns ending in `_meas_ms` cover windows emitted between 1 and 10 s, as in the manuscript. The Mac files
  have no such columns: their latencies cover all windows of the episode, warm-up included.
- `ma_efm_routine` = MA-EFM-R, `ma_edge_followme` = MA-EFM, `fogR_local` = FogR-L, `+cap` = admission limit, `ca_nomig` = CA fixed host,
  `ma_efm_routine_q` = MA-EFM-R on demand, `mappo_s1_177000` = MAPPO with 9 actions, `mappo_routine_277800` = MAPPO with 18 actions.
- `eval_seeds_greedy.csv` had a repeated header line, removed here. `campaign_v1.csv` is the first campaign (fixed limit, 4 episodes).
- `checkpoint_evals/` and `eval_greedy_summary.csv` hold the checkpoint evaluations on seeds 2001-2004; pilot runs differ in reward and network settings.
- `scripts/tree_fidelity_4001.py`, `fig2_loop.py`, `fig5_tree_greedy.py` and `fig7_t.py` run from this folder. `eval_seeds_greedy.py`,
  `policy_analysis_greedy.py` and `run_tree_fidelity.sh` need the layout of `experiments/README.md` and the trained checkpoints.
- `SHA256SUMS` covers every other file of this folder.
