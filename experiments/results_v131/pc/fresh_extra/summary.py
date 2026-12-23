"""Summary of fresh_extra.csv next to MA-EFM-R and FogR-L of fresh.csv (seeds 3001-3010, read only).
mean +- t-CI (95%, n=10, t=2.2621571628, sample sd). Paired difference = policy - MA-EFM-R by seed
(return is negative: difference > 0 = the policy is better); wins = seeds with return above MA-EFM-R.
Critical metrics from the measured windows (critical_mean_meas_ms, critical_p99_ms, deadline_miss_meas)."""
from pathlib import Path
import numpy as np
import pandas as pd
W = Path(__file__).resolve().parent; O = W.parents[2] / "review"
T = 2.2621571628
f = pd.read_csv(O / "fresh.csv"); e = pd.read_csv(O / "fresh_extra.csv")
print("same columns in the same order as fresh.csv:", list(f.columns) == list(e.columns))
print("rows", len(e), "status", e.status.value_counts().to_dict(), "duplicates", int(e.duplicated(["scenario", "policy", "seed"]).sum()),
      "seeds", sorted(e.seed.unique()), "NaN", int(e.isna().sum().sum()), "unfinished crit/norm", e.crit_unfinished.sum(), e.norm_unfinished.sum())
# same workload per seed: generated windows must match fresh.csv
g = f[f.policy == "ma_efm_routine+cap"].set_index(["scenario", "seed"])
m = e.join(g[["crit_gen", "norm_gen"]], on=["scenario", "seed"], rsuffix="_ref")
print("generated windows equal to MA-EFM-R:", bool(((m.crit_gen == m.crit_gen_ref) & (m.norm_gen == m.norm_gen_ref)).all()))
P = [("ca_followme_R+cap", "CA Edge FM + R"), ("host_followme", "Host (Edge) FM"), ("ca_followme", "CA Edge FM"),
     ("ma_efm_routine+cap", "MA-EFM-R"), ("fogR_local+cap", "FogR-L")]
d = pd.concat([f, e]).set_index(["scenario", "policy", "seed"]).sort_index()
ci = lambda x: T * np.std(x, ddof=1) / np.sqrt(len(x))
rows = []
for s in ["main", "bg0", "bg0.8", "dev2700", "fastmob", "weakedge", "physionet5c"]:
    ref = d.loc[(s, "ma_efm_routine+cap")]["return"]
    for p, label in P:
        x = d.loc[(s, p)]; assert len(x) == 10 and (x.index == ref.index).all()
        dif = x["return"] - ref
        r = dict(scenario=s, policy=label, ret=x["return"].mean(), ret_ci=ci(x["return"]))
        r.update(dict(diff=np.nan, diff_ci=np.nan, wins="") if p.startswith("ma_efm") else dict(diff=dif.mean(), diff_ci=ci(dif), wins=int((dif > 0).sum())))
        for c, n in (("critical_mean_meas_ms", "mean_ms"), ("critical_p99_ms", "p99_ms"), ("deadline_miss_meas", "miss_pct")):
            k = 100 if n == "miss_pct" else 1
            r[n] = k * x[c].mean(); r[n + "_ci"] = k * ci(x[c])
        rows.append(r)
r = pd.DataFrame(rows); r.to_csv(O / "fresh_extra_summary.csv", index=False)
pm = lambda a, b, n: f"{a:.{n}f} ± {b:.{n}f}"
L = ["| Scenario | Policy | Return | Diff vs MA-EFM-R | Wins/10 | Crit. mean (ms) | Crit. p99 (ms) | Miss (%) |", "|---|---|---|---|---|---|---|---|"]
for x in r.itertuples():
    ref = x.policy == "MA-EFM-R"
    L.append(f"| {x.scenario} | {x.policy} | {pm(x.ret, x.ret_ci, 1)} | {'–' if ref else pm(x.diff, x.diff_ci, 1)} | {'–' if ref else x.wins} | "
             f"{pm(x.mean_ms, x.mean_ms_ci, 2)} | {pm(x.p99_ms, x.p99_ms_ci, 1)} | {pm(x.miss_pct, x.miss_pct_ci, 2)} |")
(O / "fresh_extra_summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
