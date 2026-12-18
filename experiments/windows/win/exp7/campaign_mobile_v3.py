"""campaign_mobile_v3: copy of src/EhealthFog/python/tests/campaign_mobile.py (v2) for the exp7 experiments.
Changes from v2 (policies, reward, scenarios and episode loop are unchanged):
- tails() also returns metrics computed from the per-tuple CSV files, i.e. only the measured windows (emitted in
  [warmup, simTime)): critical_n_meas, critical_mean_meas_ms, deadline_miss_meas (latency_ms > deadline),
  normal_n_meas, normal_mean_meas_ms. The episode metrics of info["episode"] (critical, critical_mean_ms,
  deadline_miss_rate, normal_mean_ms) count every delivered window, warm-up included.
- POL adds two Fog rules (as gate.py): fogR_local = A(0, 2, 1), fogR_efm = A(1 if ok(o) else 0, 2, 1); both in ROUTINE.
- scenarios main_p25 / main_p100 (main with patients=25 / 100) for the scalability runs.
- --policies: run only these policies (names without "+cap"); --tag-wall adds wall_s (seconds per episode).
Usage: python results/win/exp7/campaign_mobile_v3.py --out results/exp7/campaign_v3.csv --seeds ... --scenarios ...
"""
import argparse, os, sys, tempfile, time
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import pandas as pd

EHF = Path(__file__).resolve().parents[3] / "src" / "EhealthFog"
sys.path.insert(0, str(EHF / "python"))
from ehealth_marl import EhealthMobileEnv  # noqa: E402

DEADLINE = 20.0
TRACE = str(EHF / "dataset" / "mitdb_abnormal_beats.txt")
MAIN = dict(mobScale=5, load=1.4, contention=1, bgUtil=0.5, migPriority=1, liveMigration=1)
SCENARIOS = {
    "main": {},
    "bg0": dict(bgUtil=0.0),
    "bg0.8": dict(bgUtil=0.8),
    "dev2700": dict(devMips=2700),
    "fastmob": dict(mobScale=15),
    "weakedge": dict(edgeServerMips=3000),
    "physionet": dict(anomalyTrace=TRACE),
    "physionet5": dict(anomalyTrace=TRACE, anomalyTraceRate=0.05),
    "physionet5c": dict(anomalyTrace=TRACE, anomalyTraceRate=0.05, anomalyTraceClip=0.15),
    "main_p25": dict(patients=25),
    "main_p100": dict(patients=100),
}
RW = dict(alpha=2.0, eta=0.01, beta=0.5, delta=0.0, lcap=5.0)   # team rw2 return
CAP = dict(routineCapPerKmips=0.5, rejectRtt=1)


def A(t, m, n=0):
    """target + migration + routine target -> action index (n_targets=4, n_normal=2)."""
    return t + 4 * (m + 3 * n)


ok = lambda o: o[11] <= 0.024 and o[6] <= 0.519   # no live migration running and delay to host < D/2
POL = {
    "local": lambda o: A(0, 0),
    "cloud": lambda o: A(2, 0),
    "ca_nomig": lambda o: A(3, 0),
    "ca_followme": lambda o: A(3, 1 if o[7] < 0.5 else 0),
    "ca_fogfollowme": lambda o: A(3, 2),
    "host_followme": lambda o: A(1, 1 if o[7] < 0.5 else 0),
    "host_fogfollowme": lambda o: A(1, 2),
    "greedy_followme": lambda o: A(1 if (o[1] * 5 >= 1 and o[7] > 0.5) else 0, 1 if (o[7] < 0.5 and o[11] == 0) else 0),
    "ma_edge_followme": lambda o: A(1 if ok(o) else 0, 1),
    "ma_efm_routine_q": lambda o: A(1 if ok(o) else 0, 1, 1 if (ok(o) and o[2] * 20 >= 1) else 0),
    "ma_efm_routine": lambda o: A(1 if ok(o) else 0, 1, 1),
    "fogR_local": lambda o: A(0, 2, 1),
    "fogR_efm": lambda o: A(1 if ok(o) else 0, 2, 1),
}
ROUTINE = {"ma_efm_routine_q", "ma_efm_routine", "fogR_local", "fogR_efm"}
CAP_ONLY = {"fogR_local", "fogR_efm"}   # as gate.py on the Mac: Fog rules always with CAP (no pass without cap)
EP_TIMEOUT = 900.0   # wall seconds per episode; longer episodes (saturated queues) -> status "timeout (saturated)", no metrics


def tails(prefix):
    cd = pd.read_csv(prefix + "_critical.csv")
    nd = pd.read_csv(prefix + "_normal.csv")
    c = cd["latency_ms"].to_numpy()
    n = nd[nd.columns[-1]].to_numpy()
    q = lambda x, p: float(np.percentile(x, p)) if len(x) else float("nan")
    m = lambda x: float(x.mean()) if len(x) else float("nan")
    return {"critical_p95_ms": q(c, 95), "critical_p99_ms": q(c, 99), "normal_p95_ms": q(n, 95), "normal_p99_ms": q(n, 99),
            "critical_n_meas": int(len(c)), "critical_mean_meas_ms": m(c),
            "deadline_miss_meas": float((c > DEADLINE).mean()) if len(c) else float("nan"),
            "normal_n_meas": int(len(n)), "normal_mean_meas_ms": m(n),
            "critical_emit_min_ms": float(cd["emit_ms"].min()) if len(c) else float("nan")}


def run(job):
    scen, seed, sim_time, pols, skip_nocap = job
    rows = []
    tmp = tempfile.mkdtemp(prefix="campaign_v3_")
    for cap in (False, True):
        names = [p for p in POL if (p in pols if pols else True) and (p in ROUTINE if cap else p not in CAP_ONLY | skip_nocap)]
        if not names:
            continue
        sim = {**MAIN, **SCENARIOS[scen], "simTime": sim_time, **(CAP if cap else {})}
        env = None
        for name in names:
            pol = POL[name]
            if env is None:
                env = EhealthMobileEnv(sim=sim, n_targets=4, n_normal=2, reward=RW)
            n_pat = int(env.sim_args["patients"])
            t0 = time.time()
            obs, _ = env.reset(seed=seed); done = False; ret = 0.0; timed_out = False
            while not done:
                if time.time() - t0 > EP_TIMEOUT:
                    timed_out = True
                    break
                obs, r, term, _, info = env.step({a: pol(obs[a]) for a in env.possible_agents})
                ret += r["patient_0"]; done = all(term.values())
            wall = time.time() - t0
            row = {"scenario": scen, "policy": name + ("+cap" if cap else ""), "seed": seed}
            if timed_out:
                env.close(); env = None   # the JVM is mid-episode: start a fresh one for the next policy
                row.update({"status": "timeout (saturated)", "wall_s": round(wall, 2), "patients": n_pat})
                print(scen, row["policy"], seed, "TIMEOUT", f"{wall:.0f}s", flush=True)
            else:
                prefix = os.path.join(tmp, f"{name}_{int(cap)}")
                env._bridge.write_csv(prefix)
                row.update({"status": "ok", "return": ret, **info["patient_0"]["episode"], **tails(prefix),
                            "wall_s": round(wall, 2), "patients": n_pat})
                print(scen, row["policy"], seed, round(ret, 3), f"{wall:.0f}s", flush=True)
            rows.append(row)
        if env is not None:
            env.close()
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, nargs="+", default=list(range(2001, 2011)))
    p.add_argument("--scenarios", nargs="+", default=["main", "bg0", "bg0.8", "dev2700", "fastmob", "weakedge", "physionet5c"])
    p.add_argument("--policies", nargs="*", default=None)
    p.add_argument("--simTime", type=int, default=10000)
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--out", required=True)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--skip-nocap", nargs="*", default=[], help="policies to run only with CAP (no pass without cap)")
    o = p.parse_args()
    done = set()
    if o.resume and os.path.exists(o.out):
        d = pd.read_csv(o.out); done = set(zip(d.scenario, d.seed))
    jobs = [(s, k, o.simTime, o.policies, set(o.skip_nocap)) for s in o.scenarios for k in o.seeds if (s, k) not in done]
    print(f"{len(jobs)} jobs", flush=True)
    with Pool(o.jobs) as pool:
        for rows in pool.imap_unordered(run, jobs):
            df = pd.DataFrame(rows)
            if os.path.exists(o.out):   # keep the column order of the file (a timeout row may come first in a job)
                cols = list(pd.read_csv(o.out, nrows=0).columns)
                new = [c for c in df.columns if c not in cols]
                if new:   # e.g. status in a file started by an older version: rewrite it with the union of columns
                    old = pd.read_csv(o.out)
                    if "status" in new:
                        old["status"] = "ok"
                    old.reindex(columns=cols + new).to_csv(o.out, index=False)
                    cols += new
                df = df.reindex(columns=cols)
            df.to_csv(o.out, mode="a", header=not os.path.exists(o.out), index=False)
    df = pd.read_csv(o.out)
    cols = ["return", "critical_mean_meas_ms", "critical_p99_ms", "deadline_miss_meas", "normal_mean_meas_ms",
            "migrations", "wall_s"]
    print(df.groupby(["scenario", "policy"])[cols].mean().round(3).to_string())
