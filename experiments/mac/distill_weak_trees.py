# Decision trees (depth 2, 3, 4) on the logged greedy decisions of the routine MAPPO policy with admission control
# (results/distill_weak.npz): routine bit and critical target. Train weakedge seeds 2001-2007, test 2008-2010; also the
# accuracy on main seeds 2001-2005. Writes results/distill_weak_trees.txt.
import numpy as np
from sklearn.tree import DecisionTreeClassifier, export_text
z = np.load("results/distill_weak.npz")
X, sc, sd = z["obs"], z["scenario"], z["seed"]
names = [f"obs{i}" for i in range(20)]
tr = (sc == "weakedge") & (sd <= 2007); te = (sc == "weakedge") & (sd >= 2008); mn = sc == "main"
out = []
def p(s=""): out.append(s); print(s)
for lab, nm in (("routine", "routine (0 device, 1 host)"), ("target", "target (0 device, 1 host, 2 Cloud)"),
                ("migration", "migration (0 keep, 1 to cur Edge, 2 to its Fog)")):
    y = z[lab]
    p(f"===== {nm}")
    for part, mk in (("weakedge train", tr), ("weakedge test", te), ("main", mn)):
        v, c = np.unique(y[mk], return_counts=True)
        p(f"class balance {part}: " + ", ".join(f"{a}: {b / mk.sum():.4f}" for a, b in zip(v, c)))
    if lab == "migration":
        continue
    for d in (2, 3, 4):
        t = DecisionTreeClassifier(max_depth=d, random_state=0).fit(X[tr], y[tr])
        imp = sorted(zip(t.feature_importances_, names), reverse=True)[:5]
        p(f"--- depth {d}: train acc {t.score(X[tr], y[tr]):.4f}, test acc (weakedge 2008-2010) {t.score(X[te], y[te]):.4f}, "
          f"main acc {t.score(X[mn], y[mn]):.4f}")
        p("importances: " + ", ".join(f"{n} {v:.3f}" for v, n in imp if v > 0))
        p(export_text(t, feature_names=names, decimals=4))
open("results/distill_weak_trees.txt", "w").write("\n".join(out) + "\n")
