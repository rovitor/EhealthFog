#!/bin/bash
# Load-1.4 pilots with a backhaul penalty (rw_delta) and lr=1e-4: MAPPO (3 envs) then QMIX (1 env).
# Copies each sacred run folder into its results folder and writes summary.csv when each run ends.
# Launch from the project folder:  nohup caffeinate -i bash results/run_pilots_l14_bh.sh > results/run_pilots_l14_bh.log 2>&1 &
cd "$(dirname "$0")/.."
P=$PWD
source "$P/.venv/bin/activate"
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH" PYTHONWARNINGS=ignore EPYMARL="$P/src/epymarl" NJOBS=3
SAC="$P/src/epymarl/results/sacred"
# rw2 weights + backhaul penalty: episode cost = rw_delta * backhaul_MB (0.5 -> ~105 for 210 MB, ~3 for 6 MB)
RW="env_args.rw_alpha=2.0 env_args.rw_eta=0.01 env_args.rw_beta=0.5 env_args.rw_delta=0.5"

for ALG in mappo qmix; do
    OUT="$P/results/pilot_l14bh_$ALG"
    mkdir -p "$OUT"
    echo "[$(date '+%F %T')] start $ALG"
    bash src/EhealthFog/python/train_epymarl.sh $ALG env_args.mobScale=5 env_args.load=1.4 $RW lr=0.0001 t_max=200000 \
        test_interval=20000 test_nepisode=6 save_model=True save_model_interval=25000 \
        local_results_path="$OUT" > "$OUT/train.log" 2>&1 &
    echo $! > "$OUT/pid"
    wait $!
    echo "[$(date '+%F %T')] $ALG exited with status $?"
    RUN=$(ls -td "$SAC/$ALG"/*/[0-9]* 2>/dev/null | head -1)
    if [ -n "$RUN" ]; then
        cp -R "$RUN" "$OUT/sacred_run" && echo "copied $RUN -> $OUT/sacred_run"
        python3 "$P/results/summarize_sacred.py" "$OUT/sacred_run/metrics.json" "$OUT/summary.csv" && echo "wrote $OUT/summary.csv"
    fi
done
echo "[$(date '+%F %T')] all done"
