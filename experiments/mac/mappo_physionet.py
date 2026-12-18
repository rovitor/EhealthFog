"""Greedy MAPPO policies on the "physionet" scenario (campaign_mobile MAIN + anomalyTrace: criticality labels from
MIT-BIH beat annotations), seeds 2001-2010, team rw2 return, same setup as mappo_campaign.py / cap_train_eval.py.
Writes per-episode rows to results/mappo_physionet.csv and the greedy action distributions to
results/mappo_physionet_actions.txt.  Usage: python results/mappo_physionet.py [scenario] [policy,policy,...] [policy:seed,...]"""
import csv, os, sys, tempfile
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import torch as th
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mappo_campaign as mc  # noqa: E402

SCEN = sys.argv[1] if len(sys.argv) > 1 else "physionet"
SEEDS = {}   # policy -> seeds (main process only; passed to the workers), default 2001-2010
POLICIES = {   # name -> (run dir, checkpoint, admission control)
    "mappo_s1_177000": ("results/pilot_l14mix_mappo", 177000, False),
    "cap_main_s1+cap": ("results/pilot_cap_main_s1", 277800, True),
    "cap_weakedge_s1+cap": ("results/pilot_cap_weakedge_s1", 277800, True),
}
COLS = ["scenario", "policy", "seed", "return", "critical", "critical_mean_ms", "critical_p95_ms", "critical_p99_ms",
        "deadline_miss_rate", "normal_mean_ms", "normal_p95_ms", "normal_p99_ms", "migrations", "backhaul_MB"]


def run(job):
    pol, seeds = job
    run_dir, step, cap = POLICIES[pol]
    agent, n_targets, n_normal, n_agents, hid = mc.load_agent(run_dir, step)
    sim = {**mc.cm.MAIN, **mc.cm.SCENARIOS[SCEN], "simTime": 10000, **(mc.cm.CAP if cap else {})}
    env = mc.EhealthMobileEnv(sim=sim, n_targets=n_targets, n_normal=n_normal, reward=mc.cm.RW)
    tmp = tempfile.mkdtemp(prefix="physionet_"); rows, acts = [], []
    for seed in seeds:
        obs, _ = env.reset(seed=seed); agents = env.possible_agents
        eye, h = th.eye(n_agents), th.zeros(n_agents, hid); done, ret = False, 0.0
        while not done:
            o = th.tensor(np.stack([obs[a] for a in agents]), dtype=th.float32)
            with th.no_grad():
                logits, h = agent(th.cat([o, eye], dim=1), h)
            act = logits.argmax(dim=1).numpy(); acts.append(act)
            obs, r, term, _, info = env.step({a: int(act[i]) for i, a in enumerate(agents)})
            ret += r[agents[0]]; done = all(term.values())
        prefix = os.path.join(tmp, f"{seed}"); env._bridge.write_csv(prefix)
        rows.append({"scenario": SCEN, "policy": pol, "seed": seed, "return": ret, **info[agents[0]]["episode"],
                     **mc.cm.tails(prefix)})
        print(pol, seed, round(ret, 2), flush=True)
    env.close()
    a = np.concatenate(acts); v, c = np.unique(a, return_counts=True)
    lines = [f"{pol}: {run_dir} checkpoint {step}, n_targets {n_targets}, n_normal {n_normal}, cap {cap}, "
             f"{len(a)} greedy decisions; a = target + {n_targets}*migration" + (f" + {3*n_targets}*routine" if n_normal > 1 else "")]
    for x, n in sorted(zip(v, c), key=lambda z: -z[1]):
        lines.append(f"  a={x:2d} (target {x % n_targets}, migration {(x // n_targets) % 3}"
                     + (f", routine {x // (3 * n_targets)}" if n_normal > 1 else "") + f"): {n / len(a):.4f}")
    return rows, "\n".join(lines)


if __name__ == "__main__":
    pols = sys.argv[2].split(",") if len(sys.argv) > 2 else list(POLICIES)
    for x in (sys.argv[3].split(",") if len(sys.argv) > 3 else []):   # policy:seed for a one-seed check run
        k, v = x.split(":"); SEEDS[k] = [int(v)]
    with Pool(len(pols)) as pool:
        res = pool.map(run, [(p, SEEDS.get(p, list(range(2001, 2011)))) for p in pols])
    out = mc.P / "results" / f"mappo_{SCEN}.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore"); w.writeheader()
        for rows, _ in res:
            w.writerows(rows)
    (mc.P / "results" / f"mappo_{SCEN}_actions.txt").write_text("\n".join(t for _, t in res) + "\n")
    print("\n".join(t for _, t in res))
