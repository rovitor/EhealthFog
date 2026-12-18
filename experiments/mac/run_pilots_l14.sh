#!/bin/bash
# Runs the load-1.4 pilots sequentially (MAPPO then QMIX) and copies each sacred run folder into its results folder.
# Launch from the project folder:  nohup caffeinate -i bash results/run_pilots_l14.sh > results/run_pilots_l14.log 2>&1 &
cd "$(dirname "$0")/.."
P=$PWD
source "$P/.venv/bin/activate"
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH" PYTHONWARNINGS=ignore EPYMARL="$P/src/epymarl" NJOBS=3
SAC="$P/src/epymarl/results/sacred"
# reward overrides (rw2): critical-miss weight up, routine-latency weight down
RW="env_args.rw_alpha=2.0 env_args.rw_eta=0.01 env_args.rw_beta=0.5"

for ALG in mappo qmix; do
    OUT="$P/results/pilot_l14_$ALG"
    mkdir -p "$OUT"
    echo "[$(date '+%F %T')] start $ALG"
    bash src/EhealthFog/python/train_epymarl.sh $ALG env_args.mobScale=5 env_args.load=1.4 $RW t_max=200000 \
        test_interval=20000 test_nepisode=6 save_model=True save_model_interval=50000 \
        local_results_path="$OUT" > "$OUT/train.log" 2>&1 &
    echo $! > "$OUT/pid"
    wait $!
    echo "[$(date '+%F %T')] $ALG exited with status $?"
    # newest sacred run of this algorithm
    RUN=$(ls -td "$SAC/$ALG"/*/[0-9]* 2>/dev/null | head -1)
    [ -n "$RUN" ] && cp -R "$RUN" "$OUT/sacred_run" && echo "copied $RUN -> $OUT/sacred_run"
done
echo "[$(date '+%F %T')] all done"
