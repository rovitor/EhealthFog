import pandas as pd
from pathlib import Path
W = Path(__file__).resolve().parent; O = W.parents[2] / "review"
for new, ref in (("sanity_fresh", "fresh"), ("sanity_ablation", "ablation")):
    n = pd.read_csv(W / f"{new}.csv"); r = pd.read_csv(O / f"{ref}.csv")
    assert len(n) == 1
    n = n.iloc[0]; r = r[(r.scenario == n.scenario) & (r.policy == n.policy) & (r.seed == n.seed)]
    assert len(r) == 1
    r = r.iloc[0]
    diff = [c for c in r.index if c != "wall_s" and not (r[c] == n[c] or (pd.isna(r[c]) and pd.isna(n[c])))]
    print(ref, n.scenario, n.policy, n.seed, "return", n["return"], r["return"], "wall", n.wall_s,
          "IDENTICAL" if not diff else {c: (r[c], n[c]) for c in diff}, f"({len(r) - 1} columns)")
