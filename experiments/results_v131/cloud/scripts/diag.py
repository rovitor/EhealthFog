import sys, os
REPO = os.environ.get("EHEALTHFOG_REPO", os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")))
sys.path.insert(0, os.path.join(REPO,'python')); sys.path.insert(0, os.path.join(REPO,'python','tests'))
import numpy as np, pandas as pd
from ehealth_marl import EhealthMobileEnv
from gate import POL, MAIN, SC, CAP, RW
pol_name, seed, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
env = EhealthMobileEnv(sim={**MAIN, **SC["weakedge"], **CAP}, n_targets=4, n_normal=2, reward=RW)
obs, _ = env.reset(seed=seed); done = False; t = 0; rec = []
pol = POL[pol_name]
while not done:
    acts = {a: pol(obs[a]) for a in env.possible_agents}
    O = np.array([obs[a] for a in env.possible_agents])
    rec.append(dict(t=t, host_util=O[:, 4].mean(), host_util_max=O[:, 4].max(), hostq=O[:, 5].max()*20, d6=O[:, 6].mean(),
                    own_rq=O[:, 2].mean()*20, mig=(O[:, 11] > 0.024).mean(), routine_on=np.mean([(v // 12) for v in acts.values()]),
                    lat=O[:, 13].mean()*20, fog=O[:, 8].mean()))
    obs, r, term, _, info = env.step(acts); done = all(term.values()); t += 1
env._bridge.write_csv(out)
pd.DataFrame(rec).to_csv(out + "_epochs.csv", index=False)
print(info["patient_0"]["episode"])
