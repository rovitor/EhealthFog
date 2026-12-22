"""campaign_review: experiments requested by the internal co-author review (Dec 2026) of the Future Internet paper.
Simulator, scenarios, reward, policies and episode loop are those of exp7/campaign_mobile_v3.py (imported, not copied).
Additions, all on the experiment side (no change to the v1.3.0 simulator):
- ablation policies with the same capabilities as MA-EFM-R (routine offloading + capacity-scaled admission limit):
    host_followme_R      critical always to the host, Edge follow-me, routine to the host          (no D/2 test)
    host_fogfollowme_R   critical always to the host, Fog follow-me, routine to the host
    ca_followme_R        CriticalityAware critical rule, Edge follow-me, routine to the host
    ca_fogfollowme_R     CriticalityAware critical rule, Fog follow-me, routine to the host
    efmR_nomig           MA-EFM-R without the "no migration in progress" condition
    efmR_d03/d07/d10     MA-EFM-R with the host-delay threshold at 0.3D / 0.7D / 1.0D instead of D/2 (direct threshold
                         search without MARL); efmR_d05 = ma_efm_routine (0.519 from the tree)
  all run with the admission limit only (CAP_ONLY).
- scenario main_mob1 (mobility scale 1: real speeds).
- per-episode extra metrics from the per-window files (measured windows, emitted in [warmup, simTime)):
    miss at 10/30/50 ms, critical p99.9, P(L > 50/100/500 ms), worst-patient miss rate,
    conservation: critical windows generated (labels) vs completed, routine generated vs completed (Java counters),
    windows still unfinished when the episode ended (drain cap) = generated - completed.
- --keep-windows DIR: keeps each episode's per-window critical file (gzip) for figures and later analyses.
Usage (PC, from the project root):
  python results\\win\\review\\campaign_review.py --out results\\review\\fresh.csv --seeds 3001 ... --policies ... --jobs 3
"""
import argparse, gzip, os, shutil, sys, tempfile, time
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "exp7"))
import campaign_mobile_v3 as v3  # noqa: E402

A, ok = v3.A, v3.ok
thr = lambda x: (lambda o: o[11] <= 0.024 and o[6] <= x)
NEW = {
    "host_followme_R": lambda o: A(1, 1 if o[7] < 0.5 else 0, 1),
    "host_fogfollowme_R": lambda o: A(1, 2, 1),
    "ca_followme_R": lambda o: A(3, 1 if o[7] < 0.5 else 0, 1),
    "ca_fogfollowme_R": lambda o: A(3, 2, 1),
    "efmR_nomig": lambda o: A(1 if o[6] <= 0.519 else 0, 1, 1),
    "efmR_d03": lambda o: A(1 if thr(0.3)(o) else 0, 1, 1),
    "efmR_d07": lambda o: A(1 if thr(0.7)(o) else 0, 1, 1),
    "efmR_d10": lambda o: A(1 if thr(1.0)(o) else 0, 1, 1),
}
POL = {**v3.POL, **NEW}
ROUTINE = v3.ROUTINE | set(NEW)
CAP_ONLY = v3.CAP_ONLY | set(NEW)
SCENARIOS = {**v3.SCENARIOS, "main_mob1": dict(mobScale=1)}
DEADLINE = v3.DEADLINE


def extra(prefix, gw):
    cd = pd.read_csv(prefix + "_critical.csv")
    c = cd["latency_ms"].to_numpy()
    lab = pd.read_csv(prefix + "_labels.csv")
    r = {}
    for d in (10, 30, 50):
        r[f"miss_{d}ms"] = float((c > d).mean()) if len(c) else float("nan")
    for t in (50, 100, 500):
        r[f"p_gt_{t}ms"] = float((c > t).mean()) if len(c) else float("nan")
    r["critical_p999_ms"] = float(np.percentile(c, 99.9)) if len(c) else float("nan")
    if len(c):
        pm = cd.assign(m=cd.latency_ms > DEADLINE).groupby("patient").m.mean()
        r["miss_worst_patient"] = float(pm.max())
    # conservation (measured windows)
    try:
        M = gw.jvm.org.fog.test.perfeval.ehealth.Metrics
        cc, nc = list(M.criticalCounts()), list(M.normalCounts())
        r.update({"crit_gen": int(cc[0]), "crit_done_by_genend": int(cc[1]), "crit_done": int(cc[2]),
                  "crit_unfinished": int(cc[0] - cc[2]),
                  "norm_gen": int(nc[0]), "norm_done_by_genend": int(nc[1]), "norm_done": int(nc[2]),
                  "norm_unfinished": int(nc[0] - nc[2])})
    except Exception as e:  # Java counters unreachable: keep the label count (all labels, warm-up included)
        r["crit_gen_labels"] = int(len(lab))
        r["conservation_error"] = str(e)[:80]
    return r


def run(job):
    scen, seed, sim_time, pols, skip_nocap, keep = job
    rows = []
    tmp = tempfile.mkdtemp(prefix="review_")
    for cap in (False, True):
        names = [p for p in POL if (p in pols if pols else True) and (p in ROUTINE if cap else p not in CAP_ONLY | skip_nocap)]
        if not names:
            continue
        sim = {**v3.MAIN, **SCENARIOS[scen], "simTime": sim_time, **(v3.CAP if cap else {})}
        env = None
        for name in names:
            pol = POL[name]
            if env is None:
                env = v3.EhealthMobileEnv(sim=sim, n_targets=4, n_normal=2, reward=v3.RW)
            n_pat = int(env.sim_args["patients"])
            t0 = time.time()
            obs, _ = env.reset(seed=seed); done = False; ret = 0.0; timed_out = False
            while not done:
                if time.time() - t0 > v3.EP_TIMEOUT:
                    timed_out = True
                    break
                obs, r, term, _, info = env.step({a: pol(obs[a]) for a in env.possible_agents})
                ret += r["patient_0"]; done = all(term.values())
            wall = time.time() - t0
            pname = name + ("+cap" if cap else "")
            row = {"scenario": scen, "policy": pname, "seed": seed}
            if timed_out:
                env.close(); env = None
                row.update({"status": "timeout (saturated)", "wall_s": round(wall, 2), "patients": n_pat})
                print(scen, pname, seed, "TIMEOUT", f"{wall:.0f}s", flush=True)
            else:
                prefix = os.path.join(tmp, f"{name}_{int(cap)}")
                env._bridge.write_csv(prefix)
                row.update({"status": "ok", "return": ret, **info["patient_0"]["episode"], **v3.tails(prefix),
                            **extra(prefix, env._bridge._gw), "wall_s": round(wall, 2), "patients": n_pat})
                if keep and scen in keep:
                    os.makedirs(keep[scen], exist_ok=True)
                    with open(prefix + "_critical.csv", "rb") as f, \
                            gzip.open(os.path.join(keep[scen], f"{scen}_{pname}_{seed}_critical.csv.gz"), "wb") as g:
                        shutil.copyfileobj(f, g)
                print(scen, pname, seed, round(ret, 3), f"{wall:.0f}s", flush=True)
            rows.append(row)
        if env is not None:
            env.close()
    shutil.rmtree(tmp, ignore_errors=True)
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, nargs="+", default=list(range(2001, 2011)))
    p.add_argument("--scenarios", nargs="+", default=["main", "bg0", "bg0.8", "dev2700", "fastmob", "weakedge", "physionet5c"])
    p.add_argument("--policies", nargs="*", default=None)
    p.add_argument("--simTime", type=int, default=10000)
    p.add_argument("--jobs", type=int, default=3)
    p.add_argument("--out", required=True)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--skip-nocap", nargs="*", default=[])
    p.add_argument("--keep-windows", default=None, help="directory for per-window critical files")
    p.add_argument("--keep-scenarios", nargs="*", default=["main", "physionet5c"])
    o = p.parse_args()
    keep = {s: os.path.join(o.keep_windows, s) for s in o.keep_scenarios} if o.keep_windows else {}
    done = set()
    if o.resume and os.path.exists(o.out):
        d = pd.read_csv(o.out); done = set(zip(d.scenario, d.seed))
    jobs = [(s, k, o.simTime, o.policies, set(o.skip_nocap), keep) for s in o.scenarios for k in o.seeds if (s, k) not in done]
    print(f"{len(jobs)} jobs", flush=True)
    with Pool(o.jobs) as pool:
        for rows in pool.imap_unordered(run, jobs):
            df = pd.DataFrame(rows)
            if os.path.exists(o.out):
                cols = list(pd.read_csv(o.out, nrows=0).columns)
                new = [c for c in df.columns if c not in cols]
                if new:
                    old = pd.read_csv(o.out)
                    old.reindex(columns=cols + new).to_csv(o.out, index=False)
                    cols += new
                df = df.reindex(columns=cols)
            df.to_csv(o.out, mode="a", header=not os.path.exists(o.out), index=False)
    print("done", flush=True)
