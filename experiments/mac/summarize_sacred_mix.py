# Usage: python results/summarize_sacred_mix.py <sacred_run>/metrics.json <out.csv>
# Summary for runs trained with common_reward=False (EPyMARL logs one return per agent, no team return):
# per-evaluation test metrics + the per-agent return averaged over agents, and first/last train stats.
import csv
import json
import sys

m = json.load(open(sys.argv[1]))
tk = ['test_critical_mean_ms_mean', 'test_deadline_miss_rate_mean', 'test_migrations_mean', 'test_backhaul_MB_mean',
      'test_normal_mean_ms_mean']
ag = [k for k in (f'test_agent_{i}_return_mean' for i in range(1000)) if k in m]
tr = [k for k in (f'agent_{i}_return_mean' for i in range(1000)) if k in m]
steps = m[tk[0]]['steps']
w = csv.writer(open(sys.argv[2], 'w'))
w.writerow(['kind', 't_env', 'test_agent_return_mean(avg over agents, individual)'] + tk + ['agent_return_mean', 'migrations_mean'])
for i, s in enumerate(steps):
    w.writerow(['test', s, round(sum(m[a]['values'][i] for a in ag) / len(ag), 4)]
               + [round(m[k]['values'][i], 4) for k in tk] + ['', ''])
for i in (0, -1):
    w.writerow(['train', m[tr[0]]['steps'][i], ''] + [''] * len(tk)
               + [round(sum(m[a]['values'][i] for a in tr) / len(tr), 4), round(m['migrations_mean']['values'][i], 4)])
print(f'{len(steps)} test points, {len(ag)} agents')
