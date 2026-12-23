import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import os
OUT=os.path.dirname(os.path.abspath(__file__))+'/'
INK='#191919'; INK2='#666666'; LINE='#8a8a8a'; S1='#257de0'; S2='#f47230'; F1='#cce3fd'; F2='#fde3d3'; FN='#f2f2f2'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'text.color':INK})
def arr(ax,a,b,c=LINE,ls='-',lw=1.2,rad=0,both=False):
    ax.add_patch(FancyArrowPatch(a,b,arrowstyle='<|-|>' if both else '-|>',mutation_scale=10,color=c,lw=lw,ls=ls,connectionstyle=f'arc3,rad={rad}'))
fig,ax=plt.subplots(figsize=(7,1.9)); ax.set_xlim(0,10.4); ax.set_ylim(-0.25,2.0); ax.axis('off')
steps=[('Train MAPPO\n(individual rewards,\n1 agent per patient)',F1,S1),('Log greedy actions\n(observation, action)',FN,LINE),('Fit CART trees\n(depth 2-5)',FN,LINE),('Write the rule\n(≤ 2 conditions)',F2,S2),('Validate in\n6 scenarios,\n10 episodes',FN,LINE)]
xs=[1.0,3.1,5.2,7.3,9.4]
for x,(t,fc,ec) in zip(xs,steps):
    ax.add_patch(FancyBboxPatch((x-0.92,1.2-0.5),1.84,1.0,boxstyle='round,pad=0.02,rounding_size=0.1',fc=fc,ec=ec,lw=1.2))
    ax.text(x,1.2,t,ha='center',va='center',fontsize=8)
for a,b in zip(xs,xs[1:]): arr(ax,(a+0.95,1.2),(b-0.95,1.2),c=INK2)
arr(ax,(9.4,0.66),(1.0,0.66),c=INK2,ls='--',rad=-0.1)
ax.text(5.2,-0.05,'a rule that fails validation sends us back to training (new scenario, action or reward)',ha='center',fontsize=7.5,color=INK2)
fig.tight_layout(); fig.savefig(OUT+'fig2_discovery_loop.pdf'); fig.savefig(OUT+'fig2_discovery_loop.png',dpi=200)
