"""Weak-Edge p99 study: MA-EFM-R+cap with the routine windows gated by host state (agent-side, from observations).
Usage: python3 gate.py out.csv scenario[,scenario] seeds... """
import sys, os
REPO = os.environ.get("EHEALTHFOG_REPO", os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")))
sys.path.insert(0, os.path.join(REPO,'python')); sys.path.insert(0, os.path.join(REPO,'python','tests'))
from multiprocessing import Pool
import numpy as np, pandas as pd, tempfile, os
from ehealth_marl import EhealthMobileEnv
MAIN = dict(mobScale=5, load=1.4, contention=1, bgUtil=0.5, migPriority=1, liveMigration=1)
SC = {"main": {}, "weakedge": dict(edgeServerMips=3000), "dev2700": dict(devMips=2700), "bg0": dict(bgUtil=0.0), "bg0.8": dict(bgUtil=0.8), "fastmob": dict(mobScale=15), "physionet": dict(anomalyTrace=os.path.join(REPO,'dataset','mitdb_abnormal_beats.txt')), "physionet5": dict(anomalyTrace=os.path.join(REPO,'dataset','mitdb_abnormal_beats.txt'), anomalyTraceRate=0.05), "physionet5c": dict(anomalyTrace=os.path.join(REPO,'dataset','mitdb_abnormal_beats.txt'), anomalyTraceRate=0.05, anomalyTraceClip=0.15)}
CAP = dict(routineCapPerKmips=0.5, rejectRtt=1)
RW = dict(alpha=2.0, eta=0.01, beta=0.5, delta=0.0, lcap=5.0)
A = lambda t, m, n=0: t + 4 * (m + 3 * n)
ok = lambda o: o[11] <= 0.024 and o[6] <= 0.519
POL = {
  "efm": lambda o: A(1 if ok(o) else 0, 1, 0),
  "efmR": lambda o: A(1 if ok(o) else 0, 1, 1),
  "efmR_u0.3": lambda o: A(1 if ok(o) else 0, 1, 1 if (ok(o) and o[4] < 0.3) else 0),
  "efmR_u0.5": lambda o: A(1 if ok(o) else 0, 1, 1 if (ok(o) and o[4] < 0.5) else 0),
  "efmR_u0.7": lambda o: A(1 if ok(o) else 0, 1, 1 if (ok(o) and o[4] < 0.7) else 0),
  "efmR_q0": lambda o: A(1 if ok(o) else 0, 1, 1 if (ok(o) and o[5] == 0) else 0),
  "efmR_q2": lambda o: A(1 if ok(o) else 0, 1, 1 if (ok(o) and o[5] * 20 <= 2) else 0),
  "efmR_q4": lambda o: A(1 if ok(o) else 0, 1, 1 if (ok(o) and o[5] * 20 <= 4) else 0),
  "fogR_local": lambda o: A(0, 2, 1),
  "fogR_efm": lambda o: A(1 if ok(o) else 0, 2, 1),
  "efmR_d0.25": lambda o: A(1 if ok(o) else 0, 1, 1 if (ok(o) and o[6] <= 0.25) else 0),
}
from campaign_mobile import tails
def run(job):
    sc, name, seed = job
    tmp = tempfile.mkdtemp()
    scd = SC[sc] if sc in SC else dict(edgeServerMips=int(sc[1:]))
    sim = {**MAIN, **scd, **(CAP if name != "efm" else {})}
    env = EhealthMobileEnv(sim=sim, n_targets=4, n_normal=2, reward=RW)
    obs, _ = env.reset(seed=seed); done = False; ret = 0.0; pol = POL[name]
    while not done:
        obs, r, term, _, info = env.step({a: pol(obs[a]) for a in env.possible_agents}); ret += r["patient_0"]; done = all(term.values())
    row = {"sc": sc, "pol": name, "seed": seed, "return": ret, **info["patient_0"]["episode"]}
    prefix = os.path.join(tmp, "ep"); env._bridge.write_csv(prefix); row.update(tails(prefix))
    env.close(); print(sc, name, seed, round(ret, 1), round(row["critical_p99_ms"], 1), flush=True)
    return row
if __name__ == "__main__":
    out, scs, seeds = sys.argv[1], sys.argv[2].split(","), [int(s) for s in sys.argv[3:]]
    only = os.environ.get("POLS"); pols = only.split(",") if only else list(POL)
    jobs = [(s, p, sd) for s in scs for p in pols for sd in seeds]
    rows = []
    with Pool(4) as p:
        for r in p.imap_unordered(run, jobs):
            rows.append(r); pd.DataFrame(rows).to_csv(out, index=False)
    df = pd.DataFrame(rows)
    cols = ["return", "critical_mean_ms", "critical_p99_ms", "deadline_miss_rate", "normal_mean_ms", "normal_p99_ms"]
    print(df.groupby(["sc", "pol"])[cols].mean().round(2).to_string())
