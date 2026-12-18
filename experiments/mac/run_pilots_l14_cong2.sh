#!/bin/bash
# Load-1.4 congestion pilots v2: FIFO link queues + background traffic (bgUtil 0.5), migration priority, live migration, rw_lcap 5.
# MAPPO (lr 1e-4, 3 envs) then QMIX (lr 5e-4, 1 env). Copies each sacred run and writes summary.csv when each run ends.
# Launch from the project folder:  nohup caffeinate -i bash results/run_pilots_l14_cong2.sh > results/run_pilots_l14_cong2.log 2>&1 &
cd "$(dirname "$0")/.."
P=$PWD
source "$P/.venv/bin/activate"
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH" PYTHONWARNINGS=ignore EPYMARL="$P/src/epymarl" NJOBS=3
SAC="$P/src/epymarl/results/sacred"
ENV="env_args.mobScale=5 env_args.load=1.4 env_args.contention=1 env_args.bgUtil=0.5 env_args.migPriority=1 env_args.liveMigration=1 env_args.rw_alpha=2.0 env_args.rw_eta=0.01 env_args.rw_beta=0.5 env_args.rw_delta=0.0 env_args.rw_lcap=5.0"

for ALG in mappo qmix; do
    if [ "$ALG" = mappo ]; then LR=0.0001; else LR=0.0005; fi
    OUT="$P/results/pilot_l14cong2_$ALG"
    mkdir -p "$OUT"
    echo "[$(date '+%F %T')] start $ALG (lr $LR)"
    bash src/EhealthFog/python/train_epymarl.sh $ALG $ENV lr=$LR t_max=200000 \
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
