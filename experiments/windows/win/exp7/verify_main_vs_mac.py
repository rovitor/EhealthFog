"""Checks campaign_v3 (scenario main) against the Mac's campaign_v2 numbers (tolerance 0.1 on the return)."""
from pathlib import Path
import pandas as pd

P = Path(__file__).resolve().parents[3]
d = pd.read_csv(P / "results" / "exp7" / "campaign_v3.csv")
m = d[d.scenario == "main"]
print("main seeds:", sorted(m.seed.unique()))
MEANS = {"ma_efm_routine+cap": -102.73, "ma_edge_followme": -156.35, "ca_fogfollowme": -231.34, "host_followme": -242.88,
         "local": -281.90, "ma_efm_routine_q+cap": -141.91}
SEEDS = {2001: -128.047, 2002: -121.191, 2003: -122.554, 2004: -131.151}
ok = True
for pol, ref in MEANS.items():
    r = m[m.policy == pol]["return"]
    good = len(r) == 10 and abs(r.mean() - ref) <= 0.1
    ok &= good
    print(f"{pol:24s} n={len(r):2d} mean {r.mean():9.3f}  Mac {ref:9.3f}  diff {r.mean() - ref:+.3f}  {'OK' if good else 'MISMATCH'}")
f = m[m.policy == "fogR_local+cap"].set_index("seed")["return"]
for s, ref in SEEDS.items():
    v = f.get(s, float("nan"))
    good = abs(v - ref) <= 0.1
    ok &= good
    print(f"fogR_local+cap seed {s}: {v:9.3f}  Mac {ref:9.3f}  diff {v - ref:+.3f}  {'OK' if good else 'MISMATCH'}")
print("ALL OK" if ok else "VERIFICATION FAILED")
