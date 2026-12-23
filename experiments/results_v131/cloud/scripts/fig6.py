import pandas as pd, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
OUT='figures/'
INK='#191919'; INK2='#666666'; GRID='#e7e7e7'; AX='#c2c2c2'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.edgecolor':AX,'axes.labelcolor':INK2,
 'xtick.color':INK2,'ytick.color':INK2,'text.color':INK,'axes.spines.top':False,'axes.spines.right':False})
q=pd.read_csv('../figdata/fig6_quantiles.csv')
S=[('ma_efm_routine+cap','MA-EFM-R+cap','#257de0'),('fogr_l+cap','FogR-L+cap','#f47230'),
   ('ma_edge_followme','MA-EFM','#00b894'),('ca_fogfollowme','CA Fog follow-me','#f2a600')]
fig,(a,b)=plt.subplots(1,2,figsize=(7.2,3.0))
for k,n,c in S:
    a.plot(q[k],q.cdf,color=c,lw=2,label=n)
    b.plot(q[k],1-q.cdf.clip(upper=0.9999),color=c,lw=2,label=n)
for ax in (a,b):
    ax.axvline(20,color=INK2,lw=1,ls=(0,(3,3))); ax.grid(color=GRID,lw=0.8); ax.set_axisbelow(True)
    ax.set_xlabel('Critical-window latency (ms)'); ax.set_xlim(4,45)
a.set_ylabel('Fraction of windows (CDF)'); a.set_ylim(0,1.01)
a.text(20.6,0.5,'deadline\n20 ms',color=INK2,fontsize=8)
b.set_yscale('log'); b.set_ylim(1e-3,1); b.set_ylabel('Fraction above latency (1 - CDF)')
a.legend(frameon=False,loc='lower right',fontsize=8)
fig.tight_layout(); fig.savefig(OUT+'fig6_cdf_critical_latency.pdf'); fig.savefig(OUT+'fig6_cdf_critical_latency.png',dpi=200)
