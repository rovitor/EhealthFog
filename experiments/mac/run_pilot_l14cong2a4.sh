#!/bin/bash
# MAPPO congestion v2 with a higher miss weight (rw_alpha 4.0); everything else as pilot_l14cong2_mappo.
# Copies the sacred run and writes summary.csv at the end.
# Launch from the project folder:  nohup caffeinate -i bash results/run_pilot_l14cong2a4.sh > results/run_pilot_l14cong2a4.log 2>&1 &
cd "$(dirname "$0")/.."
P=$PWD
source "$P/.venv/bin/activate"
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH" PYTHONWARNINGS=ignore EPYMARL="$P/src/epymarl" NJOBS=3
SAC="$P/src/epymarl/results/sacred"
ENV="env_args.mobScale=5 env_args.load=1.4 env_args.contention=1 env_args.bgUtil=0.5 env_args.migPriority=1 env_args.liveMigration=1 env_args.rw_alpha=4.0 env_args.rw_eta=0.01 env_args.rw_beta=0.5 env_args.rw_delta=0.0 env_args.rw_lcap=5.0"
OUT="$P/results/pilot_l14cong2a4_mappo"
mkdir -p "$OUT"
echo "[$(date '+%F %T')] start mappo (rw_alpha 4.0, lr 1e-4)"
bash src/EhealthFog/python/train_epymarl.sh mappo $ENV lr=0.0001 t_max=200000 \
    test_interval=20000 test_nepisode=6 save_model=True save_model_interval=25000 \
    local_results_path="$OUT" > "$OUT/train.log" 2>&1 &
echo $! > "$OUT/pid"
wait $!
echo "[$(date '+%F %T')] mappo exited with status $?"
RUN=$(ls -td "$SAC/mappo"/*/[0-9]* 2>/dev/null | head -1)
if [ -n "$RUN" ]; then
    cp -R "$RUN" "$OUT/sacred_run" && echo "copied $RUN -> $OUT/sacred_run"
    python3 "$P/results/summarize_sacred.py" "$OUT/sacred_run/metrics.json" "$OUT/summary.csv" && echo "wrote $OUT/summary.csv"
fi
echo "[$(date '+%F %T')] all done"
