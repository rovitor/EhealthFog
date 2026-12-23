import sys, wfdb
d = sys.argv[1]; out = sys.argv[2]
recs = [l.strip() for l in open(f"{d}/RECORDS")] if False else None
import os
recs = sorted({f[:-4] for f in os.listdir(d) if f.endswith('.atr')})
BEATS = set("NLRBAaJSVrFejnE/fQ!")
ABN = set("AaJSVEF!")
L = ["# MIT-BIH Arrhythmia Database (PhysioNet, ODC-By 1.0): one line per record, record id then one character per",
     "# annotated beat in order: 1 = abnormal (AAMI classes S, V, F: A a J S V E F, plus ventricular flutter !), 0 = other beat."]
for r in recs:
    a = wfdb.rdann(f"{d}/{r}", "atr")
    L.append(r + "," + "".join("1" if s in ABN else "0" for s in a.symbol if s in BEATS))
open(out, "w").write("\n".join(L) + "\n")
