# Greedy and stochastic single-episode evaluation of saved MAPPO checkpoints (eval copy src/epymarl_eval, whose
# SoftPoliciesSelector takes the argmax when test_mode and test_greedy, and which accepts torch_seed).
# For every (run, checkpoint): one episode per seed 2001-2004 with greedy actions, and the same episodes with sampled
# actions for torch seeds 1-5. Always the team rw2 return: rw_eta 0.01, common_reward=True, rw_mix=0; the other env
# args (devMips, n_normal, network, reward weights) are taken from the run's own sacred config.json.
# Usage: python results/eval_greedy.py <label> <pilot dir> <checkpoint> [<label> <pilot dir> <checkpoint> ...]
# Appends rows to results/eval_greedy_summary.csv; skips (label, checkpoint, mode, seed, torch_seed) rows already there.
import csv
import glob
import json
import os
import subprocess
import sys

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVAL = os.path.join(P, "src", "epymarl_eval")
SAC = os.path.join(EVAL, "results", "sacred", "mappo")
OUTCSV = os.path.join(P, "results", "eval_greedy_summary.csv")
OUTDIR = os.path.join(P, "results", "eval_greedy")
EPISODES = [2001, 2002, 2003, 2004]
TORCH_SEEDS = [1, 2, 3, 4, 5]
TIMEOUT = int(os.environ.get("EVAL_TIMEOUT", "1800"))   # seconds per single-episode eval; a timeout is recorded as such
ENV_KEYS = ["mobScale", "load", "contention", "bgUtil", "migPriority", "liveMigration", "devMips", "n_normal",
            "rw_alpha", "rw_beta", "rw_delta", "rw_lcap"]
COLS = ["run", "checkpoint", "mode", "seed", "torch_seed", "return", "critical_ms", "miss", "normal_ms", "migrations",
        "backhaul_MB"]
KS = ["test_return_mean", "test_critical_mean_ms_mean", "test_deadline_miss_rate_mean", "test_normal_mean_ms_mean",
      "test_migrations_mean", "test_backhaul_MB_mean"]


def done_rows():
    if not os.path.exists(OUTCSV):
        return set()
    with open(OUTCSV) as f:
        return {(r["run"], r["checkpoint"], r["mode"], r["seed"], r["torch_seed"]) for r in csv.DictReader(f)}


def newest_eval_dir():
    ds = [d for d in glob.glob(os.path.join(SAC, "*", "*")) if os.path.basename(d).isdigit()]
    return max(ds, key=os.path.getmtime) if ds else None


def main(args):
    os.makedirs(OUTDIR, exist_ok=True)
    new_file = not os.path.exists(OUTCSV)
    f = open(OUTCSV, "a", newline="")
    w = csv.writer(f)
    if new_file:
        w.writerow(COLS); f.flush()
    have = done_rows()
    env = dict(os.environ, PYTHONWARNINGS="ignore",
               PYTHONPATH=os.path.join(P, "src", "EhealthFog", "python") + ":" + os.environ.get("PYTHONPATH", ""))
    for i in range(0, len(args), 3):
        label, pilot, step = args[i], args[i + 1], int(args[i + 2])
        pilot = pilot if os.path.isabs(pilot) else os.path.join(P, pilot)
        ea = json.load(open(os.path.join(pilot, "sacred_run", "config.json")))["env_args"]
        models = glob.glob(os.path.join(pilot, "models", "mappo_seed*"))
        assert len(models) == 1, models
        assert os.path.isdir(os.path.join(models[0], str(step))), f"no checkpoint {step} in {models[0]}"
        over = [f"env_args.{k}={ea[k]}" for k in ENV_KEYS if k in ea] + ["env_args.rw_eta=0.01", "env_args.rw_mix=0.0"]
        greedy = [("greedy", ep, "") for ep in EPISODES]
        stoch = [("stochastic", ep, ts) for ep in EPISODES for ts in TORCH_SEEDS]
        # EVAL_ORDER=stochastic_first (n_normal=2 checkpoints: stochastic is the main number, greedy may saturate)
        jobs = stoch + greedy if os.environ.get("EVAL_ORDER") == "stochastic_first" else greedy + stoch
        if os.environ.get("EVAL_MODES") == "stochastic":   # skip greedy entirely
            jobs = stoch
        for mode, ep, ts in jobs:
            key = (label, str(step), mode, str(ep), str(ts))
            if key in have:
                continue
            cmd = ["python3", "src/main.py", "--config=mappo", "--env-config=ehealth_mobile", "with",
                   "common_reward=True", "reward_scalarisation=mean", "use_cuda=False", "evaluate=True",
                   f"checkpoint_path={models[0]}", f"load_step={step}", f"seed={ep}", "test_nepisode=1",
                   "runner=episode", "batch_size_run=1", f"test_greedy={mode == 'greedy'}",
                   f"local_results_path={OUTDIR}"] + ([f"torch_seed={ts}"] if ts != "" else []) + over
            tag = f"{label}_{step}_{mode}_{ep}" + (f"_t{ts}" if ts != "" else "")
            with open(os.path.join(OUTDIR, tag + ".log"), "w") as log:
                try:
                    rc = subprocess.call(cmd, cwd=EVAL, env=env, stdout=log, stderr=subprocess.STDOUT,
                                         timeout=TIMEOUT)
                except subprocess.TimeoutExpired:
                    # the child was killed; its JVM exits when its Python parent dies (stdin watcher in RlBridge)
                    print(f"TIMEOUT {tag} after {TIMEOUT} s", flush=True)
                    w.writerow([label, step, mode, ep, ts] + ["timeout (saturated)"] * len(KS)); f.flush()
                    continue
            d = newest_eval_dir()
            c = json.load(open(os.path.join(d, "config.json")))
            m = json.load(open(os.path.join(d, "metrics.json")))
            e = c["env_args"]
            ok = (rc == 0 and c.get("load_step") == step and c["seed"] == ep and c["test_greedy"] == (mode == "greedy")
                  and (c.get("torch_seed") == (ts if ts != "" else None)) and e["rw_eta"] == 0.01 and e["rw_mix"] == 0.0
                  and all(e.get(k) == ea[k] for k in ENV_KEYS if k in ea) and "test_return_mean" in m)
            if not ok:
                print(f"FAILED {tag} rc={rc} dir={d}", flush=True)
                continue
            w.writerow([label, step, mode, ep, ts] + [round(m[k]["values"][-1], 4) for k in KS]); f.flush()
            print(f"{tag}: return {m['test_return_mean']['values'][-1]:.2f}", flush=True)
    f.close()


if __name__ == "__main__":
    main(sys.argv[1:])
