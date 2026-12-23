# Figure 5: depth-2 tree fitted on the greedy decisions of the best 9-action MAPPO policy (seeds 4001-4005,
# results/tree_fidelity_4001.py). The split of the o11 > 0.014 branch gives "device" on both sides and is drawn as one leaf.
import os
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
OUT = os.path.dirname(os.path.abspath(__file__)) + '/'
INK='#191919'; INK2='#666666'; LINE='#8a8a8a'; S1='#257de0'; S2='#f47230'; F1='#cce3fd'; F2='#fde3d3'; FN='#f2f2f2'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'text.color':INK})
def box(ax,x,y,w,h,txt,fc=FN,ec=LINE,fs=9,bold=False):
    ax.add_patch(FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=0.02,rounding_size=0.08',fc=fc,ec=ec,lw=1))
    ax.text(x,y,txt,ha='center',va='center',fontsize=fs,fontweight='bold' if bold else 'normal')
def arr(ax,a,b,c=LINE,ls='-',lw=1.2,rad=0):
    ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=10,color=c,lw=lw,ls=ls,connectionstyle=f'arc3,rad={rad}'))
fig,ax=plt.subplots(figsize=(5.2,3.0)); ax.set_xlim(0,10); ax.set_ylim(0,6); ax.axis('off')
box(ax,5,5.2,5.4,0.8,'remaining migration time  $o_{11} \\leq 0.014$ ?\n(no migration in progress)',fs=8)
box(ax,3.2,3.2,5.4,0.8,'host is the current edge server  $o_{7} > 0.5$ ?\n(equivalent here to delay < D/2)',fs=8)
box(ax,8.3,3.2,2.4,0.7,'device',fc=F2,ec=S2,bold=True)
box(ax,1.6,1.0,2.4,0.7,'service host',fc=F1,ec=S1,bold=True)
box(ax,4.9,1.0,2.4,0.7,'device',fc=F2,ec=S2,bold=True)
arr(ax,(4.0,4.8),(3.4,3.62),c=INK2); ax.text(3.35,4.25,'yes',color=INK2,fontsize=8)
arr(ax,(6.4,4.8),(8.0,3.57),c=INK2); ax.text(7.4,4.25,'no',color=INK2,fontsize=8)
arr(ax,(2.4,2.8),(1.8,1.37),c=INK2); ax.text(1.7,2.1,'yes',color=INK2,fontsize=8)
arr(ax,(4.0,2.8),(4.7,1.37),c=INK2); ax.text(4.55,2.1,'no',color=INK2,fontsize=8)
ax.text(5,0.1,'Target of each critical window (service always migrates to the current Edge)',ha='center',fontsize=7.5,color=INK2)
fig.tight_layout(); fig.savefig(OUT+'fig5_tree_maefm.pdf'); fig.savefig(OUT+'fig5_tree_maefm.png',dpi=200)
