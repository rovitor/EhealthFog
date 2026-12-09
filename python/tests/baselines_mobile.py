"""Fixed-policy baselines on the mobile scenario, several seeds in parallel (one JVM per worker).

Usage: python3 tests/baselines_mobile.py --seeds 2001 2002 2003 2004 --mobScale 5 --load 1.0 [--contention 1] [--jobs 4] [--out f.csv]
"""
import argparse, sys
from multiprocessing import Pool
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ehealth_marl import EhealthMobileEnv  # noqa: E402

# action = target + 4 * migration (n_targets = 4): target 0 device, 1 host, 2 Cloud, 3 CA rule
POL = {"local": lambda o: 0, "host_nomig": lambda o: 1, "cloud": lambda o: 2,
       "host_followme": lambda o: 1 + 4 * (1 if o[7] < 0.5 else 0),
       "ca_followme": lambda o: 3 + 4 * (1 if o[7] < 0.5 else 0),
       "ca_nomig": lambda o: 3,
       # Fog follow-me: the service always lives on the Fog node of the current Edge server (migration 2 is ignored
       # while the host is already there or a migration is running); windows go to the host
       "host_fogfollowme": lambda o: 1 + 4 * 2,
       "ca_fogfollowme": lambda o: 3 + 4 * 2,
       # migration-aware Edge follow-me (distilled from the individual-reward MAPPO policy, seed 1): the service
       # always follows the patient to the current Edge server; a window goes to the service only when no live
       # migration is running and the probed delay to the host is below D/2, otherwise it is processed locally
       "ma_edge_followme": lambda o: (1 if (o[11] <= 0.024 and o[6] <= 0.519) else 0) + 4 * 1,
       # with n_normal=2 (normalOffload=1): action = target + 4 * (migration + 3 * routine), routine 1 = the routine
       # windows go to the service host. MA-EFM plus routine offload when the own routine queue is not empty
       "ma_efm_routine": lambda o: (1 if (o[11] <= 0.024 and o[6] <= 0.519) else 0)
                                   + 4 * (1 + 3 * (1 if (o[11] <= 0.024 and o[6] <= 0.519 and o[2] * 20 >= 1) else 0)),
       # greedy: offload a window to the host when the own analysis queue is not empty and the host is the current
       # Edge server (follow-me migration, one at a time); otherwise process it on the device
       "greedy_followme": lambda o: (1 if (o[1] * 5 >= 1 and o[7] > 0.5) else 0)
                                    + 4 * (1 if (o[7] < 0.5 and o[11] == 0) else 0)}


def run(job):
    seed, sim = job
    nn = 2 if int(sim.get("normalOffload", 0)) else 1
    env = EhealthMobileEnv(sim=sim, n_targets=4, n_normal=nn)
    rows = []
    for name, pol in POL.items():
        if nn == 1 and name == "ma_efm_routine":
            continue
        obs, _ = env.reset(seed=seed); done = False; ret = 0.0
        while not done:
            obs, r, term, _, info = env.step({a: pol(obs[a]) for a in env.possible_agents})
            ret += r["patient_0"]; done = all(term.values())
        rows.append({"policy": name, "seed": seed, "return": ret, **info["patient_0"]["episode"]})
    env.close()
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, nargs="+", default=[2001, 2002, 2003, 2004])
    p.add_argument("--mobScale", type=float, default=5.0)
    p.add_argument("--load", type=float, default=1.0)
    p.add_argument("--simTime", type=int, default=10000)
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--contention", type=int, default=0, help="1: FIFO queues on the wired links")
    p.add_argument("--set", nargs="*", default=[], help="extra simulator args key=value")
    p.add_argument("--out", default="")
    o = p.parse_args()
    sim = dict(mobScale=o.mobScale, load=o.load, simTime=o.simTime, contention=o.contention)
    sim.update(kv.split("=", 1) for kv in o.set)
    with Pool(o.jobs) as pool:
        rows = [r for rs in pool.map(run, [(s, sim) for s in o.seeds]) for r in rs]
    df = pd.DataFrame(rows)
    if o.out:
        df.to_csv(o.out, index=False)
    cols = ["return", "critical_mean_ms", "deadline_miss_rate", "normal_mean_ms", "migrations", "migration_MB", "backhaul_MB", "handovers"]
    print(df.groupby("policy")[cols].mean().sort_values("return", ascending=False).round(3).to_string())
