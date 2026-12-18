"""Stochastic evaluation of a MAPPO checkpoint (copy of results/cap_train_eval.py, stochastic mode of
results/mappo_campaign.py): one sampled action per agent and step, torch generator seeded per episode with
crc32("<policy>|<scenario>|<seed>"), policy = "<tag>@<step>".
Usage: python results/win/cap_train_eval_stochastic.py <tag> <pilot dir> <scenario> [<checkpoint step>]
- scenario: campaign_mobile.py's MAIN + SCENARIOS[scenario] + CAP, team rw2 return RW, seeds 2001-2010, with tails()
- appends per-episode rows to results/cap_train_eval_stochastic.csv
- action distribution (a = target + 3*migration + 9*routine) -> results/cap_train_<tag>_stochastic_actions.txt
"""
import csv, glob, os, sys, tempfile, zlib
from pathlib import Path

import numpy as np
import torch as th

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mappo_campaign as mc  # noqa: E402

COLS = ["tag", "scenario", "checkpoint", "mode", "seed", "return", "critical", "critical_mean_ms", "critical_p95_ms",
        "critical_p99_ms", "deadline_miss_rate", "normal_mean_ms", "normal_p95_ms", "normal_p99_ms", "migrations",
        "migration_MB", "backhaul_MB", "handovers"]


def main(tag, pilot, scen, want=None):
    P = mc.P
    steps = sorted(int(os.path.basename(d)) for d in glob.glob(str(P / pilot / "models" / "mappo_seed*" / "*"))
                   if os.path.basename(d).isdigit())
    step = steps[-1] if want is None else int(want)
    assert step in steps, (step, steps)
    agent, n_targets, n_normal, n_agents, hid = mc.load_agent(pilot, step)
    assert n_targets == 3 and n_normal == 2
    sim = {**mc.cm.MAIN, **mc.cm.SCENARIOS[scen], "simTime": 10000, **mc.cm.CAP}
    env = mc.EhealthMobileEnv(sim=sim, n_targets=n_targets, n_normal=n_normal, reward=mc.cm.RW)
    tmp = tempfile.mkdtemp(prefix="cap_eval_stoch_")
    out = P / "results" / "cap_train_eval_stochastic.csv"
    pol = f"{tag}@{step}"
    A = []
    for seed in range(2001, 2011):
        gen = th.Generator().manual_seed(zlib.crc32(f"{pol}|{scen}|{seed}".encode()))
        obs, _ = env.reset(seed=seed)
        agents = env.possible_agents
        eye, h = th.eye(n_agents), th.zeros(n_agents, hid)
        done, ret = False, 0.0
        while not done:
            o = np.stack([obs[a] for a in agents]).astype(np.float32)
            with th.no_grad():
                logits, h = agent(th.cat([th.tensor(o), eye], dim=1), h)
            act = th.multinomial(th.softmax(logits, dim=1), 1, generator=gen).squeeze(1).numpy()
            A.append(act)
            obs, r, term, _, info = env.step({a: int(act[i]) for i, a in enumerate(agents)})
            ret += r[agents[0]]; done = all(term.values())
        prefix = os.path.join(tmp, f"{tag}_{seed}"); env._bridge.write_csv(prefix)
        row = {"tag": tag, "scenario": scen, "checkpoint": step, "mode": "stochastic", "seed": seed, "return": ret,
               **info[agents[0]]["episode"], **mc.cm.tails(prefix)}
        with open(out, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
            if f.tell() == 0:
                w.writeheader()
            w.writerow(row)
        print(tag, scen, step, seed, round(ret, 2), flush=True)
    env.close()
    a = np.concatenate(A)
    lines = [f"{tag}: scenario {scen}, checkpoint {step}, stochastic, seeds 2001-2010, {len(a)} decisions",
             "action a = target + 3*migration + 9*routine (target 0 device/1 host/2 Cloud; migration 0 keep/1 to "
             "current Edge/2 to its Fog; routine 0 device/1 host)", "action distribution:"]
    v, c = np.unique(a, return_counts=True)
    for x, n in sorted(zip(v, c), key=lambda z: -z[1]):
        lines.append(f"  a={x:2d} (target {x % 3}, migration {(x // 3) % 3}, routine {x // 9}): {n / len(a):.4f}")
    for lab, y in (("target", a % 3), ("migration", (a // 3) % 3), ("routine", a // 9)):
        vv, cc = np.unique(y, return_counts=True)
        lines.append(f"{lab}: " + ", ".join(f"{p}: {q / len(y):.4f}" for p, q in zip(vv, cc)))
    txt = "\n".join(lines) + "\n"
    open(P / "results" / f"cap_train_{tag}_stochastic_actions.txt", "w").write(txt)
    print(txt)


if __name__ == "__main__":
    main(*sys.argv[1:5])
