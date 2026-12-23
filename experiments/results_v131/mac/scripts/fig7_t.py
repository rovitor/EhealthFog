# Figure 7: return versus edge-server capacity (mean and 95% t half-width, n = 10 episodes per point).
# Writes fig7_return_vs_edge_mips.pdf and .png.
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fig7_return_vs_edge_mips")
MIPS = [3000, 3500, 4000, 4500, 5000, 6000]
SERIES = [
    ("MA-EFM-R+cap", "#257de0",
     [-176.983, -147.944, -131.889, -120.492, -112.707, -102.731],
     [23.820, 12.414, 7.761, 4.752, 3.149, 1.911]),
    ("FogR-L+cap", "#f47230",
     [-129.334, -128.963, -127.497, -127.236, -127.045, -126.298],
     [3.520, 3.538, 3.482, 3.419, 3.478, 3.456]),
]

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": "#c2c2c2", "axes.labelcolor": "#666666",
    "xtick.color": "#666666", "ytick.color": "#666666", "text.color": "#191919",
    "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42,
})
fig, ax = plt.subplots(figsize=(5.2, 3.2))
ax.set_axisbelow(True)
ax.grid(axis="y", color="#e7e7e7", lw=0.8)
for name, color, mean, hw in SERIES:
    ax.errorbar(MIPS, mean, yerr=hw, color=color, lw=2, marker="o", ms=5, capsize=3, elinewidth=1.2,
                markeredgecolor="white", markeredgewidth=1.5)
    ax.annotate(name, (MIPS[-1], mean[-1]), xytext=(8, 0), textcoords="offset points", va="center")
ax.axvline(4500, color="#666666", lw=1, ls=(0, (3, 3)))
ax.text(4520, -185, "threshold\n4500 MIPS", fontsize=8, va="bottom")
ax.set_xlabel("Edge server capacity (MIPS)")
ax.set_ylabel("Episode return (rw2), higher is better")
ax.set_xticks(MIPS)
ax.set_xlim(2850, 7000)
fig.tight_layout()
fig.savefig(OUT + ".pdf")
fig.savefig(OUT + ".png", dpi=200)
