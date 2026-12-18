#!/bin/bash
# One MAPPO training run with the routine action (n_normal 2) and admission control (routineCapPerKmips 0.5,
# rejectRtt 1), then the greedy eval / action log / depth-3 trees (results/cap_train_eval.py).
# Usage: bash results/cap_train_one.sh <main|weakedge> <seed>
# Skips a run whose trees file exists; a run without its sacred_run copy is moved aside and restarted from scratch.
cd "$(dirname "$0")/.."
P=$PWD; SCEN=$1; SEED=$2; TAG="cap_${SCEN}_s${SEED}"
source "$P/.venv/bin/activate"
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH" PYTHONWARNINGS=ignore EPYMARL="$P/src/epymarl" NJOBS=3
OUT="$P/results/pilot_$TAG"
[ -f "$P/results/cap_train_${TAG}_trees.txt" ] && { echo "[$(date '+%F %T')] $TAG already done"; exit 0; }
NET="env_args.mobScale=5 env_args.load=1.4 env_args.contention=1 env_args.bgUtil=0.5 env_args.migPriority=1 env_args.liveMigration=1 env_args.n_normal=2 env_args.rw_alpha=2.0 env_args.rw_beta=0.5 env_args.rw_delta=0.0 env_args.rw_lcap=5.0 env_args.rw_eta=0.1 env_args.rw_mix=0.5 env_args.routineCapPerKmips=0.5 env_args.rejectRtt=1"
[ "$SCEN" = weakedge ] && NET="$NET env_args.edgeServerMips=3000"
if [ ! -d "$OUT/sacred_run" ]; then
    [ -d "$OUT" ] && mv "$OUT" "${OUT}_incomplete_$(date +%Y%m%d%H%M%S)"
    mkdir -p "$OUT"
    echo "[$(date '+%F %T')] $TAG start training"
    bash src/EhealthFog/python/train_epymarl.sh mappo $NET lr=0.0001 t_max=300000 \
        test_interval=20000 test_nepisode=6 save_model=True save_model_interval=25000 seed=$SEED \
        local_results_path="$OUT" common_reward=False > "$OUT/train.log" 2>&1 &
    echo $! > "$OUT/pid"; wait $!
    echo "[$(date '+%F %T')] $TAG training exited with status $?"
    RUN=$(python3 - "$SEED" "$SCEN" <<'PY'
import glob, json, os, sys
seed, scen = int(sys.argv[1]), sys.argv[2]
best = None
for c in glob.glob("src/epymarl/results/sacred/mappo/*/*/config.json"):
    try:
        cf = json.load(open(c)); e = cf["env_args"]
    except Exception:
        continue
    if (not cf.get("evaluate") and cf.get("seed") == seed and e.get("routineCapPerKmips") == 0.5 and e.get("n_normal") == 2
            and e.get("edgeServerMips") == (3000 if scen == "weakedge" else 6000) and cf.get("t_max") == 300000):
        d = os.path.dirname(c)
        if best is None or os.path.getmtime(d) > os.path.getmtime(best):
            best = d
print(best or "")
PY
)
    [ -n "$RUN" ] && cp -R "$RUN" "$OUT/sacred_run" && echo "copied $RUN -> $OUT/sacred_run"
    python3 results/summarize_sacred_mix.py "$OUT/sacred_run/metrics.json" "$OUT/summary.csv" && echo "wrote $OUT/summary.csv"
fi
echo "[$(date '+%F %T')] $TAG greedy eval + distillation"
python3 results/cap_train_eval.py "$TAG" "results/pilot_$TAG" "$SCEN" > "$P/results/cap_train_${TAG}_eval.log" 2>&1
echo "[$(date '+%F %T')] $TAG eval exited with status $?"
