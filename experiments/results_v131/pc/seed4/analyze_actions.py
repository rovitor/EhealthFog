"""Action distribution of the seed-4 greedy episodes -> actions_summary.csv (one row per episode + 'all').
target = a % 3 (0 device, 1 host, 2 cloud), migration = a // 3 (0 keep, 1 edge, 2 fog).
'open' = no live migration running (o11 == 0) and delay to host below D/2 (o6 < 0.5).
win_* = where the measured critical windows really ran ('offloaded' column of the per-window file)."""
from pathlib import Path
import numpy as np
import pandas as pd

W = Path(__file__).resolve().parent
g = pd.read_csv(W / "seed4_greedy.csv").sort_values("seed")


def summ(o, a, win):
    t, m = a % 3, a // 3
    op = (o[..., 11] == 0) & (o[..., 6] < 0.5)
    h, away = t == 1, o[..., 7] < 0.5
    r = {"decisions": a.size}
    r.update({f"n_action_{k}": int((a == k).sum()) for k in range(9)})
    r.update({f"target_{n}": (t == k).mean() for k, n in enumerate(("device", "host", "cloud"))})
    r.update({f"mig_{n}": (m == k).mean() for k, n in enumerate(("keep", "edge", "fog"))})
    r.update({"share_open": op.mean(), "host_given_open": h[op].mean(), "host_given_not_open": h[~op].mean(),
              "share_host_not_current_edge": away.mean(),
              "mig_edge_given_host_not_current_edge": (m == 1)[away].mean(),
              "mig_fog_given_host_not_current_edge": (m == 2)[away].mean(),
              "share_host_is_fog": (o[..., 8] > 0.5).mean(),
              "agents_always_device": int((~h & (t == 0)).all(axis=0).sum()) if a.ndim == 2 else np.nan})
    r.update({f"win_{n}": (win.offloaded == k).mean() for k, n in enumerate(("device", "host", "cloud"))})
    r["win_device_ms"] = win.latency_ms[win.offloaded == 0].mean()
    r["win_host_ms"] = win.latency_ms[win.offloaded == 1].mean()
    r["win_device_miss"] = (win.latency_ms[win.offloaded == 0] > 20).mean()
    r["win_host_miss"] = (win.latency_ms[win.offloaded == 1] > 20).mean()
    return r


O, Ac, Wn, rows = [], [], [], []
for s in g.seed:
    z = np.load(W / "actions" / f"{s}.npz")
    win = pd.read_csv(W / "windows" / f"{s}_critical.csv.gz")
    rows.append({"seed": s, **summ(z["obs"], z["act"], win)})
    O.append(z["obs"].reshape(-1, 20)); Ac.append(z["act"].reshape(-1)); Wn.append(win)
o, a, win = np.concatenate(O), np.concatenate(Ac), pd.concat(Wn)
rows.append({"seed": "all", **summ(o, a, win)})
d = pd.DataFrame(rows)
d.to_csv(W / "actions_summary.csv", index=False)
pd.set_option("display.width", 200)
print(d.set_index("seed").T.round(4).to_string())
print("offloaded codes", sorted(win.offloaded.unique()))
print("\nhost share by o6 bin and migration state")
b = pd.cut(o[:, 6], [-1, .2, .3, .4, .5, .7, 1, 2, 1e9])
print(pd.crosstab(b, o[:, 11] == 0, values=(a % 3 == 1), aggfunc="mean").round(3).to_string())
print(pd.crosstab(b, o[:, 11] == 0).to_string())

T = 2.2621571628
def ci(x):
    x = np.asarray(x, float)
    return f"{x.mean():.4f} +- {T * x.std(ddof=1) / np.sqrt(len(x)):.4f}"
print()
print(g[["seed", "status", "return", "critical_mean_ms", "critical_p99_ms", "deadline_miss_rate", "migrations", "normal_mean_ms"]].to_string(index=False))
for c in ["return", "critical_mean_ms", "critical_mean_meas_ms", "critical_p99_ms", "deadline_miss_rate", "deadline_miss_meas",
          "migrations", "handovers", "normal_mean_ms", "crit_unfinished"]:
    print(c, ci(g[c]), f"n={len(g)}")
L = pd.read_csv(W.parents[2] / "review" / "logs.csv")
L = L[(L.scenario == "main") & L.seed.isin(g.seed)]
for p in ["local", "ma_edge_followme", "ma_efm_routine+cap", "host_followme", "ca_followme"]:
    q = L[L.policy == p].sort_values("seed")
    if len(q) == len(g):
        print(p, "return", ci(q["return"]), "| seed4 minus it", ci(g["return"].to_numpy() - q["return"].to_numpy()),
              "| crit mean", round(q.critical_mean_ms.mean(), 3), "p99", round(q.critical_p99_ms.mean(), 2),
              "miss", round(q.deadline_miss_rate.mean(), 4), "mig", q.migrations.mean())
