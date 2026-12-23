"""Greedy evaluation of the five 9-action MAPPO runs (checkpoints of tab:seeds) on main, seeds 2001-2010, with
mappo_campaign.py's environment, reward and tails. Appends to results/eval_seeds_greedy.csv."""
import sys
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mappo_campaign as mc  # noqa: E402
RUNS = {"s1": ("results/pilot_l14mix_mappo", 177000), "s2": ("results/pilot_l14mix_mappo_s2", 177000),
        "s3": ("results/pilot_l14mix_mappo_s3", 177000), "s4": ("results/pilot_l14mix_mappo_s4_300k", 277800),
        "s5": ("results/pilot_l14mix_mappo_s5_300k", 277800)}
mc.POLICIES = {k: (r, c, 1, False) for k, (r, c) in RUNS.items()}
OUT = str(mc.P / "results" / "eval_seeds_greedy.csv")
if __name__ == "__main__":
    assert not Path(OUT).exists(), OUT
    jobs = [("main", s, 10000, [(k, "greedy")], 2700, OUT) for k in RUNS for s in range(2001, 2011)]
    with Pool(5) as p:
        for _ in p.imap_unordered(mc.run, jobs):
            pass
