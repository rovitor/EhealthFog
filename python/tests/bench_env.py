"""Speed of the environment with random actions: wall time per episode and joint steps per second."""
import sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ehealth_marl import EhealthWardEnv
from pettingzoo.test import parallel_api_test

sim = dict(load=float(sys.argv[1]) if len(sys.argv) > 1 else 1.0, simTime=int(sys.argv[2]) if len(sys.argv) > 2 else 10000)
env = EhealthWardEnv(sim=sim)
parallel_api_test(env, num_cycles=50)
rng = np.random.default_rng(0)
for ep in range(3):
    t0 = time.perf_counter(); env.reset(seed=ep + 1); steps = 0; ret = 0.0; done = False
    while not done:
        _, r, term, _, info = env.step({a: int(rng.integers(2)) for a in env.possible_agents})
        steps += 1; ret += r["patient_0"]; done = all(term.values())
    dt = time.perf_counter() - t0
    print(f"episode {ep}: {steps} joint steps, {dt:.1f} s wall, {steps/dt:.1f} steps/s, return {ret:.1f}, {info['patient_0']['episode']}")
env.close()
