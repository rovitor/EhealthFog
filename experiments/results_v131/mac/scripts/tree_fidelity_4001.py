# Held-out fidelity of the distilled tree and of the MA-EFM rule, greedy decisions of the seed-1 9-action MAPPO run
# (checkpoint 177000), main scenario. Fit: seeds 4001-4005; test: 4006-4010. Same trees as policy_trees.py.
import os
import numpy as np
import pandas as pd
from sklearn.tree import DecisionTreeClassifier, export_text
A = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "trees")
OBS = [f"obs{k}" for k in range(20)]
pc = lambda a, b=True: f"{100 * np.mean(np.asarray(a) == b):.3f}%"
d = pd.read_csv(f"{A}/raw_s1_177000_greedy_seeds4001_4010.csv.gz")
d = d[d.epoch < 200]; tr, te = d[d.seed <= 4005], d[d.seed >= 4006]
rule = lambda q: ((q.obs11 == 0) & (q.obs6 < 0.5)).astype(int).values
print("decisions", len(tr), len(te))
for n, q in (("fit", tr), ("held-out", te)):
    print(n, "target", q.target.value_counts(normalize=True).round(5).to_dict(), "migration", q.migration.value_counts(normalize=True).round(5).to_dict(),
          "always-host", pc(q.target, 1), "rule vs network", pc((q.target == 1).astype(int).values, rule(q)))
ytr, yte = (tr.target == 1).astype(int).values, (te.target == 1).astype(int).values
print("rule vs network per held-out seed", [pc(yte[te.seed == s], rule(te)[te.seed == s]) for s in range(4006, 4011)])
for dep in (2, 3, 5):
    t = DecisionTreeClassifier(max_depth=dep, random_state=0).fit(tr[OBS].values, ytr); p = t.predict(te[OBS].values)
    print(f"depth {dep}: fit {pc(t.predict(tr[OBS].values), ytr)} held-out {pc(p, yte)} tree vs rule held-out {pc(p, rule(te))}")
    if dep == 2:
        print(export_text(t, feature_names=OBS, decimals=6, class_names=["device", "host"], show_weights=True)); T = t.tree_
        for i in range(T.node_count):
            if T.feature[i] >= 0: print("  node", i, OBS[T.feature[i]], "<=", repr(T.threshold[i]))
        thr = T.threshold[0] if T.feature[0] == 11 else None
        print("root is o11:", thr is not None)
print("(a) (o7>0.5) == (o6<0.5):", pc((te.obs7 > .5).values, (te.obs6 < .5).values), "| when o11==0:", pc((te.obs7 > .5)[te.obs11 == 0].values, (te.obs6 < .5)[te.obs11 == 0].values))
if thr is not None:
    a, b = (te.obs11 == 0).values, (te.obs11 <= thr).values
    print("(b) (o11==0) == (o11<=thr):", pc(a, b), "differing", int((a != b).sum()))
o = te[te.obs7 < .5]; print("(c) o7==0:", len(o), pc((te.obs7 < .5).values), "| of these o6<0.5:", int((o.obs6 < .5).sum()), pc((o.obs6 < .5).values))
print(pd.crosstab([te.obs11 == 0, te.obs7 > .5], te.obs6 < .5)); print("o6 quantiles, o7==1:", te[te.obs7 > .5].obs6.quantile([0, .5, .99, 1]).tolist(), "o7==0:", o.obs6.quantile([0, .01, .5, 1]).tolist())
print(pd.DataFrame({"y": yte}).groupby([(te.obs11 == 0).values, (te.obs7 > .5).values]).y.agg(["size", "mean"]))
