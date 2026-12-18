"""Scalability summary (5 requested policies; old no-cap rows of ma_efm_routine / fogR_local are left out)."""
from pathlib import Path
import pandas as pd
P = Path(__file__).resolve().parents[3]; O = P / "results" / "exp7"
d = pd.read_csv(O / "scalability.csv")
keep = ["ma_efm_routine+cap", "ma_edge_followme", "fogR_local+cap", "ca_fogfollowme", "local"]
d = d[d.policy.isin(keep) & (d.get("status", "ok") == "ok")]
c = pd.read_csv(O / "campaign_v3.csv"); c = c[(c.scenario == "main") & c.policy.isin(keep)]
d = pd.concat([c.assign(scenario="main_p50"), d])
cols = ["return", "critical_mean_meas_ms", "critical_p99_ms", "deadline_miss_meas", "normal_mean_meas_ms", "wall_s"]
g = d.groupby(["scenario", "policy"])
t = g[cols].mean().round(3).join(g["return"].std().round(2).rename("return_sd")).join(g.size().rename("n"))
t = t.reindex(pd.MultiIndex.from_product([["main_p25", "main_p50", "main_p100"], keep]))
t.to_csv(O / "scalability_summary.csv"); print(t.to_string())
