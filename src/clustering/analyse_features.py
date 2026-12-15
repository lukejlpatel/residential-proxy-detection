#!/usr/bin/env python3
"""
summarize_aggregated.py

Reads an aggregated CSV (e.g., aggregated.csv) that contains per-pcap features
and computes summary statistics per experiment type inferred from the filename.

Types detected (by substring match in the 'filename' column):
  - direct, proxy, gsticky, groundrobin
  - direct-tc, proxy-tc, gsticky-tc, groundrobin-tc
Anything that doesn't match goes to 'other'.

Outputs:
  - summary_stats_long.csv : long-format stats per (exp_type, feature)
  - summary_stats_wide.csv : wide-format (one row per exp_type) with mean/std/median/etc. columns
  - group_counts.csv       : counts per exp_type
"""

import argparse
import os
import pandas as pd
import numpy as np

TYPES = [
    "direct-tc", "proxy-tc", "gsticky-tc", "groundrobin-tc",
    "direct", "proxy", "gsticky", "groundrobin"
]

def infer_type(filename: str) -> str:
    fn = str(filename).lower()
    for t in TYPES:
        if t in fn:
            return t
    return "other"

def iqr(series: pd.Series) -> float:
    q75 = series.quantile(0.75)
    q25 = series.quantile(0.25)
    return float(q75 - q25)

def coefvar(series: pd.Series) -> float:
    m = series.mean()
    s = series.std(ddof=1)
    return float(s / m) if m not in (0, np.nan) and pd.notna(m) else np.nan

def main(input_csv: str, out_dir: str = "."):
    os.makedirs(out_dir, exist_ok=True)

    df = pd.read_csv(input_csv)

    if "filename" not in df.columns:
        raise ValueError("Input CSV must contain a 'filename' column.")

    # Identify numeric features to summarize
    num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if not num_cols:
        raise ValueError("No numeric columns found to summarize.")

    # Add experiment type column inferred from filename
    df["exp_type"] = df["filename"].apply(infer_type)

    # Basic group counts
    counts = df.groupby("exp_type", dropna=False)["filename"].count().rename("count").reset_index()
    counts.to_csv(os.path.join(out_dir, "group_counts.csv"), index=False)

    # Aggregations to compute per numeric feature
    agg_funcs = {
        "count": lambda s: s.count(),
        "mean":  lambda s: s.mean(),
        "std":   lambda s: s.std(ddof=1),
        "median":lambda s: s.median(),
        "min":   lambda s: s.min(),
        "max":   lambda s: s.max(),
        "q25":   lambda s: s.quantile(0.25),
        "q75":   lambda s: s.quantile(0.75),
        "iqr":   iqr,
        "mad":   lambda s: (s - s.mean()).abs().mean(),  # mean absolute deviation
        "cv":    coefvar,            # coefficient of variation = std/mean
    }

    # Build a long-format table: (exp_type, feature, metric, value)
    rows = []
    for exp_type, g in df.groupby("exp_type", dropna=False):
        for col in num_cols:
            s = g[col].dropna()
            if s.empty:
                stats = {k: np.nan for k in agg_funcs.keys()}
                stats["count"] = 0
            else:
                stats = {name: func(s) for name, func in agg_funcs.items()}
            row = {"exp_type": exp_type, "feature": col}
            row.update(stats)
            rows.append(row)

    long_df = pd.DataFrame(rows)
    long_df = long_df.sort_values(["exp_type", "feature"]).reset_index(drop=True)
    long_df.to_csv(os.path.join(out_dir, "summary_stats_long.csv"), index=False)

    # Wide-format: one row per exp_type with columns feature_metric (e.g., volume_ratio_mean)
    wide = long_df.pivot_table(
        index="exp_type",
        columns=["feature"],
        values=["count","mean","std","median","min","max","q25","q75","iqr","mad","cv"]
    )
    # Flatten MultiIndex columns to 'feature_metric'
    wide.columns = [f"{feat}_{metric}" for metric, feat in wide.columns]
    wide = wide.sort_index()
    wide.to_csv(os.path.join(out_dir, "summary_stats_wide.csv"))

    # Also compute overall correlations per exp_type (optional, helpful)
    corr_dir = os.path.join(out_dir, "correlations")
    os.makedirs(corr_dir, exist_ok=True)
    for exp_type, g in df.groupby("exp_type", dropna=False):
        g_num = g[num_cols]
        if g_num.shape[0] >= 3:
            corr = g_num.corr(numeric_only=True)
            corr.to_csv(os.path.join(corr_dir, f"corr_{exp_type}.csv"))

    print(f"Done. Wrote:\n  - {os.path.join(out_dir, 'group_counts.csv')}\n"
          f"  - {os.path.join(out_dir, 'summary_stats_long.csv')}\n"
          f"  - {os.path.join(out_dir, 'summary_stats_wide.csv')} (wide, per exp_type)\n"
          f"  - correlations per exp_type in {corr_dir}/corr_*.csv")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Compute per-type summary stats from aggregated.csv")
    p.add_argument("input_csv", help="Path to aggregated.csv")
    p.add_argument("--out-dir", default=".", help="Directory to write outputs (default: current)")
    args = p.parse_args()
    main(args.input_csv, args.out_dir)