# Fits decision trees (depth 3 and 5) predicting the chosen target (device vs host) from the 20 observations,
# on the per-decision logs of results/policy_analysis.py. Writes the trees as text to results/policy_analysis/.
import pandas as pd
from sklearn.tree import DecisionTreeClassifier, export_text
NAMES = ["own_util", "own_anaQ", "own_routQ", "own_filtQ", "host_util", "host_anaQ", "dly_host", "host_is_curEdge",
         "host_is_Fog", "curEdge_util", "curFog_util", "mig_left_s", "crit_in_epoch", "mean_lat_D", "handover",
         "time", "dly_cloud_10D", "dly_curEdge", "dly_curFog", "curEdge_anaQ"]
for lab in ("s1", "s2"):
    d = pd.read_csv(f"results/policy_analysis/raw_{lab}_177000.csv")
    d = d[d.epoch < 200]
    X = d[[f"obs{k}" for k in range(20)]].values
    y = (d.target == 1).astype(int).values          # 1 host, 0 device (Cloud never chosen)
    with open(f"results/policy_analysis/tree_{lab}_177000.txt", "w") as f:
        f.write(f"{lab} checkpoint 177000, episode 2001, {len(y)} decisions; target host share {y.mean():.4f}\n")
        f.write("obs index -> name: " + ", ".join(f"{i}={n}" for i, n in enumerate(NAMES)) + "\n")
        for depth in (3, 5):
            t = DecisionTreeClassifier(max_depth=depth, random_state=0).fit(X, y)
            acc = t.score(X, y)
            imp = sorted(zip(t.feature_importances_, NAMES, range(20)), reverse=True)[:6]
            f.write(f"\n=== depth {depth}: training accuracy {acc:.4f} (majority baseline {max(y.mean(), 1 - y.mean()):.4f})\n")
            f.write("top features: " + ", ".join(f"obs{i} {n} {v:.3f}" for v, n, i in imp if v > 0) + "\n")
            f.write(export_text(t, feature_names=[f"obs{i}_{n}" for i, n in enumerate(NAMES)], decimals=3,
                                class_names=["device", "host"]))
    print(open(f"results/policy_analysis/tree_{lab}_177000.txt").read())
