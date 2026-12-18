#!/bin/bash
# MAPPO on the campaign_v2 scenarios (6 scenarios x seeds 2001-2010), see results/mappo_campaign.py.
# Pass 1: mappo_s1_177000 (greedy+stochastic), mappo_routine_277800+cap (greedy+stochastic), mappo_routine_277800
# (stochastic). Pass 2: mappo_routine_277800 greedy (uncapped; may saturate), 45 min wall limit per episode.
# Resumable: rerun the same command.  Launch: nohup caffeinate -i bash results/run_mappo_v2.sh > results/mappo_v2.log 2>&1 &
cd "$(dirname "$0")/.."
source "$PWD/.venv/bin/activate"
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH" PYTHONWARNINGS=ignore
echo "[$(date '+%F %T')] pass 1 (main)"
python3 results/mappo_campaign.py --out results/mappo_v2.csv --jobs 5 --pass main --ep-timeout 2700
echo "[$(date '+%F %T')] pass 1 exited with status $?"
echo "[$(date '+%F %T')] pass 2 (uncapped routine greedy)"
python3 results/mappo_campaign.py --out results/mappo_v2.csv --jobs 5 --pass nocap_greedy --ep-timeout 2700
echo "[$(date '+%F %T')] pass 2 exited with status $?"
