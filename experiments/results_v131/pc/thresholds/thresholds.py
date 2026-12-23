"""thresholds: do the tree thresholds of MA-EFM (o11 <= 0.024, o6 <= 0.519) and the simplified rule of the paper
(o11 == 0: no migration in progress; o6 < 0.5: probed delay to host < D/2) give the same results?
Imports review/campaign_review.py (which imports exp7/campaign_mobile_v3.py); nothing is copied or modified. Policies:
  ma_edge_followme (MA-EFM)            vs ma_edge_followme_s
  ma_efm_routine+cap (MA-EFM-R+cap)    vs ma_efm_routine_s+cap
  fogR_efm+cap (fog-hosted, R, cap)    vs fogR_efm_s+cap
One job = one episode in its own JVM. Extra columns (decisions = patient x epoch, on the trajectory of that episode):
  n_dec, n_mig_band (0 < o11 <= 0.024), n_delay_band (0.5 <= o6 <= 0.519), n_disagree (the two conditions differ).
o11 is the migration time left in s, o6 the probed delay to the host / D.
Usage: python results\\win\\review\\thresholds\\thresholds.py --out FILE [--jobs 8] [--seeds ..] [--scenarios ..]  (always resumes)
"""
import argparse, os, sys
from multiprocessing import Pool
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import campaign_review as cr  # noqa: E402

A, ok = cr.A, cr.ok
ok_s = lambda o: o[11] == 0 and o[6] < 0.5
SIMPLE = {
    "ma_edge_followme_s": lambda o: A(1 if ok_s(o) else 0, 1),
    "ma_efm_routine_s": lambda o: A(1 if ok_s(o) else 0, 1, 1),
    "fogR_efm_s": lambda o: A(1 if ok_s(o) else 0, 2, 1),
}
ORIG = ["ma_edge_followme", "ma_efm_routine", "fogR_efm"]
NAMES = [n for o in ORIG for n in (o, o + "_s")]
CNT = dict(n_dec=0, n_mig_band=0, n_delay_band=0, n_disagree=0)


def counted(pol):
    def f(o):
        CNT["n_dec"] += 1
        CNT["n_mig_band"] += bool(0 < o[11] <= 0.024)
        CNT["n_delay_band"] += bool(0.5 <= o[6] <= 0.519)
        CNT["n_disagree"] += bool(ok(o)) != bool(ok_s(o))
        return pol(o)
    return f


# module level: also runs in the spawned workers
cr.POL = {n: counted({**cr.POL, **SIMPLE}[n]) for n in NAMES}
cr.ROUTINE = {n for n in NAMES if n != "ma_edge_followme" and n != "ma_edge_followme_s"}
cr.CAP_ONLY = set(cr.ROUTINE)


def run(job):
    scen, seed, name, sim_time = job
    CNT.update(dict.fromkeys(CNT, 0))
    rows = cr.run((scen, seed, sim_time, [name], set(), {}))
    assert len(rows) == 1, rows
    return {**rows[0], **CNT}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, nargs="+", default=list(range(2001, 2011)))
    p.add_argument("--scenarios", nargs="+", default=["main", "bg0", "bg0.8", "dev2700", "fastmob", "weakedge", "physionet5c"])
    p.add_argument("--policies", nargs="+", default=NAMES)
    p.add_argument("--simTime", type=int, default=10000)
    p.add_argument("--jobs", type=int, default=8)
    p.add_argument("--out", required=True)
    o = p.parse_args()
    done = set()
    if os.path.exists(o.out):
        d = pd.read_csv(o.out); done = set(zip(d.scenario, d.seed, d.policy.str.replace("+cap", "", regex=False)))
    jobs = [(s, k, n, o.simTime) for s in o.scenarios for k in o.seeds for n in o.policies if (s, k, n) not in done]
    print(f"{len(jobs)} jobs", flush=True)
    with Pool(o.jobs) as pool:
        for row in pool.imap_unordered(run, jobs):
            df = pd.DataFrame([row])
            if os.path.exists(o.out):
                cols = list(pd.read_csv(o.out, nrows=0).columns)
                if [c for c in df.columns if c not in cols]:
                    old = pd.read_csv(o.out)
                    cols += [c for c in df.columns if c not in cols]
                    old.reindex(columns=cols).to_csv(o.out, index=False)
                df = df.reindex(columns=cols)
            df.to_csv(o.out, mode="a", header=not os.path.exists(o.out), index=False)
    print("done", flush=True)
