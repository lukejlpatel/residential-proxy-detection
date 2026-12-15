#!/usr/bin/env python3
import argparse
import os
import re
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from sklearn.decomposition import PCA
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support, accuracy_score
from sklearn.preprocessing import StandardScaler

MODES = ["direct", "proxy", "gsticky", "groundrobin"]

def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)
    return path

def infer_columns(df: pd.DataFrame):
    # filename-like column
    if "filename" in df.columns:
        fname_col = "filename"
    elif "source_file" in df.columns:
        fname_col = "source_file"
    else:
        raise ValueError("Expected a filename column ('filename' or 'source_file').")
    if "cluster" not in df.columns:
        raise ValueError("Expected 'cluster' column in results CSV (output of cluster.py).")
    return fname_col, "cluster"

def infer_mode_from_name(name: str) -> str:
    low = name.lower()
    for m in MODES:
        if m in low:
            return m
    return "unknown"

def ground_truth_from_names(names: pd.Series) -> np.ndarray:
    # direct = 0 (negative), others = 1 (positive)
    return (~names.str.lower().str.contains("direct")).astype(int).values

def map_clusters(y_true: np.ndarray, clusters: np.ndarray):
    # choose the cluster with higher fraction of proxy (1) as proxy-like
    proxy_cluster = pd.Series(y_true).groupby(clusters).mean().idxmax()
    y_pred = (clusters == proxy_cluster).astype(int)
    return y_pred, proxy_cluster

def pca_scatter(df_num: pd.DataFrame, truth: np.ndarray, clusters: np.ndarray, outdir: str, annotate=None):
    scaler = StandardScaler()
    Xs = scaler.fit_transform(df_num.values)
    pca = PCA(n_components=2, random_state=42)
    Xp = pca.fit_transform(Xs)
    color_map = {0: "tab:blue", 1: "tab:orange"}
    colors = [color_map.get(int(val), "gray") for val in truth]
    marker_map = {0: "o", 1: "s"}  # cluster 0=circle, cluster 1=square
    markers = [marker_map.get(int(c), "o") for c in clusters]
    sizes = None
    if "average_rtt" in df_num.columns:
        avg_rtt = df_num["average_rtt"].values
        # normalize sizes to a reasonable range (20–200)
        min_size, max_size = 20, 200
        norm = (avg_rtt - avg_rtt.min()) / (np.ptp(avg_rtt) if np.ptp(avg_rtt) > 0 else 1)
        sizes = min_size + norm * (max_size - min_size)
    else:
        sizes = np.full(len(df_num), 50)
    plt.figure(figsize=(7.5, 6))
    for m in np.unique(markers):
        idx = [i for i, mk in enumerate(markers) if mk == m]
        plt.scatter(Xp[idx, 0], Xp[idx, 1], c=[colors[i] for i in idx],
                    marker=m, alpha=0.9, edgecolors="none", label=f"cluster {0 if m=='o' else 1}", s=[sizes[i] for i in idx])
    plt.xlabel("PCA 1"); plt.ylabel("PCA 2"); plt.title("PCA scatter (color=ground truth, shape=cluster)")
    if annotate is not None:
        for i, name in enumerate(annotate):
            plt.annotate(str(name), (Xp[i, 0], Xp[i, 1]), fontsize=7, alpha=0.6)
    legend_elems = [
        Line2D([0], [0], marker='o', color='w', label='direct (GT)', markerfacecolor='tab:blue', markersize=6),
        Line2D([0], [0], marker='o', color='w', label='proxy (GT)', markerfacecolor='tab:orange', markersize=6),
        Line2D([0], [0], marker='o', color='k', label='cluster 0', markerfacecolor='gray', markersize=6),
        Line2D([0], [0], marker='s', color='k', label='cluster 1', markerfacecolor='gray', markersize=6),
    ]
    plt.legend(handles=legend_elems, loc="best", fontsize=8)
    plt.tight_layout(); plt.savefig(os.path.join(outdir, "pca_scatter.png"), dpi=150); plt.close()

def per_feature_boxplots(df: pd.DataFrame, labels: np.ndarray, truth: np.ndarray, features: list, outdir: str):
    for feat in features:
        idx0 = np.where(labels == 0)[0]
        idx1 = np.where(labels == 1)[0]
        vals0 = df.iloc[idx0][feat].values
        vals1 = df.iloc[idx1][feat].values
        plt.figure(figsize=(5.5, 4))
        plt.boxplot([vals0, vals1], labels=["Cluster 0", "Cluster 1"], showfliers=False)
        x = np.concatenate([np.full_like(vals0, 1, float), np.full_like(vals1, 2, float)])
        y = np.concatenate([vals0, vals1])
        jitter = np.random.uniform(-0.06, 0.06, size=len(y))
        gt0 = truth[idx0]
        gt1 = truth[idx1]
        gt_concat = np.concatenate([gt0, gt1])
        color_map = {0: "tab:blue", 1: "tab:orange"}  # 0=direct, 1=proxy
        colors = [color_map.get(int(g), "gray") for g in gt_concat]
        plt.scatter(x + jitter, y, c=colors, s=12, alpha=0.7)
        legend_elems = [
            Line2D([0], [0], marker='o', color='w', label='direct', markerfacecolor='tab:blue', markersize=6),
            Line2D([0], [0], marker='o', color='w', label='proxy', markerfacecolor='tab:orange', markersize=6),
        ]
        plt.legend(handles=legend_elems, loc="best", fontsize=8)
        plt.ylabel(feat); plt.title(f"{feat} by cluster"); plt.tight_layout()
        safe = re.sub(r"[^\w_.-]", "_", feat)
        plt.savefig(os.path.join(outdir, f"box_{safe}.png"), dpi=150); plt.close()

def per_feature_histograms(df: pd.DataFrame, truth: np.ndarray, features: list, outdir: str):
    for feat in features:
        d = df.loc[truth == 0, feat].values
        p = df.loc[truth == 1, feat].values
        plt.figure(figsize=(5.8, 4))
        bins = 20
        plt.hist(d, bins=bins, alpha=0.6, label="direct", density=True)
        plt.hist(p, bins=bins, alpha=0.6, label="proxy", density=True)
        plt.xlabel(feat); plt.ylabel("density"); plt.title(f"Distribution: {feat}")
        plt.legend(); plt.tight_layout()
        safe = re.sub(r"[^\w_.-]", "_", feat)
        plt.savefig(os.path.join(outdir, f"hist_{safe}.png"), dpi=150); plt.close()

def per_feature_cdfs(df: pd.DataFrame, truth: np.ndarray, features: list, outdir: str):
    for feat in features:
        d = np.sort(df.loc[truth == 0, feat].values)
        p = np.sort(df.loc[truth == 1, feat].values)
        if len(d) == 0 or len(p) == 0:
            continue
        yd = np.arange(1, len(d)+1) / len(d)
        yp = np.arange(1, len(p)+1) / len(p)
        plt.figure(figsize=(5.8, 4))
        plt.plot(d, yd, drawstyle="steps-post", label="direct")
        plt.plot(p, yp, drawstyle="steps-post", label="proxy")
        plt.xlabel(feat); plt.ylabel("CDF"); plt.title(f"CDF: {feat}")
        plt.legend(); plt.tight_layout()
        safe = re.sub(r"[^\w_.-]", "_", feat)
        plt.savefig(os.path.join(outdir, f"cdf_{safe}.png"), dpi=150); plt.close()

def plot_confusion(y_true: np.ndarray, y_pred: np.ndarray, outdir: str):
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    plt.figure(figsize=(4.8, 4))
    plt.imshow(cm, cmap="Blues")
    plt.title("Confusion matrix (0=direct, 1=proxy)")
    plt.xlabel("Predicted"); plt.ylabel("True")
    for (i, j), v in np.ndenumerate(cm):
        plt.text(j, i, str(v), ha='center', va='center', color='black')
    plt.xticks([0, 1], ["direct", "proxy"])
    plt.yticks([0, 1], ["direct", "proxy"])
    plt.tight_layout(); plt.savefig(os.path.join(outdir, "confusion_matrix.png"), dpi=150); plt.close()

def plot_metrics_bar(precision: float, recall: float, f1: float, acc: float, outdir: str):
    names = ["Accuracy", "Precision", "Recall", "F1"]; vals = [acc, precision, recall, f1]
    plt.figure(figsize=(5.5, 4)); plt.bar(names, vals); plt.ylim(0, 1)
    for i, v in enumerate(vals): plt.text(i, v + 0.02, f"{v:.2f}", ha='center')
    plt.title("Evaluation metrics (positive=proxy)"); plt.tight_layout()
    plt.savefig(os.path.join(outdir, "metrics_bar.png"), dpi=150); plt.close()

def plot_per_scenario_stacked(df: pd.DataFrame, y_true: np.ndarray, y_pred: np.ndarray, fname_col: str, outdir: str):
    scenarios = df[fname_col].astype(str).apply(infer_mode_from_name)
    cats = ["direct", "proxy", "gsticky", "groundrobin", "unknown"]
    counts = {c: {"TN":0, "FP":0, "FN":0, "TP":0} for c in cats}
    for s, yt, yp in zip(scenarios, y_true, y_pred):
        if yt == 0 and yp == 0: counts[s]["TN"] += 1
        elif yt == 0 and yp == 1: counts[s]["FP"] += 1
        elif yt == 1 and yp == 0: counts[s]["FN"] += 1
        else: counts[s]["TP"] += 1
    plt.figure(figsize=(7.5, 4.5))
    ind = np.arange(len(cats)); width = 0.6; bottom = np.zeros(len(cats))
    labels = ["TN", "FP", "FN", "TP"]
    colors = ["#4c78a8", "#f58518", "#e45756", "#72b7b2"]
    for lab, col in zip(labels, colors):
        vals = [counts[c][lab] for c in cats]
        plt.bar(ind, vals, width, bottom=bottom, label=lab, color=col)
        bottom += np.array(vals)
    plt.xticks(ind, cats); plt.ylabel("count"); plt.title("Counts by scenario (stacked TN/FP/FN/TP)")
    plt.legend(); plt.tight_layout(); plt.savefig(os.path.join(outdir, "stacked_scenarios.png"), dpi=150); plt.close()

def pairwise_scatter(df_num: pd.DataFrame, y_true: np.ndarray, clusters: np.ndarray, outdir: str):
    color_map = {0: "tab:blue", 1: "tab:orange"}
    colors = [color_map.get(int(val), "gray") for val in y_true]
    marker_map = {0: "o", 1: "s"}  # cluster 0=circle, cluster 1=square
    markers = [marker_map.get(int(c), "o") for c in clusters]
    feats = list(df_num.columns); n = len(feats); size = 3
    fig, axes = plt.subplots(n, n, figsize=(size*n, size*n))
    for i in range(n):
        for j in range(n):
            ax = axes[i, j]
            if i == j:
                ax.hist(df_num.iloc[:, i].values, bins=20)
            else:
                for m in np.unique(markers):
                    idx = [k for k, mk in enumerate(markers) if mk == m]
                    ax.scatter(df_num.iloc[idx, j].values, df_num.iloc[idx, i].values,
                               c=[colors[k] for k in idx], marker=m, s=10, alpha=0.7)
            if i == n-1: ax.set_xlabel(feats[j])
            if j == 0: ax.set_ylabel(feats[i])
    plt.suptitle("Pairwise feature scatter (color=ground truth, shape=cluster)")
    plt.tight_layout(rect=[0, 0.03, 1, 0.98]); plt.savefig(os.path.join(outdir, "pairwise_scatter.png"), dpi=150); plt.close()

def main(input_csv: str, outdir: str = "plots"):
    ensure_dir(outdir)
    df = pd.read_csv(input_csv)
    fname_col, cluster_col = infer_columns(df)

    # choose typical three; fallback to any numeric if missing
    preferred = ["volume_ratio", "common_ip_1", "average_rtt"]
    feats = [f for f in preferred if f in df.columns]
    if len(feats) < 2:
        feats = [c for c in df.select_dtypes(include=[np.number]).columns if c != cluster_col][:3]
    df_num = df[feats].copy()

    names = df[fname_col].astype(str)
    y_true = ground_truth_from_names(names)           # 0=direct, 1=proxy
    clusters = df[cluster_col].values
    y_pred, proxy_cluster = map_clusters(y_true, clusters)

    precision, recall, f1, _ = precision_recall_fscore_support(y_true, y_pred, average="binary", pos_label=1, zero_division=0)
    acc = accuracy_score(y_true, y_pred)

    # Plots
    pca_scatter(df_num, y_true, clusters, outdir, annotate=None)
    per_feature_boxplots(df_num, clusters, y_true, feats, outdir)
    per_feature_histograms(df_num, y_true, feats, outdir)
    per_feature_cdfs(df_num, y_true, feats, outdir)
    plot_confusion(y_true, y_pred, outdir)
    plot_metrics_bar(precision, recall, f1, acc, outdir)
    plot_per_scenario_stacked(df, y_true, y_pred, fname_col, outdir)
    pairwise_scatter(df_num, y_true, clusters, outdir)

    with open(os.path.join(outdir, "summary.txt"), "w") as f:
        f.write(f"Input: {os.path.abspath(input_csv)}\n")
        f.write(f"Features: {', '.join(feats)}\n")
        f.write(f"Proxy cluster ID: {proxy_cluster}\n")
        f.write(f"Accuracy={acc:.4f}, Precision={precision:.4f}, Recall={recall:.4f}, F1={f1:.4f}\n")
        f.write("Generated: pca_scatter, per-feature box/hist/cdf, confusion_matrix, metrics_bar, stacked_scenarios, pairwise_scatter\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate diagnostic plots for clustering results.")
    parser.add_argument("input_csv", help="Path to clustered results CSV (e.g., results.csv)")
    parser.add_argument("--outdir", default="plots", help="Directory to save plots (default: plots)")
    args = parser.parse_args()
    main(args.input_csv, args.outdir)