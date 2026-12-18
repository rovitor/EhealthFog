"""Greedy evaluation of a QMIX run (adapted copy of results/cap_train_eval.py, exp7 item 3).
Usage: python results/win/exp7/qmix_eval.py <tag> <pilot dir> [<checkpoint step>]
- last saved checkpoint (or <step>) of <pilot dir>/models/qmix_seed*/<step>/agent.th (EPyMARL RNNAgent, use_rnn from
  config.json); agent input built as BasicMAC does: obs [+ one-hot last action if obs_last_action] [+ one-hot agent id]
- campaign environment, scenario main (MAIN of campaign_mobile_v3, no CAP), n_targets 3, n_normal 1, team rw2 return RW,
  seeds 2001-2010; greedy = argmax Q; tails() with the measured columns of campaign_mobile_v3
- rows appended to results/exp7/qmix_eval.csv; decisions -> results/exp7/qmix_<tag>.npz;
  action distribution (a = target + 3*migration) and depth-3 trees -> results/exp7/qmix_<tag>_trees.txt
"""
import csv, glob, json, os, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as SN

import numpy as np
import torch as th
from sklearn.tree import DecisionTreeClassifier, export_text

P = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(P / "src" / "epymarl_eval" / "src"))
import campaign_mobile_v3 as cv  # noqa: E402
from ehealth_marl import EhealthMobileEnv  # noqa: E402
from modules.agents.rnn_agent import RNNAgent  # noqa: E402

COLS = ["tag", "scenario", "checkpoint", "seed", "return", "critical", "critical_mean_ms", "critical_p95_ms",
        "critical_p99_ms", "deadline_miss_rate", "normal_mean_ms", "normal_p95_ms", "normal_p99_ms", "migrations",
        "migration_MB", "backhaul_MB", "handovers", "critical_n_meas", "critical_mean_meas_ms", "deadline_miss_meas",
        "normal_n_meas", "normal_mean_meas_ms"]


def main(tag, pilot, want=None):
    pilot = P / pilot
    cfg_path = glob.glob(str(pilot / "sacred_run" / "config.json"))
    assert cfg_path, f"copy the sacred run to {pilot / 'sacred_run'} first"
    cfg = json.load(open(cfg_path[0]))
    ea = cfg["env_args"]
    n_targets, n_normal, n_agents = int(ea["n_targets"]), int(ea.get("n_normal", 1)), int(ea["patients"])
    n_actions = n_targets * 3 * n_normal
    assert cfg["mixer"] == "qmix" and cfg["agent"] == "rnn" and n_targets == 3 and n_normal == 1
    last_act, agent_id = bool(cfg["obs_last_action"]), bool(cfg["obs_agent_id"])
    in_dim = EhealthMobileEnv.OBS_DIM + (n_actions if last_act else 0) + (n_agents if agent_id else 0)
    agent = RNNAgent(in_dim, SN(hidden_dim=cfg["hidden_dim"], use_rnn=cfg["use_rnn"], n_actions=n_actions))
    steps = sorted(int(os.path.basename(d)) for d in glob.glob(str(pilot / "models" / "qmix_seed*" / "*"))
                   if os.path.basename(d).isdigit())
    step = steps[-1] if want is None else int(want)
    path = glob.glob(str(pilot / "models" / "qmix_seed*" / str(step)))
    assert len(path) == 1, path
    agent.load_state_dict(th.load(os.path.join(path[0], "agent.th"), map_location="cpu")); agent.eval()
    hid = cfg["hidden_dim"]
    sim = {**cv.MAIN, **cv.SCENARIOS["main"], "simTime": 10000}
    env = EhealthMobileEnv(sim=sim, n_targets=n_targets, n_normal=n_normal, reward=cv.RW)
    tmp = tempfile.mkdtemp(prefix="qmix_eval_")
    out = P / "results" / "exp7" / f"qmix_eval_{tag}.csv"   # one file per tag: evaluations run in parallel
    O, A, S = [], [], []
    for seed in range(2001, 2011):
        obs, _ = env.reset(seed=seed)
        agents = env.possible_agents
        h = th.zeros(n_agents, hid)
        prev = th.zeros(n_agents, n_actions)
        done, ret = False, 0.0
        while not done:
            o = np.stack([obs[a] for a in agents]).astype(np.float32)
            parts = [th.tensor(o)] + ([prev] if last_act else []) + ([th.eye(n_agents)] if agent_id else [])
            with th.no_grad():
                q, h = agent(th.cat(parts, dim=1), h)
            act = q.argmax(dim=1)
            prev = th.nn.functional.one_hot(act, n_actions).float()
            act = act.numpy()
            O.append(o); A.append(act); S.append(np.full(n_agents, seed))
            obs, r, term, _, info = env.step({a: int(act[i]) for i, a in enumerate(agents)})
            ret += r[agents[0]]; done = all(term.values())
        prefix = os.path.join(tmp, f"{tag}_{seed}"); env._bridge.write_csv(prefix)
        row = {"tag": tag, "scenario": "main", "checkpoint": step, "seed": seed, "return": ret,
               **info[agents[0]]["episode"], **cv.tails(prefix)}
        with open(out, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
            if f.tell() == 0:
                w.writeheader()
            w.writerow(row)
        print(tag, step, seed, round(ret, 3), flush=True)
    env.close()
    X, a, sd = np.concatenate(O), np.concatenate(A), np.concatenate(S)
    tgt, mig = a % 3, a // 3
    np.savez_compressed(P / "results" / "exp7" / f"qmix_{tag}.npz", obs=X, action=a, target=tgt, migration=mig, seed=sd)
    names = [f"obs{i}" for i in range(20)]
    tr, te = sd <= 2007, sd >= 2008
    lines = [f"{tag}: scenario main (no cap), checkpoint {step}, greedy argmax Q, seeds 2001-2010, {len(a)} decisions",
             "action a = target + 3*migration (target 0 device/1 host/2 Cloud; migration 0 keep/1 to current Edge/2 to "
             "its Fog)", "action distribution:"]
    v, c = np.unique(a, return_counts=True)
    for x, n in sorted(zip(v, c), key=lambda z: -z[1]):
        lines.append(f"  a={x} (target {x % 3}, migration {x // 3}): {n / len(a):.4f}")
    for lab, y in (("target", tgt), ("migration", mig)):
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
    open(P / "results" / "exp7" / f"qmix_{tag}_trees.txt", "w").write(txt)
    print(txt)


if __name__ == "__main__":
    main(*sys.argv[1:4])
