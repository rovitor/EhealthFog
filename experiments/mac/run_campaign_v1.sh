#!/bin/bash
# Rule-validation campaign: 6 scenarios x 4 seeds x 13 policy rows (campaign_mobile.py), 5 parallel jobs (one JVM each).
# Resumable: rerun the same command; --resume skips (scenario, seed) jobs already in the CSV.
cd "$(dirname "$0")/.."
source "$PWD/.venv/bin/activate"
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH" PYTHONWARNINGS=ignore
echo "[$(date '+%F %T')] start campaign_v1"
python3 src/EhealthFog/python/tests/campaign_mobile.py --out results/campaign_v1.csv --jobs 5 --resume
echo "[$(date '+%F %T')] campaign_v1 exited with status $?"
