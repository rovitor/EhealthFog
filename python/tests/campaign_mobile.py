"""Validation campaign of the fixed and distilled policies on the mobile scenario: every scenario x policy x episode
seed, with mean and tail (p95/p99) latencies from the per-tuple CSV files of each episode.

Usage: python3 tests/campaign_mobile.py --out results/campaign.csv [--seeds 2001 2002 2003 2004] [--jobs 4]
           [--scenarios main bg0 ...] [--simTime 10000]
Each finished (scenario, seed) job is appended to the CSV, so an interrupted campaign can be resumed with --resume.
"""
import argparse, os, sys, tempfile
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ehealth_marl import EhealthMobileEnv  # noqa: E402

# main scenario of the paper; the others change one factor
MAIN = dict(mobScale=5, load=1.4, contention=1, bgUtil=0.5, migPriority=1, liveMigration=1)
SCENARIOS = {
    "main": {},
    "bg0": dict(bgUtil=0.0),
    "bg0.8": dict(bgUtil=0.8),
    "dev2700": dict(devMips=2700),
    "fastmob": dict(mobScale=15),
    "weakedge": dict(edgeServerMips=3000),
    # labels from MIT-BIH beat annotations instead of independent 5% draws (bursty, per-patient heterogeneity)
    "physionet": dict(anomalyTrace=str(Path(__file__).resolve().parents[2] / "dataset" / "mitdb_abnormal_beats.txt")),
    # same traces, whole abnormal runs thinned so the mean abnormal rate is 5% as in main (bursts and patient ranking kept)
    "physionet5": dict(anomalyTrace=str(Path(__file__).resolve().parents[2] / "dataset" / "mitdb_abnormal_beats.txt"), anomalyTraceRate=0.05),
    # as physionet5, but each record's abnormal fraction is first clipped at 15% (max patient ~12% after scaling)
    "physionet5c": dict(anomalyTrace=str(Path(__file__).resolve().parents[2] / "dataset" / "mitdb_abnormal_beats.txt"), anomalyTraceRate=0.05, anomalyTraceClip=0.15),
}
RW = dict(alpha=2.0, eta=0.01, beta=0.5, delta=0.0, lcap=5.0)   # team rw2 return
CAP = dict(routineCapPerKmips=0.5, rejectRtt=1)   # admission control of routine windows, limit scaled to server MIPS


def A(t, m, n=0):
    """target + migration + routine target -> action index (n_targets=4, n_normal=2)."""
    return t + 4 * (m + 3 * n)


ok = lambda o: o[11] <= 0.024 and o[6] <= 0.519   # no live migration running and delay to host < D/2
POL = {
    "local": lambda o: A(0, 0),
    "cloud": lambda o: A(2, 0),
    "ca_nomig": lambda o: A(3, 0),                                   # Sensors CriticalityAware rule, fixed host
    "ca_followme": lambda o: A(3, 1 if o[7] < 0.5 else 0),
    "ca_fogfollowme": lambda o: A(3, 2),
    "host_followme": lambda o: A(1, 1 if o[7] < 0.5 else 0),
    "host_fogfollowme": lambda o: A(1, 2),
    "greedy_followme": lambda o: A(1 if (o[1] * 5 >= 1 and o[7] > 0.5) else 0, 1 if (o[7] < 0.5 and o[11] == 0) else 0),
    "ma_edge_followme": lambda o: A(1 if ok(o) else 0, 1),           # MA-EFM, distilled from MAPPO seed 1
    "ma_efm_routine_q": lambda o: A(1 if ok(o) else 0, 1, 1 if (ok(o) and o[2] * 20 >= 1) else 0),
    "ma_efm_routine": lambda o: A(1 if ok(o) else 0, 1, 1),          # MA-EFM + every routine window to the host
}
# policies that send routine windows to the servers run twice: without and with admission control
ROUTINE = {"ma_efm_routine_q", "ma_efm_routine"}


def tails(prefix):
    c = pd.read_csv(prefix + "_critical.csv")["latency_ms"].to_numpy()
    n = pd.read_csv(prefix + "_normal.csv")
    n = n[n.columns[-1]].to_numpy()
    q = lambda x, p: float(np.percentile(x, p)) if len(x) else float("nan")
    return {"critical_p95_ms": q(c, 95), "critical_p99_ms": q(c, 99), "normal_p95_ms": q(n, 95), "normal_p99_ms": q(n, 99)}


def run(job):
    scen, seed, sim_time = job
    rows = []
    tmp = tempfile.mkdtemp(prefix="campaign_")
    for cap in (False, True):
        sim = {**MAIN, **SCENARIOS[scen], "simTime": sim_time, **(CAP if cap else {})}
        env = EhealthMobileEnv(sim=sim, n_targets=4, n_normal=2, reward=RW)
        for name, pol in POL.items():
            if cap and name not in ROUTINE:
                continue
            obs, _ = env.reset(seed=seed); done = False; ret = 0.0
            while not done:
                obs, r, term, _, info = env.step({a: pol(obs[a]) for a in env.possible_agents})
                ret += r["patient_0"]; done = all(term.values())
            prefix = os.path.join(tmp, f"{name}_{int(cap)}")
            env._bridge.write_csv(prefix)
            rows.append({"scenario": scen, "policy": name + ("+cap" if cap else ""), "seed": seed, "return": ret,
                         **info["patient_0"]["episode"], **tails(prefix)})
            print(scen, rows[-1]["policy"], seed, round(ret, 1), flush=True)
        env.close()
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, nargs="+", default=[2001, 2002, 2003, 2004])
    p.add_argument("--scenarios", nargs="+", default=list(SCENARIOS))
    p.add_argument("--simTime", type=int, default=10000)
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--out", required=True)
    p.add_argument("--resume", action="store_true")
    o = p.parse_args()
    done = set()
    if o.resume and os.path.exists(o.out):
        d = pd.read_csv(o.out); done = set(zip(d.scenario, d.seed))
    jobs = [(s, k, o.simTime) for s in o.scenarios for k in o.seeds if (s, k) not in done]
    with Pool(o.jobs) as pool:
        for rows in pool.imap_unordered(run, jobs):
            df = pd.DataFrame(rows)
            df.to_csv(o.out, mode="a", header=not os.path.exists(o.out), index=False)
    df = pd.read_csv(o.out)
    cols = ["return", "critical_mean_ms", "critical_p99_ms", "deadline_miss_rate", "normal_mean_ms", "normal_p99_ms",
            "migrations", "backhaul_MB"]
    print(df.groupby(["scenario", "policy"])[cols].mean().round(2).to_string())
