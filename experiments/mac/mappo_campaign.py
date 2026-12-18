"""MAPPO checkpoints on the campaign_v2 scenarios: same environments, reward (team rw2), admission control and tail
latencies as python/tests/campaign_mobile.py, with actions from a saved EPyMARL MAPPO agent (RNNAgent, inputs = obs +
agent-id one-hot, as EPyMARL's BasicMAC builds them). Modes: greedy (argmax) and stochastic (one draw, torch generator
seeded per (policy, scenario, seed)).

Usage: python results/mappo_campaign.py --out results/mappo_v2.csv [--seeds ...] [--scenarios ...] [--jobs 5]
       [--pass main|nocap_greedy|all] [--ep-timeout 2700]
Each finished episode row is appended to the CSV; rows already there (scenario, seed, policy, mode) are skipped, so a
stopped run resumes by rerunning the same command. An episode that exceeds --ep-timeout seconds of wall time is
recorded as "timeout (saturated)".
"""
import argparse, csv, glob, json, os, sys, tempfile, time, zlib
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace as SN

P = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P / "src" / "EhealthFog" / "python"))
sys.path.insert(0, str(P / "src" / "EhealthFog" / "python" / "tests"))
sys.path.insert(0, str(P / "src" / "epymarl_eval" / "src"))

import numpy as np  # noqa: E402
import torch as th  # noqa: E402
from ehealth_marl import EhealthMobileEnv  # noqa: E402
from modules.agents.rnn_agent import RNNAgent  # noqa: E402
import campaign_mobile as cm  # noqa: E402   (MAIN, SCENARIOS, RW, CAP, tails)

POLICIES = {   # name -> (run dir, checkpoint, n_normal, admission control)
    "mappo_s1_177000": ("results/pilot_l14mix_mappo", 177000, 1, False),
    "mappo_routine_277800": ("results/pilot_dev2700_norm_eta01_mappo_s1", 277800, 2, False),
    "mappo_routine_277800+cap": ("results/pilot_dev2700_norm_eta01_mappo_s1", 277800, 2, True),
}
COLS = ["scenario", "policy", "mode", "seed", "return", "status", "critical", "critical_mean_ms", "critical_p95_ms",
        "critical_p99_ms", "deadline_miss_rate", "normal_mean_ms", "normal_p95_ms", "normal_p99_ms", "migrations",
        "migration_MB", "backhaul_MB", "handovers"]


def load_agent(run, step):
    cfg = json.load(open(P / run / "sacred_run" / "config.json"))
    ea = cfg["env_args"]
    n_actions = int(ea["n_targets"]) * 3 * int(ea.get("n_normal", 1))
    n_agents = int(ea["patients"])
    obs_dim = EhealthMobileEnv.OBS_DIM
    assert cfg["obs_agent_id"] and not cfg["obs_last_action"] and cfg["agent"] == "rnn"
    args = SN(hidden_dim=cfg["hidden_dim"], use_rnn=cfg["use_rnn"], n_actions=n_actions)
    agent = RNNAgent(obs_dim + n_agents, args)
    path = glob.glob(str(P / run / "models" / "mappo_seed*" / str(step)))
    assert len(path) == 1, path
    agent.load_state_dict(th.load(os.path.join(path[0], "agent.th"), map_location="cpu"))
    agent.eval()
    return agent, int(ea["n_targets"]), int(ea.get("n_normal", 1)), n_agents, args.hidden_dim


def run_episode(env, agent, n_agents, hid, seed, mode, gen, timeout):
    obs, _ = env.reset(seed=seed)
    agents = env.possible_agents
    eye = th.eye(n_agents)
    h = th.zeros(n_agents, hid)
    done, ret, t0 = False, 0.0, time.time()
    while not done:
        if time.time() - t0 > timeout:
            return None, None
        o = th.tensor(np.stack([obs[a] for a in agents]), dtype=th.float32)
        with th.no_grad():
            logits, h = agent(th.cat([o, eye], dim=1), h)
        if mode == "greedy":
            act = logits.argmax(dim=1)
        else:
            act = th.multinomial(th.softmax(logits, dim=1), 1, generator=gen).squeeze(1)
        obs, r, term, _, info = env.step({a: int(act[i]) for i, a in enumerate(agents)})
        ret += r[agents[0]]
        done = all(term.values())
    return ret, info[agents[0]]["episode"]


def run(job):
    scen, seed, sim_time, units, timeout, out = job
    rows = []
    tmp = tempfile.mkdtemp(prefix="mappo_campaign_")
    for pol in dict.fromkeys(u[0] for u in units):
        run_dir, step, _, cap = POLICIES[pol]
        agent, n_targets, n_normal, n_agents, hid = load_agent(run_dir, step)
        sim = {**cm.MAIN, **cm.SCENARIOS[scen], "simTime": sim_time, **(cm.CAP if cap else {})}
        env = None
        for p2, mode in units:
            if p2 != pol:
                continue
            if env is None:
                env = EhealthMobileEnv(sim=sim, n_targets=n_targets, n_normal=n_normal, reward=cm.RW)
            gen = th.Generator().manual_seed(zlib.crc32(f"{pol}|{scen}|{seed}".encode()))
            ret, ep = run_episode(env, agent, n_agents, hid, seed, mode, gen, timeout)
            row = {"scenario": scen, "policy": pol, "mode": mode, "seed": seed}
            if ret is None:
                env.close(); env = None
                row.update({"status": "timeout (saturated)"})
            else:
                prefix = os.path.join(tmp, f"{pol}_{mode}")
                env._bridge.write_csv(prefix)
                row.update({"return": ret, "status": "ok", **ep, **cm.tails(prefix)})
            print(scen, pol, mode, seed, row.get("return", row["status"]), flush=True)
            with open(out, "a", newline="") as f:   # one row at a time, so a stop loses at most one episode
                w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
                if f.tell() == 0:
                    w.writeheader()
                w.writerow(row)
            rows.append(row)
        if env is not None:
            env.close()
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, nargs="+", default=list(range(2001, 2011)))
    p.add_argument("--scenarios", nargs="+", default=list(cm.SCENARIOS))
    p.add_argument("--simTime", type=int, default=10000)
    p.add_argument("--jobs", type=int, default=5)
    p.add_argument("--out", required=True)
    p.add_argument("--pass", dest="which", default="main", choices=["main", "nocap_greedy", "all"])
    p.add_argument("--ep-timeout", type=float, default=2700)
    o = p.parse_args()
    out = str(P / o.out) if not os.path.isabs(o.out) else o.out
    done = set()
    if os.path.exists(out):
        with open(out) as f:
            done = {(r["scenario"], int(r["seed"]), r["policy"], r["mode"]) for r in csv.DictReader(f)}
    all_units = [(pol, mode) for pol in POLICIES for mode in ("greedy", "stochastic")]
    nocap_g = ("mappo_routine_277800", "greedy")   # likely to saturate: run it last, in its own pass
    sel = {"main": [u for u in all_units if u != nocap_g], "nocap_greedy": [nocap_g], "all": all_units}[o.which]
    jobs = []
    for s in o.scenarios:
        for k in o.seeds:
            units = [u for u in sel if (s, k, u[0], u[1]) not in done]
            if units:
                jobs.append((s, k, o.simTime, units, o.ep_timeout, out))
    print(f"{len(jobs)} jobs, {sum(len(j[3]) for j in jobs)} episodes", flush=True)
    with Pool(o.jobs) as pool:
        for _ in pool.imap_unordered(run, jobs):
            pass
