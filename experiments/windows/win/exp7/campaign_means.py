"""campaign_v3_means.csv: mean, sd, 95% CI (t) per scenario x policy; n_ok / n_timeout."""
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats
O = Path(__file__).resolve().parents[3] / "results" / "exp7"
d = pd.read_csv(O / "campaign_v3.csv")
M = ["return", "critical_mean_meas_ms", "critical_p99_ms", "deadline_miss_meas", "normal_mean_meas_ms", "normal_p99_ms", "migrations"]
rows = []
for (s, p), g in d.groupby(["scenario", "policy"], sort=True):
    ok = g[g.status == "ok"]; r = {"scenario": s, "policy": p, "n_ok": len(ok), "n_timeout": int((g.status != "ok").sum())}
    for m in M:
        x = ok[m].astype(float).dropna().to_numpy(); n = len(x)
        mu = x.mean() if n else np.nan; sd = x.std(ddof=1) if n > 1 else np.nan
        h = stats.t.ppf(0.975, n - 1) * sd / np.sqrt(n) if n > 1 else np.nan
        r.update({f"{m}_mean": mu, f"{m}_sd": sd, f"{m}_ci95_lo": mu - h, f"{m}_ci95_hi": mu + h})
    rows.append(r)
pd.DataFrame(rows).to_csv(O / "campaign_v3_means.csv", index=False, float_format="%.6g")
