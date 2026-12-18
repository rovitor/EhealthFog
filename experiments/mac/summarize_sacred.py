# Usage: python results/summarize_sacred.py <sacred_run>/metrics.json <out.csv>  (per-evaluation test metrics + first/last train stats)
import json,csv,sys
m=json.load(open(sys.argv[1]))
tk=['test_return_mean','test_critical_mean_ms_mean','test_deadline_miss_rate_mean','test_migrations_mean','test_backhaul_MB_mean','test_normal_mean_ms_mean']
steps=m[tk[0]]['steps']
for k in tk: assert m[k]['steps']==steps,k
w=csv.writer(open(sys.argv[2],'w'))
w.writerow(['kind','t_env']+tk+['return_mean','migrations_mean'])
for i,s in enumerate(steps): w.writerow(['test',s]+[round(m[k]['values'][i],4) for k in tk]+['',''])
r,g=m['return_mean'],m['migrations_mean']
print('train points',len(r['steps']),'test points',len(steps),'last train step',r['steps'][-1])
for i in (0,-1):
    assert r['steps'][i]==g['steps'][i]
    w.writerow(['train',r['steps'][i]]+['']*len(tk)+[round(r['values'][i],4),round(g['values'][i],4)])
