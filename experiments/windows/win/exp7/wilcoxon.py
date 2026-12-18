"""Paired Wilcoxon signed-rank tests on results/exp7/campaign_v3.csv (pairs = episode seeds, two-sided), Holm
correction per (scenario, reference, metric) family.
- ma_efm_routine+cap vs every other policy, in every scenario
- fogR_local+cap vs every other policy, in weakedge
Metrics: return, critical_p99_ms, deadline_miss_meas, critical_mean_meas_ms.
Output: results/exp7/wilcoxon.csv (scenario, A, B, metric, median A-B, W, p, p_holm, n) + results/exp7/wilcoxon_summary.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

P = Path(__file__).resolve().parents[3]
src = Path(sys.argv[1]) if len(sys.argv) > 1 else P / "results" / "exp7" / "campaign_v3.csv"
df = pd.read_csv(src)
n_timeouts = int((df["status"] != "ok").sum()) if "status" in df else 0
METRICS = ["return", "critical_p99_ms", "deadline_miss_meas", "critical_mean_meas_ms"]
BETTER = {"return": "higher", "critical_p99_ms": "lower", "deadline_miss_meas": "lower", "critical_mean_meas_ms": "lower"}


def holm(p):
    p = np.asarray(p, float); m = len(p); o = np.argsort(p); out = np.empty(m); run = 0.0
    for i, k in enumerate(o):
        run = max(run, (m - i) * p[k]); out[k] = min(1.0, run)
    return out


rows = []
families = [(s, "ma_efm_routine+cap") for s in sorted(df.scenario.unique())]
if "weakedge" in set(df.scenario):
    families.append(("weakedge", "fogR_local+cap"))
for scen, ref in families:
    d = df[df.scenario == scen]
    if ref not in set(d.policy):
        continue
    a_all = d[d.policy == ref].set_index("seed")
    for metric in METRICS:
        fam = []
        for other in sorted(set(d.policy) - {ref}):
            b_all = d[d.policy == other].set_index("seed")
            common = sorted(set(a_all.index) & set(b_all.index))
            xa = a_all.loc[common, metric].astype(float); yb = b_all.loc[common, metric].astype(float)
            seeds = [k for k in common if np.isfinite(xa[k]) and np.isfinite(yb[k])]   # pairs with a timeout (NaN) out
            n_excl = len(common) - len(seeds)
            x = xa.loc[seeds].to_numpy(float); y = yb.loc[seeds].to_numpy(float)
            diff = x - y
            if len(seeds) < 2 or np.allclose(diff, 0):
                W, p = float("nan"), 1.0
            else:
                r = wilcoxon(x, y, alternative="two-sided", zero_method="wilcox")
                W, p = float(r.statistic), float(r.pvalue)
            fam.append({"scenario": scen, "A": ref, "B": other, "metric": metric, "better": BETTER[metric],
                        "median_A_minus_B": float(np.median(diff)), "mean_A": float(x.mean()), "mean_B": float(y.mean()),
                        "W": W, "p": p, "n": len(seeds), "n_timeout_excluded": n_excl})
        ph = holm([f["p"] for f in fam])
        for f, q in zip(fam, ph):
            f["p_holm"] = float(q); rows.append(f)
out = pd.DataFrame(rows)[["scenario", "A", "B", "metric", "better", "median_A_minus_B", "mean_A", "mean_B", "W", "p",
                          "p_holm", "n", "n_timeout_excluded"]]
out.to_csv(P / "results" / "exp7" / "wilcoxon.csv", index=False)

lines = [f"Paired Wilcoxon (two-sided, pairs = seeds), Holm per (scenario, A, metric); source {src.name}",
         f"episodes with status timeout (saturated, no metrics): {n_timeouts}; pairs with a timeout are excluded "
         f"(column n_timeout_excluded)"]
if n_timeouts:
    t = df[df["status"] != "ok"].groupby(["scenario", "policy"]).size()
    lines += [f"  {sc} {po}: {k} timeouts" for (sc, po), k in t.items()]
for (scen, ref), g in out.groupby(["scenario", "A"], sort=False):
    lines.append(f"\n== {scen}: {ref} vs others (n={g.n.max()}; pairs excluded by timeouts: "
                 f"{int(g.n_timeout_excluded.sum())})")
    for metric in METRICS:
        m = g[g.metric == metric]
        if m.empty:
            continue
        good = m["median_A_minus_B"] > 0 if BETTER[metric] == "higher" else m["median_A_minus_B"] < 0
        sig = m.p_holm < 0.05
        lines.append(f"  {metric}: A better and significant (p_holm<0.05) vs {int((good & sig).sum())}/{len(m)}; "
                     f"A worse and significant vs {int((~good & sig).sum())}; not significant vs "
                     + (", ".join(m[~sig].B) or "none"))
        lines.append(f"    min p_holm achievable with n={g.n.max()}: {2 / 2 ** g.n.max() * 1:.4f} (before Holm)")
txt = "\n".join(lines) + "\n"
open(P / "results" / "exp7" / "wilcoxon_summary.txt", "w").write(txt)
print(txt)
