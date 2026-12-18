#!/bin/bash
# Per-episode eval (one EPyMARL evaluate run per episode seed) of the devMips 2700, n_normal=2, train rw_eta 0.1 MAPPO,
# with the same eval settings as run_norm_eta.sh (team rw2 return: rw_eta 0.01, common_reward=True, rw_mix=0).
cd "$(dirname "$0")/.."
P=$PWD
source "$P/.venv/bin/activate"
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH" PYTHONWARNINGS=ignore PYTHONPATH="$P/src/EhealthFog/python:$PYTHONPATH"
SAC="$P/src/epymarl/results/sacred"
NET="env_args.mobScale=5 env_args.load=1.4 env_args.contention=1 env_args.bgUtil=0.5 env_args.migPriority=1 env_args.liveMigration=1 env_args.rw_alpha=2.0 env_args.rw_beta=0.5 env_args.rw_delta=0.0 env_args.rw_lcap=5.0 env_args.n_normal=2 env_args.devMips=2700 env_args.rw_eta=0.01 env_args.rw_mix=0.0"
MODELS=$(ls -d "$P"/results/pilot_dev2700_norm_eta01_mappo_s1/models/mappo_seed*)
EV="$P/results/eval_dev2700_norm_eta01_mappo_s1_per_episode"
mkdir -p "$EV"
for STEP in 277800; do
  for EP in 2004; do
    (cd "$P/src/epymarl" && python3 src/main.py --config=mappo --env-config=ehealth_mobile with \
        common_reward=True reward_scalarisation=mean use_cuda=False \
        evaluate=True checkpoint_path="$MODELS" load_step=$STEP seed=$EP test_nepisode=1 \
        runner=episode batch_size_run=1 $NET local_results_path="$EV" > "$EV/eval_${STEP}_${EP}_repeat.log" 2>&1)
    echo "[$(date '+%F %T')] step $STEP episode $EP exited with status $?"
    cp -R "$(ls -td "$SAC/mappo"/*/[0-9]* | head -1)" "$EV/sacred_${STEP}_${EP}_repeat"
  done
done
