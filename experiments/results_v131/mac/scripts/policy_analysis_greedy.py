# Runs one greedy episode of a saved EPyMARL MAPPO policy and logs every agent's action with its observation.
# Copy of policy_analysis.py that uses the eval copy src/epymarl_eval (argmax action selector) and takes the episode
# seed as 6th argument; it also prints the episode return.
# Usage (from the project folder, .venv active, JAVA_HOME set):
#   python results/policy_analysis.py <label> <eval sacred config.json> <models dir> <step> <out_raw.csv>
# The config.json of an eval run (results/eval_*/sacred_<step>/config.json) gives the exact env and algorithm args.
import csv
import json
import os
import sys
from types import SimpleNamespace as SN

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(P, "src", "epymarl_eval", "src"))
sys.path.insert(0, os.path.join(P, "src", "EhealthFog", "python"))

import torch as th  # noqa: E402
from components.episode_buffer import ReplayBuffer  # noqa: E402
from components.transforms import OneHot  # noqa: E402
from controllers import REGISTRY as mac_REGISTRY  # noqa: E402
from learners import REGISTRY as le_REGISTRY  # noqa: E402
from runners import REGISTRY as r_REGISTRY  # noqa: E402
from utils.logging import get_logger, Logger  # noqa: E402

label, cfg_path, models, step, out = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
seed = int(sys.argv[6])
assert not os.path.exists(out), out
cfg = json.load(open(cfg_path))
cfg.update(seed=seed, test_greedy=True, test_nepisode=2, runner="episode", batch_size_run=1, evaluate=True, use_cuda=False)
cfg["env_args"]["seed"] = cfg["seed"]   # as EPyMARL's main.py does (first episode = seed 2001 with the seed() patch)
args = SN(**cfg)
args.device = "cpu"
logger = Logger(get_logger())

runner = r_REGISTRY[args.runner](args=args, logger=logger)
env_info = runner.get_env_info()
args.n_agents, args.n_actions, args.state_shape = env_info["n_agents"], env_info["n_actions"], env_info["state_shape"]
scheme = {
    "state": {"vshape": env_info["state_shape"]},
    "obs": {"vshape": env_info["obs_shape"], "group": "agents"},
    "actions": {"vshape": (1,), "group": "agents", "dtype": th.long},
    "avail_actions": {"vshape": (env_info["n_actions"],), "group": "agents", "dtype": th.int},
    "terminated": {"vshape": (1,), "dtype": th.uint8},
    "reward": {"vshape": (1,)} if args.common_reward else {"vshape": (args.n_agents,)},
}
groups = {"agents": args.n_agents}
preprocess = {"actions": ("actions_onehot", [OneHot(out_dim=args.n_actions)])}
buffer = ReplayBuffer(scheme, groups, 1, env_info["episode_limit"] + 1, preprocess=preprocess, device="cpu")
mac = mac_REGISTRY[args.mac](buffer.scheme, groups, args)
runner.setup(scheme=scheme, groups=groups, preprocess=preprocess, mac=mac)
learner = le_REGISTRY[args.learner](mac, buffer.scheme, logger, args)
learner.load_models(os.path.join(models, str(step)))

batch = runner.run(test_mode=True)
runner.close_env()
obs = batch["obs"][0].numpy()          # (T+1, n_agents, obs_dim)
act = batch["actions"][0, :, :, 0].numpy()  # (T+1, n_agents)
filled = batch["filled"][0, :, 0].numpy()
n_t = 3  # n_targets
with open(out, "w") as f:
    w = csv.writer(f)
    w.writerow(["policy", "seed", "epoch", "agent", "action", "target", "migration"] + [f"obs{k}" for k in range(obs.shape[2])])
    for t in range(obs.shape[0]):
        if not filled[t]:
            continue
        for a in range(obs.shape[1]):
            x = int(act[t, a])
            w.writerow([label, seed, t, a, x, x % n_t, x // n_t] + [round(float(v), 5) for v in obs[t, a]])
print(label, "seed", seed, "return", runner.test_returns, "epochs", int(filled.sum()), "agents", obs.shape[1], "->", out)
