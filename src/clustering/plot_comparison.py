"""Plot the two verified runs after running reproduce.py."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
INK = "#162e44"
COLORS = ["#1468b0", "#007961", "#ce4817"]


def main():
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.85), sharey=True)
    fig.subplots_adjust(left=.085, right=.98, bottom=.26, top=.855, wspace=.11)
    for ax, folder, title in zip(axes, ["baseline", "traffic_control"],
                                 ["Without traffic control", "With traffic control"]):
        run = ROOT / "reproduced" / folder
        data = pd.read_csv(run / "results.csv")
        proxy_id = pd.read_csv(run / "evaluation.csv").proxy_cluster.iloc[0]
        proxy = ~data.filename.str.contains("direct")
        errors = proxy != (data.cluster == proxy_id)
        for group, color, marker in zip([~proxy, proxy], COLORS, ["o", "^"]):
            ax.scatter(data.volume_ratio[group], 1000 * data.average_rtt[group],
                       color=color, marker=marker, s=31, alpha=.77,
                       edgecolor="white", linewidth=.4)
        ax.scatter(data.volume_ratio[errors], 1000 * data.average_rtt[errors],
                   s=102, facecolors="none", edgecolors=COLORS[2], linewidths=1.6)
        ax.set_title(title, loc="left", color=INK, fontsize=15, weight="bold", pad=15)
        ax.text(1, 1.07, f"{errors.sum()} errors", transform=ax.transAxes,
                ha="right", color=COLORS[2], weight="bold", fontsize=11)
        ax.set(xlim=(0, 18), ylim=(0, 310), xticks=range(0, 19, 3))
        ax.set_xlabel("Incoming bytes / outgoing bytes", labelpad=8, color=INK, fontsize=11)
        ax.tick_params(length=0, colors=INK, pad=6)
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(color="#dce5eb", linewidth=.7)
    axes[0].set_ylabel("Mean adjusted delay (ms)", color=INK, labelpad=10, fontsize=11)
    handles = [Line2D([], [], linestyle="", marker=m, markersize=8,
                      markeredgecolor=c, markerfacecolor=c if m != "o" or i == 0 else "none")
               for i, (c, m) in enumerate(zip(COLORS, ["o", "^", "o"]))]
    fig.legend(handles, ["Direct", "Proxy", "Misclassified capture"], loc="lower center",
               ncol=3, frameon=False, labelcolor=INK, fontsize=11, borderaxespad=1)
    fig.savefig(ROOT / "docs/figures/comparison.png", dpi=180, facecolor="white")


if __name__ == "__main__":
    main()
