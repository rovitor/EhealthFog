# Experiment scripts (multi-agent RL, Future Internet manuscript)

These are the scripts that produced the results of the multi-agent reinforcement learning study built on the
environment in `python/` (MAPPO and QMIX on EPyMARL, rule baselines, distillation of the learned policies into
rules). They are kept as they were run, apart from absolute paths of the original machines, which were replaced
by paths relative to the script or by a placeholder.

## Expected layout

The scripts locate the project from their own position. Copy them into a working folder with this layout:

```
<root>/
  src/EhealthFog/         this repository (branch marl-env, tag v1.3.0)
  src/epymarl/            EPyMARL commit cbc38c0 + experiments/windows/epymarl/epymarl.patch
  src/epymarl_eval/       a second copy of the same EPyMARL + experiments/windows/epymarl/epymarl_eval.diff
  results/                experiments/mac/*                 (macOS / Linux, bash)
  results/win/            experiments/windows/win/*         (Windows, PowerShell)
  results/win/exp7/       experiments/windows/win/exp7/*
```

`src/epymarl` is used for training. `src/epymarl_eval` is used by the evaluation scripts (`mappo_campaign.py`,
`eval_greedy.py`, `cap_train_eval*.py`, `qmix_eval.py`): its `SoftPoliciesSelector` takes the argmax action in
test mode when `test_greedy` is set, and `torch_seed` separates the seed of the policy from the episode seed.

`ehealth_mobile.yaml` (in `python/epymarl/`) is copied to `src/epymarl/src/config/envs/` by
`python/train_epymarl.sh`. For the PhysioNet scenario also copy
`experiments/windows/epymarl/ehealth_mobile_physionet5c.yaml` there and set `anomalyTrace` to the absolute path of
`dataset/mitdb_abnormal_beats.txt`.

## What each group of scripts produced

macOS (`experiments/mac/`, run on a MacBook Air):

- Pilot training runs at load 1.4 (`run_pilots_l14*.sh`, `run_pilot_l14*.sh`, `run_qmix_l14_bh.sh`) and their
  checkpoint evaluations on seeds 2001-2004 (`eval_*_l14*.sh`, `eval_mappo_l14.sh`, `eval_qmix_l14.sh`).
- Individual-reward runs (`run_mix_seeds*.sh`), weaker devices (`run_devmips2700.sh`), routine-window placement
  (`run_norm*.sh`) and their evaluations (`eval_greedy*`, `eval_per_episode*`).
- Rule campaigns v1 and v2 (`run_campaign_v1.sh`, `run_campaign_v2.sh`, driver `python/tests/campaign_mobile.py`)
  and MAPPO on the same scenarios (`run_mappo_v2.sh`, `mappo_campaign.py`).
- Training with admission control (`run_cap_train.sh`, `cap_train_one.sh`, `cap_train_eval.py`).
- Distillation of the learned policies into decision trees (`distill_weak*.py`, `eval_distilled_weak.py`,
  `policy_analysis.py`, `policy_trees.py`).
- MAPPO on the PhysioNet (MIT-BIH) labels (`mappo_physionet.py`).
- Figure data (`fig4_extract.py`, `fig6_critical_cdf.py`) and Sacred summaries (`summarize_sacred*.py`).

Windows (`experiments/windows/win/`, Intel i7-4770, Java 21, Python 3.13):

- MAPPO retraining on the physionet5c labels, seeds 1-3 (`campaign_cap_physionet5c.ps1`, `train_one.ps1`,
  `best_eval_watch.ps1`, `cap_train_eval_step.py`, `cap_train_eval_stochastic.py`, `stochastic_evals.ps1`).
- Complementary experiments (`exp7/`, launcher `run_exp7.ps1`): rule campaign v3 with per-window metrics
  (`campaign_mobile_v3.py`, `campaign_means.py`), paired Wilcoxon tests with Holm correction (`wilcoxon.py`),
  QMIX training and evaluation (`train_qmix_one.ps1`, `qmix_after_train.ps1`, `qmix_eval.py`,
  `run_qmix_evals.ps1`), scalability to 25 and 100 patients (`restart_scalability.ps1`,
  `summarize_scalability.py`), decision cost of the rule against the MAPPO network (`decision_cost.py`) and a
  cross-machine check of the main scenario (`verify_main_vs_mac.py`).
