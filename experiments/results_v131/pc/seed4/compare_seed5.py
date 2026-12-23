"""Seed 4 vs seed 5 on the same episodes, and vs the rule 'host iff o11==0 and o6<0.5, never migrate'.
paired   = same (step, patient) in the two runs (the states can drift apart after the first difference).
replayed = both agents fed the same recorded observations (seed 5's run, then seed 4's), so states are identical."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import torch as th
W = Path(__file__).resolve().parent
sys.path[:0] = [str(W.parents[3] / "results")]
import mappo_campaign as mc  # noqa: E402
th.set_num_threads(4)
ag = {k: mc.load_agent(f"results/win/review/seed{k}/run", 277800) for k in (4, 5)}


def replay(k, obs):
    net, _, _, n, hid = ag[k]
    h, eye, out = th.zeros(n, hid), th.eye(n), []
    with th.no_grad():
        for o in obs:
            q, h = net(th.cat([th.tensor(o), eye], 1), h)
            out.append(q.argmax(1).numpy())
    return np.stack(out)


rows = []
for s in range(2001, 2011):
    z = {k: np.load(W.parent / f"seed{k}" / "actions" / f"{s}.npz") for k in (4, 5)}
    o4, a4, o5, a5 = z[4]["obs"], z[4]["act"], z[5]["obs"], z[5]["act"]
    rule = lambda o: ((o[..., 11] == 0) & (o[..., 6] < 0.5)).astype(int)
    d = a4 != a5
    rows.append({"seed": s, "decisions": a4.size, "paired_diff": int(d.sum()),
                 "first_diff_step": int(np.argwhere(d.any(1))[0][0]) if d.any() else -1,
                 "obs_identical": bool(np.array_equal(o4, o5)),
                 "replay_check_s4": int((replay(4, o4) != a4).sum()), "replay_check_s5": int((replay(5, o5) != a5).sum()),
                 "replayed_diff_on_s5_obs": int((replay(4, o5) != a5).sum()),
                 "replayed_diff_on_s4_obs": int((replay(5, o4) != a4).sum()),
                 "s4_vs_rule": int((a4 != rule(o4)).sum()), "s5_vs_rule": int((a5 != rule(o5)).sum())})
    for t, i in np.argwhere(a4 != rule(o4))[:20]:
        print(s, "s4 off-rule: step", t, "patient", i, "action", a4[t, i], "o6", o4[t, i, 6], "o7", o4[t, i, 7], "o11", o4[t, i, 11])
d = pd.DataFrame(rows)
d.loc[len(d)] = {"seed": "all", **d.drop(columns=["seed", "first_diff_step", "obs_identical"]).sum()}
d.to_csv(W / "compare_seed5.csv", index=False)
print(d.T.to_string(header=False))
g4, g5 = (pd.read_csv(W.parent / f"seed{k}" / f"seed{k}_greedy.csv").sort_values("seed").reset_index(drop=True) for k in (4, 5))
x = (g4["return"] - g5["return"]).to_numpy()
print("return s4-s5", x.round(5), f"mean {x.mean():.4f} +- {2.2621571628 * x.std(ddof=1) / 10 ** .5:.4f}")
