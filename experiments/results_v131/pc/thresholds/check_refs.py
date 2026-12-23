"""Compare the original-policy rows of a thresholds CSV with every existing reference row (all shared numeric columns but wall_s)."""
import sys
from pathlib import Path
import pandas as pd
R = Path(__file__).resolve().parents[3]
d = pd.read_csv(sys.argv[1]); bad = n = 0
for ref in ("exp7/campaign_v3.csv", "review/logs.csv"):
    m = d.merge(pd.read_csv(R / ref), on=["scenario", "policy", "seed"], suffixes=("", "_ref"))
    cols = [c[:-4] for c in m.columns if c.endswith("_ref") and c[:-4] not in ("wall_s", "status")]
    for _, r in m.iterrows():
        df = {c: abs(r[c] - r[c + "_ref"]) for c in cols}; w = max(df, key=df.get); n += 1
        if not df[w] <= 1e-9:
            bad += 1
            print("DIFF", ref, r.scenario, r.policy, r.seed, w, r[w], r[w + "_ref"])
    print(ref, "rows compared:", len(m), "columns:", len(cols), "policies:", sorted(m.policy.unique()))
print("compared", n, "rows; mismatches:", bad)
sys.exit(bad > 0 or n == 0)
