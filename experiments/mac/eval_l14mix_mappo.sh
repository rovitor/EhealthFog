#!/bin/bash
# Evaluates the individual-reward MAPPO (trained with common_reward=False, rw_mix 0.5) on episodes 2001-2004. The eval uses common_reward=True and rw_mix=0 so that the logged return is the team rw2 return (the policy is the same; only the logged reward changes).
cd "$(dirname "$0")/.."
P=$PWD
source "$P/.venv/bin/activate"
export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export PATH="$JAVA_HOME/bin:$PATH" PYTHONWARNINGS=ignore PYTHONPATH="$P/src/EhealthFog/python:$PYTHONPATH"
MODELS=$(ls -d "$P"/results/pilot_l14mix_mappo/models/mappo_seed*)
cp "$P/src/EhealthFog/python/epymarl/ehealth_mobile.yaml" "$P/src/epymarl/src/config/envs/ehealth_mobile.yaml"
mkdir -p "$P/results/eval_l14mix_mappo"
cd "$P/src/epymarl"
for STEP in 126600 151800 177000; do
    echo "[$(date '+%F %T')] eval step $STEP"
    python3 src/main.py --config=mappo --env-config=ehealth_mobile with \
        common_reward=True reward_scalarisation=mean use_cuda=False \
        evaluate=True checkpoint_path="$MODELS" load_step=$STEP seed=2001 test_nepisode=4 \
        runner=episode batch_size_run=1 \
        env_args.load=1.4 env_args.mobScale=5 env_args.rw_alpha=2.0 env_args.rw_eta=0.01 env_args.rw_beta=0.5 env_args.rw_delta=0.0 env_args.rw_lcap=5.0 env_args.contention=1 env_args.bgUtil=0.5 env_args.migPriority=1 env_args.liveMigration=1 env_args.rw_mix=0.0 \
        local_results_path="$P/results/eval_l14mix_mappo" > "$P/results/eval_l14mix_mappo/eval_$STEP.log" 2>&1
    echo "[$(date '+%F %T')] step $STEP exited with status $?"
done
