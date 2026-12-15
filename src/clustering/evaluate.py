import argparse
from pathlib import Path
import pandas as pd
from sklearn.metrics import precision_recall_fscore_support, accuracy_score, confusion_matrix


def infer_columns(df: pd.DataFrame):
    # Find filename-like column
    if "filename" in df.columns:
        fname_col = "filename"
    elif "source_file" in df.columns:
        fname_col = "source_file"
    else:
        raise ValueError("Could not find a filename/source column (expected 'filename' or 'source_file').")

    # Find cluster column
    if "cluster" not in df.columns:
        raise ValueError("Input CSV must contain a 'cluster' column produced by cluster.py")

    return fname_col, "cluster"


def build_labels(df: pd.DataFrame, fname_col: str):
    # Ground truth: direct = 0 (negative), proxy-like = 1 (positive)
    names = df[fname_col].astype(str).str.lower()
    y_true = names.str.contains("direct").astype(int)
    y_true = 1 - y_true  # invert so direct=0, proxy=1
    return y_true


def map_clusters_to_classes(y_true: pd.Series, clusters: pd.Series):
    # Decide which cluster corresponds to proxy-like (class 1)
    # Pick the cluster with higher mean(y_true) as proxy cluster
    proxy_cluster = (
        y_true.groupby(clusters).mean().idxmax()
    )
    y_pred = (clusters == proxy_cluster).astype(int)
    return y_pred, proxy_cluster


def evaluate(input_csv: str, output_csv="evaluation.csv"):
    df = pd.read_csv(input_csv)
    fname_col, cluster_col = infer_columns(df)

    y_true = build_labels(df, fname_col)
    clusters = df[cluster_col]
    y_pred, proxy_cluster = map_clusters_to_classes(y_true, clusters)

    # Metrics (positive class = proxy-like = 1)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average="binary", pos_label=1, zero_division=0
    )
    acc = accuracy_score(y_true, y_pred)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0,1]).ravel()

    # Report
    print("=== Evaluation (positive class = proxy-like) ===")
    print(f"Input: {Path(input_csv).resolve()}")
    print(f"Cluster labeled as proxy-like: {proxy_cluster}")
    print()
    print(f"Accuracy : {acc:.4f}")
    print(f"Precision: {precision:.4f}")
    print(f"Recall   : {recall:.4f}")
    print(f"F1-score : {f1:.4f}")
    print()
    print("Confusion matrix [rows=true, cols=pred]:")
    print(f"TN={tn}  FP={fp}")
    print(f"FN={fn}  TP={tp}")

    # Save metrics to CSV
    results_df = pd.DataFrame([{
        "proxy_cluster": proxy_cluster,
        "accuracy": acc,
        "precision": precision,
        "recall": recall,
        "f1_score": f1,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp
    }])
    results_df.to_csv(output_csv, index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate clustering results (maps 'direct' files to class 0, others to class 1).")
    parser.add_argument("input_csv", help="Path to clustered results CSV (output of cluster.py)")
    parser.add_argument("--output", default="evaluation.csv")
    args = parser.parse_args()
    evaluate(args.input_csv, args.output)
