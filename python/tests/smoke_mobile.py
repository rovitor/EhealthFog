"""Mobile scenario: API test, and constant-policy baselines (local, host without migration, follow-me, CA rule)."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ehealth_marl import EhealthMobileEnv
from pettingzoo.test import parallel_api_test

sim = dict(simTime=int(sys.argv[1]) if len(sys.argv) > 1 else 4000, load=float(sys.argv[2]) if len(sys.argv) > 2 else 1.2)
env = EhealthMobileEnv(sim=sim, n_targets=4)
parallel_api_test(env, num_cycles=30)
# action = target + 4 * migration   (n_targets = 4)
POL = {"local": lambda o: 0, "host, no migration": lambda o: 1, "cloud": lambda o: 2,
       "host, follow-me": lambda o: 1 + 4 * (1 if o[7] < 0.5 else 0),
       "CA rule, follow-me": lambda o: 3 + 4 * (1 if o[7] < 0.5 else 0),
       "CA rule, no migration": lambda o: 3}
for name, pol in POL.items():
    t0 = time.perf_counter(); obs, _ = env.reset(seed=1); done = False; steps = 0
    while not done:
        obs, r, term, _, info = env.step({a: pol(obs[a]) for a in env.possible_agents})
        done = all(term.values()); steps += 1
    s = info["patient_0"]["episode"]
    print(f"{name:22s} {time.perf_counter()-t0:5.1f}s {steps} steps | crit {s['critical_mean_ms']:7.2f} ms, miss {100*s['deadline_miss_rate']:5.1f}% "
          f"| normal {s['normal_mean_ms']:6.2f} ms | migr {s['migrations']:4d} ({s['migration_MB']:.0f} MB) | handovers {s['handovers']} | backhaul {s['backhaul_MB']:.1f} MB")
env.close()
