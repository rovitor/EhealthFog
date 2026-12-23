"""Routine windows left unfinished by MA-EFM-R without the admission limit -> routine_unfinished.csv.
campaign_v3.csv has no counter of generated windows, but the windows generated in a seed do not depend on the policy, so
generated = largest normal_n_meas of any policy in the same scenario and seed. For main and physionet5c this is checked
against norm_gen (Java counter) of ../../../windows/results/review/logs.csv. Runs from this folder's position."""
from pathlib import Path
import pandas as pd

W = Path(__file__).resolve().parent
d = pd.read_csv(W / "campaign_v3.csv")
gen = d.groupby(["scenario", "seed"]).normal_n_meas.max().rename("routine_generated")
ref = pd.read_csv(W.parents[2] / "windows" / "results" / "review" / "logs.csv")
ref = ref.groupby(["scenario", "seed"]).norm_gen.max()
chk = pd.concat([gen, ref], axis=1, join="inner")
assert len(chk) == 20 and (chk.routine_generated == chk.norm_gen).all(), chk
x = d[d.policy == "ma_efm_routine"].join(gen, on=["scenario", "seed"]).sort_values(["scenario", "seed"])
x = x.rename(columns={"normal_n_meas": "routine_finished"})
x["unfinished"] = x.routine_generated - x.routine_finished
x["unfinished_pct"] = (100 * x.unfinished / x.routine_generated).round(4)
x = x[["scenario", "seed", "status", "routine_generated", "routine_finished", "unfinished", "unfinished_pct"]]
x.to_csv(W / "routine_unfinished.csv", index=False, lineterminator="\n")
ok = x[x.status == "ok"]
print(ok.groupby("scenario").agg(episodes=("seed", "size"), with_unfinished=("unfinished", lambda u: int((u > 0).sum())),
                                 mean_pct=("unfinished_pct", "mean"), max_pct=("unfinished_pct", "max")).round(2).to_string())
