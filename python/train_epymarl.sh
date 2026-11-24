#!/bin/bash
# Trains one algorithm with EPyMARL on the e-health environment.
#   EPYMARL=~/epymarl bash python/train_epymarl.sh mappo  [extra sacred overrides...]
#   EPYMARL=~/epymarl bash python/train_epymarl.sh qmix env_args.patients=20 t_max=200000
# Requires: pip install -r python/requirements.txt torch sacred pyyaml tensorboard-logger scipy, and
# bash python/build_java.sh. EPyMARL imports smaclite unconditionally; if it is not installed, make that
# import optional in $EPYMARL/src/envs/__init__.py (try/except ImportError, OSError). Results go to $EPYMARL/results (sacred) unless local_results_path is given.
set -e
ALG=${1:-mappo}; shift || true
HERE="$(cd "$(dirname "$0")" && pwd)"
EPYMARL=${EPYMARL:-$HOME/epymarl}
export PYTHONPATH="$HERE:$PYTHONPATH"
NJOBS=${NJOBS:-4}          # parallel environments (one JVM each) for MAPPO
EXTRA=""
if [ "$ALG" = "mappo" ] || [ "$ALG" = "ippo" ]; then EXTRA="batch_size_run=$NJOBS buffer_size=$NJOBS batch_size=$NJOBS"; fi
if [ "$ALG" = "qmix" ] || [ "$ALG" = "vdn" ]; then EXTRA="buffer_size=500 batch_size=16"; fi
cp "$HERE/epymarl/ehealth_mobile.yaml" "$EPYMARL/src/config/envs/ehealth_mobile.yaml"
cd "$EPYMARL"
python3 src/main.py --config="$ALG" --env-config=ehealth_mobile with \
    common_reward=True reward_scalarisation=mean use_cuda=False \
    $EXTRA "$@"
