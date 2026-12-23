"""Greedy evaluation of the 9-action MAPPO seed 5 (step 277800) on scenario main, no admission limit, simTime 10000.
load_agent and run_episode are those of results/mappo_campaign.py (same file as experiments/mac/mappo_campaign.py);
MAIN and RW are those of python/tests/campaign_mobile.py. A proxy around the environment logs obs and action of every
decision. Episode 2001 runs first and must reproduce the Mac return within 0.01, otherwise nothing else runs.
Usage: python results\\win\\review\\seed5\\eval_seed5.py [--jobs 5]
"""
import argparse, gzip, os, shutil, sys, tempfile, time
from multiprocessing import Pool
from pathlib import Path

W = Path(__file__).resolve().parent
ROOT = W.parents[3]
sys.path[:0] = [str(ROOT / "results"), str(W.parent)]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch as th  # noqa: E402
import mappo_campaign as mc  # noqa: E402
import campaign_review as cr  # noqa: E402   (per-window metrics: v3.tails, extra)

EXPECTED = {2001: -197.6508291363716, 2002: -198.4921, 2003: -189.9632, 2004: -204.0487, 2005: -197.0077, 2006: -201.2905}


class Recorder:
    """Passes everything to the environment; keeps the observation each action was taken on."""
    def __init__(self, env):
        self.env, self.possible_agents, self.obs, self.act = env, env.possible_agents, [], []

    def _keep(self, obs):
        self.cur = np.stack([obs[a] for a in self.possible_agents]).copy()

    def reset(self, seed):
        out = self.env.reset(seed=seed)
        self._keep(out[0])
        return out

    def step(self, actions):
        self.obs.append(self.cur)
        self.act.append([actions[a] for a in self.possible_agents])
        out = self.env.step(actions)
        self._keep(out[0])
        return out


def run(seed):
    th.set_num_threads(1)
    t0 = time.time()
    agent, n_targets, n_normal, n_agents, hid = mc.load_agent("results/win/review/seed5/run", 277800)
    env = mc.EhealthMobileEnv(sim={**mc.cm.MAIN, "simTime": 10000}, n_targets=n_targets, n_normal=n_normal, reward=mc.cm.RW)
    rec = Recorder(env)
    ret, ep = mc.run_episode(rec, agent, n_agents, hid, seed, "greedy", None, 2700)
    if ret is None:
        env.close()
        return {"seed": seed, "status": "timeout (saturated)"}
    tmp = tempfile.mkdtemp(prefix="seed5_")
    prefix = os.path.join(tmp, "e")
    env.write_csv(prefix)
    row = {"scenario": "main", "policy": "mappo_s5_277800", "mode": "greedy", "seed": seed, "status": "ok", "return": ret,
           **ep, **cr.v3.tails(prefix), **cr.extra(prefix, env._bridge._gw)}
    env.close()
    for k in ("critical", "decisions"):
        with open(f"{prefix}_{k}.csv", "rb") as f, gzip.open(W / "windows" / f"{seed}_{k}.csv.gz", "wb") as g:
            shutil.copyfileobj(f, g)
    shutil.rmtree(tmp, ignore_errors=True)
    np.savez_compressed(W / "actions" / f"{seed}.npz", obs=np.stack(rec.obs).astype(np.float32),
                        act=np.array(rec.act, dtype=np.int16))
    row["wall_s"] = round(time.time() - t0, 1)
    print(seed, repr(ret), f"{row['wall_s']}s", flush=True)
    return row


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--jobs", type=int, default=5)
    o = p.parse_args()
    rows = [run(2001)]
    diff = abs(rows[0].get("return", float("inf")) - EXPECTED[2001])
    pd.DataFrame(rows).to_csv(W / "seed5_greedy.csv", index=False)
    if diff > 0.01:
        print(f"SANITY FAILED: 2001 differs by {diff}", flush=True)
        sys.exit(2)
    print(f"SANITY OK: 2001 differs by {diff:.3g}", flush=True)
    with Pool(o.jobs) as pool:
        for r in pool.imap_unordered(run, range(2002, 2011)):
            rows.append(r)
            pd.DataFrame(rows).sort_values("seed").to_csv(W / "seed5_greedy.csv", index=False)
    for r in rows:
        if r["seed"] in EXPECTED and r["status"] == "ok":
            print("check", r["seed"], f"diff {r['return'] - EXPECTED[r['seed']]:+.5f}")
    print("done", flush=True)
