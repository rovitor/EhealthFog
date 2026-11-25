#!/bin/bash
# Evaluates a saved EPyMARL model on fixed seeds (the same ones as tests/baselines_mobile.py: 2001, 2002, ...).
#   EPYMARL=~/epymarl bash python/eval_checkpoint.sh mappo <models_dir> <step> [n_episodes=4] [extra overrides...]
# e.g. bash python/eval_checkpoint.sh mappo results/pilot_l14_mappo/models/mappo_seed..._<date> 101400 4 env_args.load=1.4 env_args.mobScale=5
# The environment arguments (load, mobScale, reward weights) must match those of training.
set -e
ALG=$1; CKPT=$(cd "$2" && pwd); STEP=$3; N=${4:-4}; shift 4 || shift $#
HERE="$(cd "$(dirname "$0")" && pwd)"
EPYMARL=${EPYMARL:-$HOME/epymarl}
export PYTHONPATH="$HERE:$PYTHONPATH"
cp "$HERE/epymarl/ehealth_mobile.yaml" "$EPYMARL/src/config/envs/ehealth_mobile.yaml"
cd "$EPYMARL"
python3 src/main.py --config="$ALG" --env-config=ehealth_mobile with \
    common_reward=True reward_scalarisation=mean use_cuda=False \
    runner=episode batch_size_run=1 buffer_size=1 batch_size=1 seed=2001 \
    evaluate=True test_nepisode=$N checkpoint_path="$CKPT" load_step=$STEP "$@"
