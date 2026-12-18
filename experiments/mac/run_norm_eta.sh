#!/bin/bash
# Agent also chooses where routine windows run (env_args.n_normal=2 -> sim normalOffload=1, 18 actions).
# TRAINING reward with rw_eta=0.1 (routine latency weighted 10x more); the EVAL keeps the team rw2 return (rw_eta=0.01).
# Individual-reward MAPPO, same config as the devMips 2700 run (t_max 300k, EPyMARL seed 1); two runs one after the other:
#   devMips 2700 -> pilot_dev2700_norm_eta01_mappo_s1 / eval_dev2700_norm_eta01_mappo_s1.csv
#   devMips 3000 -> pilot_l14norm_eta01_mappo_s1      / eval_l14norm_eta01_mappo_s1.csv
# For each run: train, copy the sacred run, write summary.csv (per-agent returns), then evaluate checkpoints
# on episodes 2001-2004 with the team rw2 return (common_reward=True, rw_mix=0 at eval).
# Checkpoints evaluated: the last saved one and the one nearest the best test (by the agents' mean individual test return).
# Launch from the project folder:  nohup caffeinate -i bash results/run_norm_eta.sh > results/run_norm_eta.log 2>&1 &
cd "$(dirname "$0")/.."
P=$PWD
source "$P/.venv/bin/activate"
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH" PYTHONWARNINGS=ignore EPYMARL="$P/src/epymarl" NJOBS=3
export PYTHONPATH="$P/src/EhealthFog/python:$PYTHONPATH"
SAC="$P/src/epymarl/results/sacred"
NET="env_args.mobScale=5 env_args.load=1.4 env_args.contention=1 env_args.bgUtil=0.5 env_args.migPriority=1 env_args.liveMigration=1 env_args.rw_alpha=2.0 env_args.rw_beta=0.5 env_args.rw_delta=0.0 env_args.rw_lcap=5.0"

SEED=1
for CASE in "2700 dev2700_norm_eta01" "3000 l14norm_eta01"; do
    set -- $CASE; DEV=$1; TAG=$2
    RUNNET="$NET env_args.n_normal=2 env_args.devMips=$DEV"
    OUT="$P/results/pilot_${TAG}_mappo_s$SEED"
    mkdir -p "$OUT"
    echo "[$(date '+%F %T')] start mappo mix n_normal=2 devMips $DEV train rw_eta 0.1 seed $SEED"
    bash src/EhealthFog/python/train_epymarl.sh mappo $RUNNET env_args.rw_eta=0.1 env_args.rw_mix=0.5 lr=0.0001 t_max=300000 \
        test_interval=20000 test_nepisode=6 save_model=True save_model_interval=25000 seed=$SEED \
        local_results_path="$OUT" common_reward=False > "$OUT/train.log" 2>&1 &
    echo $! > "$OUT/pid"
    wait $!
    echo "[$(date '+%F %T')] $TAG seed $SEED training exited with status $?"
    RUN=$(ls -td "$SAC/mappo"/*/[0-9]* 2>/dev/null | head -1)
    cp -R "$RUN" "$OUT/sacred_run" && echo "copied $RUN -> $OUT/sacred_run"
    python3 "$P/results/summarize_sacred_mix.py" "$OUT/sacred_run/metrics.json" "$OUT/summary.csv" && echo "wrote $OUT/summary.csv"

    # evaluation with the team rw2 return
    EV="$P/results/eval_${TAG}_mappo_s$SEED"
    mkdir -p "$EV"
    MODELS=$(ls -d "$OUT"/models/mappo_seed*)
    # last saved checkpoint, and the one nearest the best test (mean individual test return over agents)
    STEPS=$(python3 - "$OUT/sacred_run/metrics.json" "$MODELS" <<'PY'
import json, os, sys
m = json.load(open(sys.argv[1]))
ag = [k for k in (f'test_agent_{i}_return_mean' for i in range(1000)) if k in m]
steps = m[ag[0]]['steps']
mean = [sum(m[a]['values'][i] for a in ag) / len(ag) for i in range(len(steps))]
best = steps[max(range(len(steps)), key=lambda i: mean[i])]
saved = sorted(int(d) for d in os.listdir(sys.argv[2]) if d.isdigit())
near = min(saved, key=lambda s: abs(s - best))
print(" ".join(str(s) for s in sorted({near, saved[-1]})))
print(f"best test t_env {best} -> checkpoint {near}; last checkpoint {saved[-1]}", file=sys.stderr)
PY
)
    echo "[$(date '+%F %T')] $TAG seed $SEED checkpoints to evaluate: $STEPS"
    for STEP in $STEPS; do
        echo "[$(date '+%F %T')] $TAG seed $SEED eval step $STEP"
        (cd "$P/src/epymarl" && python3 src/main.py --config=mappo --env-config=ehealth_mobile with \
            common_reward=True reward_scalarisation=mean use_cuda=False \
            evaluate=True checkpoint_path="$MODELS" load_step=$STEP seed=2001 test_nepisode=4 \
            runner=episode batch_size_run=1 $RUNNET env_args.rw_eta=0.01 env_args.rw_mix=0.0 \
            local_results_path="$EV" > "$EV/eval_$STEP.log" 2>&1)
        echo "[$(date '+%F %T')] $TAG seed $SEED step $STEP exited with status $?"
        cp -R "$(ls -td "$SAC/mappo"/*/[0-9]* | head -1)" "$EV/sacred_$STEP"
    done
    python3 - "$EV" "$P/results/eval_${TAG}_mappo_s$SEED.csv" $DEV $STEPS <<'PY'
import csv, json, sys
ev, out = sys.argv[1], sys.argv[2]
ks = ['test_critical_mean_ms_mean', 'test_deadline_miss_rate_mean', 'test_normal_mean_ms_mean', 'test_migrations_mean',
      'test_backhaul_MB_mean', 'test_return_mean', 'test_return_std']
w = csv.writer(open(out, 'w'))
w.writerow(['checkpoint_step', 'episode_seeds', 'n_episodes', 'critical_mean_ms', 'deadline_miss_rate', 'normal_mean_ms',
            'migrations', 'backhaul_MB', 'team_return_rw2_mean', 'team_return_rw2_std'])
dev = int(sys.argv[3])
for s in map(int, sys.argv[4:]):
    d = f'{ev}/sacred_{s}'
    m = json.load(open(d + '/metrics.json')); c = json.load(open(d + '/config.json'))
    assert c['load_step'] == s and c['seed'] == 2001 and c['common_reward'] and c['env_args']['rw_mix'] == 0.0 and c['env_args']['devMips'] == dev and c['env_args']['n_normal'] == 2 and c['env_args']['rw_eta'] == 0.01
    w.writerow([s, '2001-2004', c['test_nepisode']] + [round(m[k]['values'][-1], 4) for k in ks])
print('wrote', out)
PY
done
echo "[$(date '+%F %T')] all done"
