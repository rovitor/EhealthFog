"""Figure 4 data: test curves per t_env from the sacred metrics.json of the training runs."""
import json, csv
RUNS = {
    "mappo_s1": "pilot_l14mix_mappo", "mappo_s2": "pilot_l14mix_mappo_s2", "mappo_s3": "pilot_l14mix_mappo_s3",
    "mappo_s4": "pilot_l14mix_mappo_s4_300k", "mappo_s5": "pilot_l14mix_mappo_s5_300k",
    **{f"cap_{s}_s{k}": f"pilot_cap_{s}_s{k}" for s in ("main", "weakedge") for k in (1, 2, 3)},
}
KEYS = {"test_total_return_mean": "test_total_return", "test_critical_mean_ms_mean": "test_critical_ms",
        "test_deadline_miss_rate_mean": "test_miss_rate", "test_normal_mean_ms_mean": "test_normal_ms",
        "test_migrations_mean": "test_migrations", "test_backhaul_MB_mean": "test_backhaul_MB",
        "total_return_mean": "train_total_return"}
rows = []
for run, d in RUNS.items():
    m = json.load(open(f"{d}/sacred_run/metrics.json"))
    for k, name in KEYS.items():
        for s, v in zip(m[k]["steps"], m[k]["values"]):
            rows.append((run, s, name, v))
    ag = sorted(k for k in m if k.startswith("test_agent_") and k.endswith("_return_mean"))
    for i, s in enumerate(m[ag[0]]["steps"]):
        rows.append((run, s, "test_mean_agent_return", sum(m[a]["values"][i] for a in ag) / len(ag)))
with open("fig4_training_curves.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["run", "t_env", "metric", "value"]); w.writerows(rows)
print(len(rows), "rows")
