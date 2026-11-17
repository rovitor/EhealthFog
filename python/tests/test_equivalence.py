"""Checks that the RL environment reproduces the Sensors simulator exactly.

With a constant action (0 = local, 1 = Fog, 2 = CriticalityAware rule) the environment must produce exactly the
same per-tuple latencies as EhealthFogV2 with policy LOCAL, ALWAYS_FOG and CRITICALITY_AWARE, and a second
episode in the same JVM must reproduce the first one (static state is cleared between episodes).

Usage: python3 tests/test_equivalence.py [--load 1.2] [--sim 4000] [--seed 1]
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ehealth_marl import EhealthWardEnv  # noqa: E402
from ehealth_marl.bridge import default_classpath  # noqa: E402

POLICIES = {0: "LOCAL", 1: "ALWAYS_FOG", 2: "CRITICALITY_AWARE"}


def reference(policy, args, out):
    cmd = ["java", "-Xmx1500m", "-cp", default_classpath(), "org.fog.test.perfeval.ehealth.EhealthFogV2",
           f"policy={policy}", f"out={out}", "heartbeat=1000000"] + [f"{k}={v}" for k, v in args.items()]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def load(prefix):
    c = pd.read_csv(f"{prefix}_critical.csv").sort_values(["patient", "emit_ms"]).reset_index(drop=True)
    n = pd.read_csv(f"{prefix}_normal.csv").sort_values(["patient", "emit_ms"]).reset_index(drop=True)
    return c, n


def same(a, b, cols):
    return len(a) == len(b) and all(np.allclose(a[c].values, b[c].values, atol=1e-3) for c in cols)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--load", type=float, default=1.2)
    p.add_argument("--sim", type=int, default=4000)
    p.add_argument("--seed", type=int, default=1)
    o = p.parse_args()
    args = dict(load=o.load, simTime=o.sim, warmup=1000, seed=o.seed)
    tmp = Path(tempfile.mkdtemp(prefix="eqtest_"))
    env = EhealthWardEnv(sim=args, n_actions=3)
    ok = True
    for action, policy in POLICIES.items():
        reference(policy, args, tmp / f"ref_{policy}")
        rc, rn = load(tmp / f"ref_{policy}")
        for rep in (1, 2):                      # two episodes in the same JVM
            env.reset(seed=o.seed)
            done = False
            while not done:
                _, _, term, _, info = env.step({a: action for a in env.possible_agents})
                done = all(term.values())
            env.write_csv(str(tmp / f"env_{policy}_{rep}"))
            ec, en = load(tmp / f"env_{policy}_{rep}")
            good = same(rc, ec, ["latency_ms", "offloaded"]) and same(rn, en, ["latency_ms"])
            ok &= good
            print(f"{policy:18s} episode {rep}: critical {len(ec)} (ref {len(rc)}), mean {ec.latency_ms.mean():.4f} ms "
                  f"(ref {rc.latency_ms.mean():.4f}); normal mean {en.latency_ms.mean():.4f} (ref {rn.latency_ms.mean():.4f}) "
                  f"-> {'IDENTICAL' if good else 'DIFFERENT'}")
    env.close()
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
