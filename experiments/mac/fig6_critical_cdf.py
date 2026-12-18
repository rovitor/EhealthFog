"""Figure 6 data: per-window critical latencies on the main scenario (campaign_mobile setup, rw2 team reward).
Usage: python results/fig6_critical_cdf.py [--seeds 2001 ...] [--jobs 4] [--simTime 10000]
Writes results/fig6_critical_latency_main.csv (policy,seed,latency_ms), one row per critical window."""
import argparse, os, sys, tempfile
from multiprocessing import Pool
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src/EhealthFog/python")); sys.path.insert(0, str(ROOT / "src/EhealthFog/python/tests"))
import campaign_mobile as cm  # noqa: E402
from ehealth_marl import EhealthMobileEnv  # noqa: E402

# name -> (policy on obs, admission control)
POL = {
    "ca_fogfollowme": (cm.POL["ca_fogfollowme"], False),
    "ma_edge_followme": (cm.POL["ma_edge_followme"], False),
    "ma_efm_routine+cap": (cm.POL["ma_efm_routine"], True),
    "fogr_l+cap": (lambda o: cm.A(0, 2, 1), True),   # FogR-L: critical local, service to the Fog, routine to host
}
OUT = ROOT / "results/fig6_critical_latency_main.csv"


def run(job):
    seed, sim_time = job
    tmp = tempfile.mkdtemp(prefix="fig6_"); frames = []; summ = []
    for name, (pol, cap) in POL.items():
        sim = {**cm.MAIN, **cm.SCENARIOS["main"], "simTime": sim_time, **(cm.CAP if cap else {})}
        env = EhealthMobileEnv(sim=sim, n_targets=4, n_normal=2, reward=cm.RW)
        obs, _ = env.reset(seed=seed); done = False; ret = 0.0
        while not done:
            obs, r, term, _, info = env.step({a: pol(obs[a]) for a in env.possible_agents})
            ret += r["patient_0"]; done = all(term.values())
        prefix = os.path.join(tmp, name.replace("+", "_")); env._bridge.write_csv(prefix); env.close()
        c = pd.read_csv(prefix + "_critical.csv")["latency_ms"]
        frames.append(pd.DataFrame({"policy": name, "seed": seed, "latency_ms": c}))
        summ.append((name, seed, ret, info["patient_0"]["episode"]["critical_mean_ms"], c.mean(), len(c)))
        print(name, seed, round(ret, 2), len(c), flush=True)
    return pd.concat(frames), summ


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, nargs="+", default=list(range(2001, 2011)))
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--simTime", type=int, default=10000)
    p.add_argument("--out", default=str(OUT))
    o = p.parse_args()
    with Pool(o.jobs) as pool:
        res = pool.map(run, [(s, o.simTime) for s in o.seeds])
    pd.concat([r[0] for r in res]).sort_values(["policy", "seed"], kind="stable").to_csv(o.out, index=False)
    s = pd.DataFrame([x for r in res for x in r[1]], columns=["policy", "seed", "return", "ep_critical_mean_ms", "csv_mean_ms", "n"])
    print(s.groupby("policy")[["return", "ep_critical_mean_ms", "csv_mean_ms", "n"]].mean().round(3).to_string())
