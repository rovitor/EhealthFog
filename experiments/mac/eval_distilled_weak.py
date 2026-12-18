"""Evaluate the rule distilled from the greedy routine MAPPO policy with admission control: a constant action,
critical target = own device, migration = to the current Edge's Fog node, routine windows = to the service host
(A(0, 2, 1) in campaign_mobile's encoding), with CAP (routineCapPerKmips 0.5, rejectRtt 1), on weakedge and main,
seeds 2001-2010, with campaign_mobile.py's environment setup and tails(). -> results/eval_distilled_weak.csv
"""
import csv, os, sys, tempfile
from multiprocessing import Pool
from pathlib import Path

P = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P / "src" / "EhealthFog" / "python"))
sys.path.insert(0, str(P / "src" / "EhealthFog" / "python" / "tests"))
import campaign_mobile as cm  # noqa: E402
from ehealth_marl import EhealthMobileEnv  # noqa: E402

RULES = {"distilled_mappo_cap": lambda o: cm.A(0, 2, 1)}   # constant: device / to Fog / routine to host


def run(job):
    scen, seed = job
    sim = {**cm.MAIN, **cm.SCENARIOS[scen], "simTime": 10000, **cm.CAP}
    env = EhealthMobileEnv(sim=sim, n_targets=4, n_normal=2, reward=cm.RW)
    rows, tmp = [], tempfile.mkdtemp(prefix="distill_")
    for name, pol in RULES.items():
        obs, _ = env.reset(seed=seed); done = False; ret = 0.0
        while not done:
            obs, r, term, _, info = env.step({a: pol(obs[a]) for a in env.possible_agents})
            ret += r["patient_0"]; done = all(term.values())
        prefix = os.path.join(tmp, name); env._bridge.write_csv(prefix)
        rows.append({"scenario": scen, "policy": name, "seed": seed, "return": ret,
                     **info["patient_0"]["episode"], **cm.tails(prefix)})
        print(scen, name, seed, round(ret, 2), flush=True)
    env.close()
    return rows


if __name__ == "__main__":
    jobs = [(s, k) for s in ("weakedge", "main") for k in range(2001, 2011)]
    with Pool(5) as pool:
        rows = [r for rs in pool.map(run, jobs) for r in rs]
    out = P / "results" / "eval_distilled_weak.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print("wrote", out)
