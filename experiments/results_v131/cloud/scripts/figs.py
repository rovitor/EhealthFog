import pandas as pd, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
OUT='figures/'
INK='#191919'; INK2='#666666'; GRID='#e7e7e7'; AX='#c2c2c2'; S1='#257de0'; S2='#f47230'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.edgecolor':AX,'axes.labelcolor':INK2,
 'xtick.color':INK2,'ytick.color':INK2,'text.color':INK,'axes.spines.top':False,'axes.spines.right':False})
# Fig 7: return vs edge MIPS
d=pd.read_csv('../edge_mips_sweep.csv')
d['mips']=d.sc.str[1:].astype(int)
g=d.groupby(['pol','mips'])['return'].agg(['mean','std','count']).reset_index()
g['ci']=1.96*g['std']/np.sqrt(g['count'])
fig,ax=plt.subplots(figsize=(5.2,3.2))
ax.grid(axis='y',color=GRID,lw=0.8); ax.set_axisbelow(True)
lab={'efmR':('MA-EFM-R+cap',S1),'fogR_local':('FogR-L+cap',S2)}
for p,(name,c) in lab.items():
    s=g[g.pol==p]
    ax.errorbar(s.mips,s['mean'],yerr=s.ci,color=c,lw=2,marker='o',ms=5,capsize=3,elinewidth=1.2,
                markeredgecolor='white',markeredgewidth=1.5)
    ax.annotate(name,(s.mips.iloc[-1],s['mean'].iloc[-1]),xytext=(8,0),textcoords='offset points',va='center',color=INK,fontsize=9)
ax.axvline(4500,color=INK2,lw=1,ls=(0,(3,3)))
ax.text(4520,ax.get_ylim()[0] if False else -185,'threshold\n4500 MIPS',color=INK2,fontsize=8,va='bottom')
ax.set_xlabel('Edge server capacity (MIPS)'); ax.set_ylabel('Episode return (rw2), higher is better')
ax.set_xticks(sorted(g.mips.unique())); ax.set_xlim(2850,7000)
fig.tight_layout(); fig.savefig(OUT+'fig7_return_vs_edge_mips.pdf'); fig.savefig(OUT+'fig7_return_vs_edge_mips.png',dpi=200)
# Fig 8: heatmap
m=pd.read_csv('../figdata/campaign_v2_means.csv')
f=pd.read_csv('../figdata/fogR_rules.csv')
f=f[f.pol=='fogR_local'].groupby('sc')['return'].mean().rename('return').reset_index().rename(columns={'sc':'scenario'}); f['policy']='fogR'
m=pd.concat([m[['scenario','policy','return']],f])
pols=[('local','Local'),('host_followme','Host follow-me'),('greedy_followme','Greedy follow-me'),('ca_followme','CA follow-me'),('ca_fogfollowme','CA Fog follow-me'),
      ('ma_edge_followme','MA-EFM'),('fogR','FogR-L+cap'),('ma_efm_routine+cap','MA-EFM-R+cap')]
scs=[('main','main'),('bg0','bg0'),('bg0.8','bg0.8'),('dev2700','dev2700'),('fastmob','fastmob'),('weakedge','weakedge')]
M=np.array([[m[(m.scenario==s)&(m.policy==p)]['return'].mean() for s,_ in scs] for p,_ in pols])
cmap=LinearSegmentedColormap.from_list('b',['#cce3fd','#9dc8f7','#6aabf1','#338ced','#2370cd','#1757ac','#0e3d7e'])
lo,hi=-400,-100
fig,ax=plt.subplots(figsize=(6.2,3.6))
im=ax.imshow(np.clip(M,lo,hi),cmap=cmap,vmin=lo,vmax=hi,aspect='auto')
for i in range(M.shape[0]):
    for j in range(M.shape[1]):
        v=M[i,j]; best=v==np.nanmax(M[:,j])
        ax.text(j,i,f'{v:.0f}',ha='center',va='center',fontsize=8,fontweight='bold' if best else 'normal',
                color='white' if np.clip(v,lo,hi)>-230 else INK)
ax.set_xticks(range(len(scs))); ax.set_xticklabels([n for _,n in scs]); ax.xaxis.tick_top()
ax.set_yticks(range(len(pols))); ax.set_yticklabels([n for _,n in pols])
ax.tick_params(length=0); [sp.set_visible(False) for sp in ax.spines.values()]
ax.set_xticks(np.arange(-.5,len(scs)),minor=True); ax.set_yticks(np.arange(-.5,len(pols)),minor=True)
ax.grid(which='minor',color='white',lw=2); ax.tick_params(which='minor',length=0)
cb=fig.colorbar(im,ax=ax,fraction=0.04,pad=0.02); cb.outline.set_visible(False)
cb.set_label('Mean return over 10 episodes (clipped at -400)',color=INK2,fontsize=8); cb.ax.tick_params(colors=INK2,labelsize=8)
fig.tight_layout(); fig.savefig(OUT+'fig8_heatmap_scenario_policy.pdf'); fig.savefig(OUT+'fig8_heatmap_scenario_policy.png',dpi=200)
print(np.round(M,1))
