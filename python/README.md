# Multi-agent RL environment for EhealthFog (Future Internet paper)

PettingZoo `ParallelEnv` (Gymnasium spaces) on top of the iFogSim2 e-health extension, through Py4J. The Java
side is in `src/org/fog/test/perfeval/ehealth/Rl*.java`; the Sensors code (v1.2.0) is not modified.

## Phase A: hospital ward of the Sensors paper

One agent per patient. Every 50 ms (`epoch`) each agent chooses where the critical analysis of its gateway runs
until the next epoch: 0 = gateway, 1 = hospital Fog node (2 = CriticalityAware rule, for baselines, with
`n_actions=3`). Shared reward: normalised latency of critical tuples plus deadline misses, a smaller weight on
routine tuples and optional Edge-to-Fog traffic (see `ehealth_marl/env.py`).

```bash
pip install -r python/requirements.txt
bash python/build_java.sh                         # compiles src/ into build/ (Java 21)
python3 python/tests/test_equivalence.py          # env == EhealthFogV2 for LOCAL, ALWAYS_FOG, CRITICALITY_AWARE
python3 python/tests/bench_env.py                 # PettingZoo API test + speed with random actions
```

```python
from ehealth_marl import EhealthWardEnv
env = EhealthWardEnv(sim=dict(patients=50, load=1.2))
obs, info = env.reset(seed=1)
obs, rew, term, trunc, info = env.step({a: 0 for a in env.possible_agents})
env.write_csv("results/rl/test")   # per-tuple CSV files, same format as EhealthFogV2
```

Checks (17 Nov 2026, 4-core Linux, Java 21): with constant actions the environment reproduces EhealthFogV2
tuple by tuple for the three policies, also in a second episode in the same JVM. Speed: 12.5 joint steps per
second per JVM (200 steps per 10-s episode, about 16 s per episode with 50 patients at load 1.0); Py4J adds
less than 1%. Each JVM runs one environment; run one per core in parallel.

## Phase B: mobile patients in the Melbourne CBD (EUA)

`EhealthMobileEnv` (`scenario=mobile`): 1 Cloud, 12 Fog nodes (EUA proxies) and 118 Edge servers (EUA
gateways); each patient device runs the application of the Sensors paper and moves by random waypoint
(`vehFrac` of the patients in vehicles at 8-14 m/s, the rest walking at 1-2 m/s; `mobScale` speeds time up),
attaching to the nearest Edge server. The state of each patient's analysis service lives on one server
(logical migration, see `RlNetwork.java`): the agent chooses every epoch where its critical windows go
(own device, service host, Cloud) and whether to move the service to its current Edge server or Fog node.
Migration costs `stateBytes` over the path, and windows wait for it to finish.

```bash
python3 python/tests/smoke_mobile.py 4000 1.2     # API test + constant baselines
```

First run (24 Nov 2026, load 1.2, 4 s, seed 1, 50 patients): local 12.7 ms / 7.4% over 20 ms;
host without migration 8.9 ms / 2.8%; host follow-me 11.5 ms / 1.6% (8 migrations, 16 MB);
CA rule + follow-me 11.6 ms / 3.2%; Cloud 215 ms / 100%. About 9 joint steps per second per JVM.

## Phase C: training with EPyMARL (MAPPO, QMIX)

```bash
git clone https://github.com/uoe-agents/epymarl ~/epymarl      # tested with commit cbc38c0
pip install torch sacred pyyaml tensorboard-logger scipy
# EPyMARL imports smaclite unconditionally: if it is not installed, wrap the import
# "from .smaclite_wrapper import SMACliteWrapper" in ~/epymarl/src/envs/__init__.py with try/except.
EPYMARL=~/epymarl NJOBS=7 bash python/train_epymarl.sh mappo env_args.mobScale=5 t_max=500000
EPYMARL=~/epymarl bash python/train_epymarl.sh qmix env_args.mobScale=5 t_max=500000
```

`ehealth_marl/epymarl_gym.py` adapts the env to EPyMARL's `gymma` (each episode uses the next seed; the
episode summary is logged as `critical_mean_ms`, `deadline_miss_rate`, `migrations`, ...).
`epymarl/ehealth_mobile.yaml` declares every environment argument (sacred only accepts declared keys).

Measured (24 Nov 2026, 4-core Linux container, 50 patients, 10-s episodes, mobScale 5, MAPPO with 4 JVMs):
3,200 joint steps plus 8 test episodes in 222 s, i.e. about 22 joint steps/s in total (about 2.3 handovers per
patient per episode). 1 M joint steps would take about 12-13 h here.
