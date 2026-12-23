# Windows PC results behind the Future Internet manuscript (v1.3.1)

Per-episode results produced on the Windows PC (Intel i7-4770, Java 21, Python 3.13.17). Same simulator as release
v1.3.0; evaluation seeds 2001-2010 (`fresh_extra/`: 3001-3010). Table and section labels are those of the LaTeX source, as in `../mac/README.md`.

**SciPy version of the Wilcoxon tests: 1.18.1** (with NumPy 2.5.5, pandas 3.1.2, scikit-learn 1.10.0, PyTorch 2.16.0+cpu).
SciPy was installed on 16 Dec 2026, before the tests of 17 Dec 2026, and the environment still has that version.
On 23 Dec 2026 `wilcoxon.csv`, `wilcoxon_summary.txt`, `campaign_v3_means.csv` and `scalability_summary.csv` were
recomputed from the per-episode files and came out byte-identical.

## Paper item to file

| Table or section | Content | File | Produced by |
|---|---|---|---|
| tab:main, tab:physionet | MA-EFM-R no limit (7 episodes finish, 3 reach the 900 s limit) | `exp7/campaign_v3.csv` | W `exp7/campaign_mobile_v3.py` |
| tab:scen | latencies over measured windows, all scenarios; FogR-L rule | `exp7/campaign_v3.csv`, `exp7/campaign_v3_means.csv` | W `exp7/campaign_mobile_v3.py`, `exp7/campaign_means.py` |
| tab:distill | FogR-L rule, all scenarios | `exp7/campaign_v3.csv` | same |
| sec:admission | MA-EFM-R no limit, all scenarios (24 timeouts in 70 episodes) | `exp7/campaign_v3.csv` | same |
| sec:conservation | MA-EFM-R no limit, routine windows unfinished (4.1%) | `exp7/routine_unfinished.csv` | `exp7/routine_unfinished.py`, see below |
| tab:scale | 25 and 100 patients; summary with 50 | `exp7/scalability.csv`, `exp7/scalability_summary.csv` | W `exp7/campaign_mobile_v3.py`, `exp7/summarize_scalability.py` |
| Statistical significance | paired Wilcoxon, Holm correction | `exp7/wilcoxon.csv`, `exp7/wilcoxon_summary.txt` | W `exp7/wilcoxon.py` |
| sec:cost | decision cost of the rule and the MAPPO network | `exp7/decision_cost.csv` | W `exp7/decision_cost.py` |
| sec:setup | QMIX, three seeds (last checkpoint; also steps 75200 and 100200 of seed 2) | `exp7/qmix_eval.csv`, `exp7/qmix_*_trees.txt` | W `exp7/train_qmix_one.ps1`, `exp7/qmix_eval.py` |
| sec:physionet | 18-action MAPPO retrained on MIT-BIH labels, greedy (-394.1) | `mitbih_retrain/cap_train_eval.csv`, `*_trees.txt` | W `train_one.ps1`, `cap_train_eval_step.py`; `experiments/mac/cap_train_eval.py` |
| sec:physionet | same policies, sampled actions (-318.2 is seed 2, step 51000) | `mitbih_retrain/cap_train_eval_stochastic.csv`, `*_stochastic_actions.txt` | W `cap_train_eval_stochastic.py` |
| tab:seeds | seeds 4 and 5, 10 greedy episodes each | `seed4/seed4_greedy.csv`, `seed5/seed5_greedy.csv` | `seed<k>/eval_seed<k>.py` |
| tab:seeds | actions of seeds 4 and 5 (seed 4: 51.7% host, 48.3% device) | `seed<k>/actions_summary.csv` | `seed<k>/analyze_actions.py` |
| tab:seeds | seed 4 against seed 5, decision by decision | `seed4/compare_seed5.csv`, `.txt` | `seed4/compare_seed5.py` |
| rule thresholds | tree thresholds (0.519, 0.024) against the simplified rule (D/2, no migration running) | `thresholds/thresholds.csv`, `thresholds_summary.csv` | `thresholds/thresholds.py`, `summarize.py` |
| tab:main, tab:physionet, tab:ablation, tab:fresh, tab:deadline, tab:mob1 | review campaign | `../../windows/results/review/*.csv` (not copied here) | W `review/campaign_review.py` |
| tab:fresh | three extra policies (`host_followme`, `ca_followme`, `ca_followme_R+cap`) on seeds 3001-3010, 7 scenarios, 210 episodes; summary next to MA-EFM-R and FogR-L of `fresh.csv` | `fresh_extra/fresh_extra.csv`, `fresh_extra/fresh_extra_summary.csv`, `.md` | `fresh_extra/run_fresh_extra.ps1` (calls W `review/campaign_review.py`), `fresh_extra/summary.py` |

"W" = `experiments/windows/win/`: those scripts were already in the repository and are not copied here.

## The 4.1% of unfinished routine windows

It is **one episode**: scenario main, seed 2002, 7,792 of 189,341 measured routine windows unfinished (4.12%). In the
other 6 main episodes that finish, every routine window completes, so the mean over the 7 is 0.59%. The other 3 main
episodes reach the 900 s limit and have no counts. The largest share in any scenario is 11.28% (weakedge, seed 2007).

`campaign_v3.csv` does not count generated windows; `routine_unfinished.py` takes them from the other policies of the
same scenario and seed, and checks them against the simulator counters of the review campaign (20 of 20 equal).

## Notes

- Policy names: `ma_efm_routine` = MA-EFM-R, `ma_edge_followme` = MA-EFM, `fogR_local` = FogR-L, `+cap` = admission limit.
- `status` = `timeout (saturated)`: the episode passed 900 s of wall time and has no metrics.
- `seed<k>/actions/<episode>.npz`: `obs` (steps x patients x 20) and `act` (target + 3 x migration) of every decision.
  `seed<k>/windows/`: per-window critical latencies and decisions of each episode.
- The checkpoints of seeds 4 and 5 are in `experiments/review/checkpoints/`; here is only the `config.json`
  that `load_agent` reads, written by hand from the run settings (not the original Sacred file).
- `routine_unfinished.py` and `thresholds/summarize.py` run from here. The other scripts are as they were run and need the
  layout of `experiments/README.md`, with `seed4/`, `seed5/`, `thresholds/` and
  `fresh_extra/` under `results/win/review/` (the `fresh_extra` scripts write to and read from `results/review/`). All locate
  the project from their own position; the `.ps1` launchers add the default JDK and Git folders to PATH.

## Not included

- Per-window critical files of the review campaign (`windows_logs`, 44 MB, and `windows_fresh`, 15 MB; 560 gzip files).
- Per-decision `.npz` files of the QMIX (5 files, 9 MB) and MIT-BIH (6 files, 11 MB) evaluations; their trees and
  action counts are here.
- QMIX and MIT-BIH training logs and checkpoints.

`SHA256SUMS` covers every other file of this folder.
