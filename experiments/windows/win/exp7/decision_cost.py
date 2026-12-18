"""Decision cost: MA-EFM-R rule vs MAPPO RNNAgent forward (CPU). Output results/exp7/decision_cost.csv
(a) rule ma_efm_routine on a 20-float obs vector; (b) RNNAgent of results/pilot_cap_physionet5c_s1 (last checkpoint),
batch 1 and batch 50 (obs + agent one-hot, hidden state); torch with 1 thread and with the default thread count;
(c) parameters and approximate MACs (multiply-accumulates) of one forward per agent.
"""
import csv, glob, os, platform, sys, time
from pathlib import Path

import numpy as np
import torch as th

P = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(P / "results"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mappo_campaign as mc  # noqa: E402
import campaign_mobile_v3 as cv3  # noqa: E402

rng = np.random.default_rng(0)
obs = rng.random(20).astype(np.float32).tolist()   # plain Python list, as the rule would see one observation
rule = cv3.POL["ma_efm_routine"]


def bench(fn, n, warm=1000):
    for _ in range(warm):
        fn()
    t = np.empty(n, dtype=np.int64)
    for i in range(n):
        s = time.perf_counter_ns(); fn(); t[i] = time.perf_counter_ns() - s
    return t


rows = []
def add(name, threads, batch, t):
    rows.append({"what": name, "torch_threads": threads, "batch": batch, "n": len(t), "median_us": np.median(t) / 1e3,
                 "p99_us": np.percentile(t, 99) / 1e3, "mean_us": t.mean() / 1e3,
                 "median_us_per_agent": np.median(t) / 1e3 / batch})
    print(rows[-1], flush=True)

add("rule ma_efm_routine (Python lambda)", "-", 1, bench(lambda: rule(obs), 200000))
obs_np = np.asarray(obs, dtype=np.float32)
add("rule ma_efm_routine (numpy obs)", "-", 1, bench(lambda: rule(obs_np), 200000))

steps = sorted(int(os.path.basename(d)) for d in glob.glob(str(P / "results/pilot_cap_physionet5c_s1/models/mappo_seed*/*"))
               if os.path.basename(d).isdigit())
agent, nt, nn_, na, hid = mc.load_agent("results/pilot_cap_physionet5c_s1", steps[-1])
inp_dim = agent.fc1.in_features
default_threads = th.get_num_threads()
for threads in (1, default_threads):
    th.set_num_threads(threads)
    for b in (1, 50):
        x = th.rand(b, inp_dim); h = th.zeros(b, hid)
        def f():
            with th.no_grad():
                agent(x, h)
        add(f"MAPPO RNNAgent forward (ckpt {steps[-1]})", threads, b, bench(f, 20000 if b == 1 else 5000, warm=200))

n_params = sum(p.numel() for p in agent.parameters())
n_act = agent.fc2.out_features
macs = inp_dim * hid + 3 * (hid * hid + hid * hid) + hid * n_act   # fc1 + GRUCell (3 gates, W_ih and W_hh) + fc2
rows.append({"what": f"RNNAgent size: input {inp_dim} (obs 20 + one-hot {na}), hidden {hid}, actions {n_act}",
             "torch_threads": "-", "batch": 1, "n": n_params, "median_us": "", "p99_us": "", "mean_us": "",
             "median_us_per_agent": f"params={n_params}; MACs/forward/agent~{macs}"})
rows.append({"what": "rule size", "torch_threads": "-", "batch": 1, "n": 0, "median_us": "", "p99_us": "", "mean_us": "",
             "median_us_per_agent": "2 comparisons (o[11] <= 0.024, o[6] <= 0.519), 0 parameters"})
cpu = platform.processor()
out = P / "results" / "exp7" / "decision_cost.csv"
with open(out, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]) + ["cpu", "torch"])
    w.writeheader()
    for r in rows:
        w.writerow({**r, "cpu": cpu, "torch": th.__version__})
print("default torch threads", default_threads, "params", n_params, "MACs", macs)
