#!/bin/bash
# Rule-validation campaign v2: 6 scenarios x 10 seeds x 13 policy rows (routineCapPerKmips=0.5), 5 parallel jobs.
# Resumable: rerun the same command; --resume skips (scenario, seed) jobs already in the CSV.
cd "$(dirname "$0")/.."
source "$PWD/.venv/bin/activate"
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH" PYTHONWARNINGS=ignore
echo "[$(date '+%F %T')] start campaign_v2"
python3 src/EhealthFog/python/tests/campaign_mobile.py --out results/campaign_v2.csv --seeds 2001 2002 2003 2004 2005 2006 2007 2008 2009 2010 --jobs 5 --resume
echo "[$(date '+%F %T')] campaign_v2 exited with status $?"
