#!/bin/bash
# QMIX rerun at load 1.4 with the backhaul penalty and the default QMIX lr (5e-4, as in pilot_l14_qmix); 1 env.
# The lr=1e-4 attempt collapsed (see results/pilot_l14bh_qmix_lr1e-4_collapsed).
# Launch from the project folder:  nohup caffeinate -i bash results/run_qmix_l14_bh.sh > results/run_qmix_l14_bh.log 2>&1 &
cd "$(dirname "$0")/.."
P=$PWD
source "$P/.venv/bin/activate"
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH" PYTHONWARNINGS=ignore EPYMARL="$P/src/epymarl"
SAC="$P/src/epymarl/results/sacred"
RW="env_args.rw_alpha=2.0 env_args.rw_eta=0.01 env_args.rw_beta=0.5 env_args.rw_delta=0.5"
OUT="$P/results/pilot_l14bh_qmix"
mkdir -p "$OUT"
echo "[$(date '+%F %T')] start qmix"
bash src/EhealthFog/python/train_epymarl.sh qmix env_args.mobScale=5 env_args.load=1.4 $RW lr=0.0005 t_max=200000 \
    test_interval=20000 test_nepisode=6 save_model=True save_model_interval=25000 \
    local_results_path="$OUT" > "$OUT/train.log" 2>&1 &
echo $! > "$OUT/pid"
wait $!
echo "[$(date '+%F %T')] qmix exited with status $?"
RUN=$(ls -td "$SAC/qmix"/*/[0-9]* 2>/dev/null | head -1)
if [ -n "$RUN" ]; then
    cp -R "$RUN" "$OUT/sacred_run" && echo "copied $RUN -> $OUT/sacred_run"
    python3 "$P/results/summarize_sacred.py" "$OUT/sacred_run/metrics.json" "$OUT/summary.csv" && echo "wrote $OUT/summary.csv"
fi
echo "[$(date '+%F %T')] all done"
