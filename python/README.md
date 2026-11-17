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
