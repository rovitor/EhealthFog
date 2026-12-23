"""Original vs simplified rule, paired by seed: thresholds_summary.csv (policy x scenario) + printed table."""
from pathlib import Path
import pandas as pd
W = Path(__file__).resolve().parent
d = pd.read_csv(W / "thresholds.csv")
print("rows", len(d), "status", d.status.value_counts().to_dict(), "duplicates", int(d.duplicated(["scenario", "policy", "seed"]).sum()))
skip = {"scenario", "policy", "seed", "status", "wall_s", "patients", "n_dec", "n_mig_band", "n_delay_band", "n_disagree"}
sim = [c for c in d.columns if c not in skip and pd.api.types.is_numeric_dtype(d[c])]
M = {"crit_mean": "critical_mean_meas_ms", "crit_p99": "critical_p99_ms", "miss": "deadline_miss_meas"}
out = []
for o in ("ma_edge_followme", "ma_efm_routine+cap", "fogR_efm+cap"):
    s = o.replace("+cap", "") + "_s" + ("+cap" if "+cap" in o else "")
    for sc in d.scenario.unique():
        a = d[(d.policy == o) & (d.scenario == sc)].set_index("seed").sort_index()
        b = d[(d.policy == s) & (d.scenario == sc)].set_index("seed").sort_index()
        k = a.index.intersection(b.index); a, b = a.loc[k], b.loc[k]
        x = b["return"] - a["return"]
        r = {"policy": o, "scenario": sc, "n": len(k), "ret_orig": a["return"].mean(), "ret_simp": b["return"].mean(),
             "diff_mean": x.mean(), "diff_max_abs": x.abs().max(),
             "episodes_diff": int(((a[sim] - b[sim]).abs().fillna(0) > 1e-9).any(axis=1).sum())}
        for n, c in M.items():
            r[n + "_orig"], r[n + "_simp"] = a[c].mean(), b[c].mean()
        r.update(n_dec=int(a.n_dec.sum()), disagree_orig=int(a.n_disagree.sum()), mig_band=int(a.n_mig_band.sum()),
                 delay_band=int(a.n_delay_band.sum()))
        out.append(r)
t = pd.DataFrame(out); t.to_csv(W / "thresholds_summary.csv", index=False)
pd.set_option("display.width", 300, "display.max_columns", 50)
print(t.round(4).to_string(index=False))
