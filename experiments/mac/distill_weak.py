"""Log (observation, greedy action) of the routine MAPPO policy with admission control (pilot_dev2700_norm_eta01_mappo_s1,
checkpoint 277800, n_normal 2, CAP as campaign_v2) on the campaign scenarios, for decision-tree distillation.
The policy has n_targets=3, so an action a decodes as target = a % 3, migration = (a // 3) % 3, routine = a // 9.
Usage: python results/distill_weak.py  -> results/distill_weak.npz (obs, action, target, migration, routine, scenario, seed, t, agent)
"""
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import torch as th

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mappo_campaign as mc  # noqa: E402  (load_agent, campaign env settings)

POL = "mappo_routine_277800+cap"
JOBS = [("weakedge", s) for s in range(2001, 2011)] + [("main", s) for s in range(2001, 2006)]


def log(job):
    scen, seed = job
    run_dir, step, _, cap = mc.POLICIES[POL]
    agent, n_targets, n_normal, n_agents, hid = mc.load_agent(run_dir, step)
    sim = {**mc.cm.MAIN, **mc.cm.SCENARIOS[scen], "simTime": 10000, **(mc.cm.CAP if cap else {})}
    env = mc.EhealthMobileEnv(sim=sim, n_targets=n_targets, n_normal=n_normal, reward=mc.cm.RW)
    obs, _ = env.reset(seed=seed)
    agents = env.possible_agents
    eye, h = th.eye(n_agents), th.zeros(n_agents, hid)
    O, A, T = [], [], []
    done, t, ret = False, 0, 0.0
    while not done:
        o = np.stack([obs[a] for a in agents]).astype(np.float32)
        with th.no_grad():
            logits, h = agent(th.cat([th.tensor(o), eye], dim=1), h)
        act = logits.argmax(dim=1).numpy()
        O.append(o); A.append(act); T.append(np.full(n_agents, t))
        obs, r, term, _, info = env.step({a: int(act[i]) for i, a in enumerate(agents)})
        ret += r[agents[0]]; done = all(term.values()); t += 1
    env.close()
    print(scen, seed, "return", round(ret, 2), "steps", t, flush=True)
    return scen, seed, np.concatenate(O), np.concatenate(A), np.concatenate(T), n_agents, n_targets


if __name__ == "__main__":
    with Pool(5) as pool:
        res = pool.map(log, JOBS)
    obs = np.concatenate([r[2] for r in res]); act = np.concatenate([r[3] for r in res])
    nt = res[0][6]
    np.savez_compressed(Path(__file__).resolve().parent / "distill_weak.npz", obs=obs, action=act,
                        target=act % nt, migration=(act // nt) % 3, routine=act // (nt * 3),
                        scenario=np.concatenate([np.full(len(r[3]), r[0]) for r in res]),
                        seed=np.concatenate([np.full(len(r[3]), r[1]) for r in res]),
                        t=np.concatenate([r[4] for r in res]),
                        agent=np.concatenate([np.tile(np.arange(r[5]), len(r[3]) // r[5]) for r in res]))
    print("saved", len(act), "decisions")
