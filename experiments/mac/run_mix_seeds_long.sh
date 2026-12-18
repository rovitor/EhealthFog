#!/bin/bash
# Longer (t_max 300k) repeats of the individual-reward MAPPO pilot (same config as seeds 1-3) with EPyMARL seeds 4 and 5.
# For each seed: train, copy the sacred run, write summary.csv (per-agent returns), then evaluate checkpoints
# on episodes 2001-2004 with the team rw2 return (common_reward=True, rw_mix=0 at eval).
# Checkpoints evaluated: the last saved one and the one nearest the best test (by the agents' mean individual test return).
# Launch from the project folder:  nohup caffeinate -i bash results/run_mix_seeds_long.sh > results/run_mix_seeds_long.log 2>&1 &
cd "$(dirname "$0")/.."
P=$PWD
source "$P/.venv/bin/activate"
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH" PYTHONWARNINGS=ignore EPYMARL="$P/src/epymarl" NJOBS=3
export PYTHONPATH="$P/src/EhealthFog/python:$PYTHONPATH"
SAC="$P/src/epymarl/results/sacred"
NET="env_args.mobScale=5 env_args.load=1.4 env_args.contention=1 env_args.bgUtil=0.5 env_args.migPriority=1 env_args.liveMigration=1 env_args.rw_alpha=2.0 env_args.rw_eta=0.01 env_args.rw_beta=0.5 env_args.rw_delta=0.0 env_args.rw_lcap=5.0"

for SEED in 4 5; do
    OUT="$P/results/pilot_l14mix_mappo_s${SEED}_300k"
    mkdir -p "$OUT"
    echo "[$(date '+%F %T')] start mappo mix seed $SEED"
    bash src/EhealthFog/python/train_epymarl.sh mappo $NET env_args.rw_mix=0.5 lr=0.0001 t_max=300000 \
        test_interval=20000 test_nepisode=6 save_model=True save_model_interval=25000 seed=$SEED \
        local_results_path="$OUT" common_reward=False > "$OUT/train.log" 2>&1 &
    echo $! > "$OUT/pid"
    wait $!
    echo "[$(date '+%F %T')] seed $SEED training exited with status $?"
    RUN=$(ls -td "$SAC/mappo"/*/[0-9]* 2>/dev/null | head -1)
    cp -R "$RUN" "$OUT/sacred_run" && echo "copied $RUN -> $OUT/sacred_run"
    python3 "$P/results/summarize_sacred_mix.py" "$OUT/sacred_run/metrics.json" "$OUT/summary.csv" && echo "wrote $OUT/summary.csv"

    # evaluation with the team rw2 return
    EV="$P/results/eval_l14mix_mappo_s${SEED}_300k"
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
    echo "[$(date '+%F %T')] seed $SEED checkpoints to evaluate: $STEPS"
    for STEP in $STEPS; do
        echo "[$(date '+%F %T')] seed $SEED eval step $STEP"
        (cd "$P/src/epymarl" && python3 src/main.py --config=mappo --env-config=ehealth_mobile with \
            common_reward=True reward_scalarisation=mean use_cuda=False \
            evaluate=True checkpoint_path="$MODELS" load_step=$STEP seed=2001 test_nepisode=4 \
            runner=episode batch_size_run=1 $NET env_args.rw_mix=0.0 \
            local_results_path="$EV" > "$EV/eval_$STEP.log" 2>&1)
        echo "[$(date '+%F %T')] seed $SEED step $STEP exited with status $?"
        cp -R "$(ls -td "$SAC/mappo"/*/[0-9]* | head -1)" "$EV/sacred_$STEP"
    done
    python3 - "$EV" "$P/results/eval_l14mix_mappo_s${SEED}_300k.csv" $STEPS <<'PY'
import csv, json, sys
ev, out = sys.argv[1], sys.argv[2]
ks = ['test_critical_mean_ms_mean', 'test_deadline_miss_rate_mean', 'test_normal_mean_ms_mean', 'test_migrations_mean',
      'test_backhaul_MB_mean', 'test_return_mean', 'test_return_std']
w = csv.writer(open(out, 'w'))
w.writerow(['checkpoint_step', 'episode_seeds', 'n_episodes', 'critical_mean_ms', 'deadline_miss_rate', 'normal_mean_ms',
            'migrations', 'backhaul_MB', 'team_return_rw2_mean', 'team_return_rw2_std'])
for s in map(int, sys.argv[3:]):
    d = f'{ev}/sacred_{s}'
    m = json.load(open(d + '/metrics.json')); c = json.load(open(d + '/config.json'))
    assert c['load_step'] == s and c['seed'] == 2001 and c['common_reward'] and c['env_args']['rw_mix'] == 0.0
    w.writerow([s, '2001-2004', c['test_nepisode']] + [round(m[k]['values'][-1], 4) for k in ks])
print('wrote', out)
PY
done
echo "[$(date '+%F %T')] all done"
