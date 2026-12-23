import pandas as pd, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
OUT='figures/'
INK='#191919'; INK2='#666666'; GRID='#e7e7e7'; AX='#c2c2c2'
C=['#257de0','#f47230','#00b894','#f2a600','#ee7fac']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.edgecolor':AX,'axes.labelcolor':INK2,
 'xtick.color':INK2,'ytick.color':INK2,'text.color':INK,'axes.spines.top':False,'axes.spines.right':False})
d=pd.read_csv('../figdata/fig4_wide.csv'); d=d[d.t_env>600]
fig,(a,b)=plt.subplots(1,2,figsize=(7.2,3.0),sharey=True)
for i in range(1,6):
    s=d[d.run==f'mappo_s{i}']; a.plot(s.t_env/1e3,s.test_critical_ms,color=C[i-1],lw=2,marker='o',ms=3,label=f'seed {i}')
for sc,c,n in [('main',C[0],'trained on main'),('weakedge',C[1],'trained on weakedge')]:
    for k in (1,2,3):
        s=d[d.run==f'cap_{sc}_s{k}']; b.plot(s.t_env/1e3,s.test_critical_ms,color=c,lw=1.5,alpha=0.9,label=n if k==1 else None)
for ax,t in [(a,'(a) 9 actions, no admission limit'),(b,'(b) 18 actions with admission limit')]:
    ax.grid(color=GRID,lw=0.8); ax.set_axisbelow(True); ax.set_xlabel('Environment steps (thousands)')
    ax.set_title(t,fontsize=9,color=INK,loc='left'); ax.set_xlim(0,300)
a.set_ylabel('Mean critical latency in test (ms)'); a.set_ylim(7,17)
a.legend(frameon=False,fontsize=8,ncol=2,loc='lower left'); b.legend(frameon=False,fontsize=8,loc='upper right')
fig.tight_layout(); fig.savefig(OUT+'fig4_training_curves.pdf'); fig.savefig(OUT+'fig4_training_curves.png',dpi=200)
