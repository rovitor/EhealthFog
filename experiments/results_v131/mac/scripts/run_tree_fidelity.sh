#!/bin/bash
# Logs greedy decisions of the seed-1 9-action MAPPO checkpoint (177000) on the main scenario: seed 2001 (check) and 3001-3010.
cd "$(dirname "$0")/.."
P=$PWD
source "$P/.venv/bin/activate"
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH" PYTHONWARNINGS=ignore PYTHONPATH="$P/src/EhealthFog/python:$PYTHONPATH"
M=$(ls -d "$P"/results/pilot_l14mix_mappo/models/mappo_seed*)
D="$P/results/policy_analysis/greedy_s1_parts"; mkdir -p "$D"
for s in ${SEEDS:-2001 3001 3002 3003 3004 3005 3006 3007 3008 3009 3010}; do
  [ -f "$D/$s.csv" ] && continue
  python results/policy_analysis_greedy.py s1_177000 results/eval_l14mix_mappo/sacred_177000/config.json "$M" 177000 "$D/$s.csv" $s 2>&1 | tail -4
  echo "[$(date '+%T')] seed $s done"
done
