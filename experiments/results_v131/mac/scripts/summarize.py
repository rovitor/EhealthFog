"""Mean and 95% Student t half-width per scenario and policy, from the per-episode CSV files of this folder and of
experiments/windows/results/review. Rows without a return (timeouts) are left out. Usage: python summarize.py"""
from pathlib import Path

import pandas as pd
from scipy.stats import t

MAC = Path(__file__).resolve().parents[1]
REVIEW = MAC.parents[1] / "windows" / "results" / "review"
FILES = [MAC / f"{n}.csv" for n in ("campaign_v2", "campaign_physionet5c", "mappo_v2", "mappo_physionet5c", "cap_train_eval",
                                    "eval_distilled_weak", "eval_seeds_greedy")]
FILES += [REVIEW / f"{n}.csv" for n in ("logs", "ablation", "fresh", "mob1")]
for f in FILES:
    d = pd.read_csv(f).dropna(subset=["return"])
    keys = [k for k in ("scenario", "policy", "tag", "mode") if k in d]
    g = d.groupby(keys)
    s = g["return"].agg(n="size", mean="mean", sd="std")
    s["t95"] = [t.ppf(0.975, n - 1) * sd / n ** 0.5 for n, sd in zip(s.n, s.sd)]
    lat = [c for c in ("critical_mean_meas_ms", "critical_p99_ms", "deadline_miss_meas", "normal_mean_meas_ms", "normal_p99_ms") if c in d]
    print(f"\n== {f.name}")
    print(s.drop(columns="sd").join(g[lat].mean()).round(4).to_string())
