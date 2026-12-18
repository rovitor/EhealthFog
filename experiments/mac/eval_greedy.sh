#!/bin/bash
# Greedy + stochastic (5 torch seeds) single-episode evals on episodes 2001-2004, team rw2 return, using the eval copy
# src/epymarl_eval (see results/eval_greedy.py). Runs under nice so a training run in parallel slows as little as possible.
# Usage: nohup bash results/eval_greedy.sh <label> <pilot dir> <checkpoint> [...] >> results/eval_greedy.log 2>&1 &
cd "$(dirname "$0")/.."
source "$PWD/.venv/bin/activate"
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH"
exec nice -n 15 python3 results/eval_greedy.py "$@"
