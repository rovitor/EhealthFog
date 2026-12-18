#!/bin/bash
# Queue: wait for the running sweep (6 checkpoints without the routine action), then the n_normal=2 checkpoints
# (stochastic first, then greedy, 45 min limit per single-episode run), all under nice via eval_greedy.sh.
cd "$(dirname "$0")/.."
while pgrep -f "results/eval_greedy.py mix_s1" >/dev/null; do sleep 60; done
echo "[$(date '+%F %T')] start n_normal=2 phase"
EVAL_ORDER=stochastic_first EVAL_TIMEOUT=2700 bash results/eval_greedy.sh \
    dev2700_norm_eta01 results/pilot_dev2700_norm_eta01_mappo_s1 277800 \
    dev2700_norm_eta01 results/pilot_dev2700_norm_eta01_mappo_s1 51000
echo "[$(date '+%F %T')] n_normal=2 phase done"
