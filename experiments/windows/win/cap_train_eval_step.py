"""Greedy evaluation and distillation of a MAPPO run trained with the routine action and admission control.
Usage: python results/win/cap_train_eval_step.py <tag> <pilot dir> <scenario> [<checkpoint step>]  (copy of results/cap_train_eval.py; default step = last)
- loads the last saved checkpoint of <pilot dir> (EPyMARL RNNAgent, as results/mappo_campaign.py)
- runs greedy episodes on <scenario> (campaign_mobile.py's MAIN + SCENARIOS, team rw2 return RW, CAP), seeds 2001-2010,
  with tails() -> appends per-episode rows to results/cap_train_eval.csv
- logs every greedy decision -> results/cap_train_<tag>.npz; decodes a = target + 3*migration + 9*routine (n_targets 3)
- action distribution and depth-3 trees (routine, target, migration) -> results/cap_train_<tag>_trees.txt
"""
import csv, glob, os, sys, tempfile
from pathlib import Path

import numpy as np
import torch as th
from sklearn.tree import DecisionTreeClassifier, export_text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mappo_campaign as mc  # noqa: E402

COLS = ["tag", "scenario", "checkpoint", "seed", "return", "critical", "critical_mean_ms", "critical_p95_ms",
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
    tmp = tempfile.mkdtemp(prefix="cap_eval_")
    out = P / "results" / "cap_train_eval.csv"
    O, A, S = [], [], []
    for seed in range(2001, 2011):
        obs, _ = env.reset(seed=seed)
        agents = env.possible_agents
        eye, h = th.eye(n_agents), th.zeros(n_agents, hid)
        done, ret = False, 0.0
        while not done:
            o = np.stack([obs[a] for a in agents]).astype(np.float32)
            with th.no_grad():
                logits, h = agent(th.cat([th.tensor(o), eye], dim=1), h)
            act = logits.argmax(dim=1).numpy()
            O.append(o); A.append(act); S.append(np.full(n_agents, seed))
            obs, r, term, _, info = env.step({a: int(act[i]) for i, a in enumerate(agents)})
            ret += r[agents[0]]; done = all(term.values())
        prefix = os.path.join(tmp, f"{tag}_{seed}"); env._bridge.write_csv(prefix)
        row = {"tag": tag, "scenario": scen, "checkpoint": step, "seed": seed, "return": ret,
               **info[agents[0]]["episode"], **mc.cm.tails(prefix)}
        with open(out, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
            if f.tell() == 0:
                w.writeheader()
            w.writerow(row)
        print(tag, scen, step, seed, round(ret, 2), flush=True)
    env.close()
    X, a, sd = np.concatenate(O), np.concatenate(A), np.concatenate(S)
    tgt, mig, rou = a % 3, (a // 3) % 3, a // 9
    np.savez_compressed(P / "results" / f"cap_train_{tag}.npz", obs=X, action=a, target=tgt, migration=mig,
                        routine=rou, seed=sd)
    names = [f"obs{i}" for i in range(20)]
    tr, te = sd <= 2007, sd >= 2008
    lines = [f"{tag}: scenario {scen}, checkpoint {step}, greedy, seeds 2001-2010, {len(a)} decisions",
             "action a = target + 3*migration + 9*routine (target 0 device/1 host/2 Cloud; migration 0 keep/1 to "
             "current Edge/2 to its Fog; routine 0 device/1 host)", "action distribution:"]
    v, c = np.unique(a, return_counts=True)
    for x, n in sorted(zip(v, c), key=lambda z: -z[1]):
        lines.append(f"  a={x:2d} (target {x % 3}, migration {(x // 3) % 3}, routine {x // 9}): {n / len(a):.4f}")
    for lab, y in (("routine", rou), ("target", tgt), ("migration", mig)):
        vv, cc = np.unique(y, return_counts=True)
        lines.append(f"===== {lab}: balance " + ", ".join(f"{p}: {q / len(y):.4f}" for p, q in zip(vv, cc)))
        if len(vv) < 2:
            lines.append("  (one class only: no tree)")
            continue
        t = DecisionTreeClassifier(max_depth=3, random_state=0).fit(X[tr], y[tr])
        lines.append(f"depth 3: train acc (2001-2007) {t.score(X[tr], y[tr]):.4f}, test acc (2008-2010) "
                     f"{t.score(X[te], y[te]):.4f}; classes {list(t.classes_)}")
        imp = sorted(zip(t.feature_importances_, names), reverse=True)[:5]
        lines.append("importances: " + ", ".join(f"{n} {w:.3f}" for w, n in imp if w > 0))
        lines.append(export_text(t, feature_names=names, decimals=4))
    txt = "\n".join(lines) + "\n"
    open(P / "results" / f"cap_train_{tag}_trees.txt", "w").write(txt)
    print(txt)


if __name__ == "__main__":
    main(*sys.argv[1:5])
