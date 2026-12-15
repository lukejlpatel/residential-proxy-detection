import argparse
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans

def main(input_csv: str, output_csv: str = "results.csv"):
    # Load data
    df = pd.read_csv(input_csv)
    non_numeric = df.select_dtypes(exclude=[np.number])
    X = df.select_dtypes(include=[np.number]).copy()
    X = X[["volume_ratio", "average_rtt"]]
    feature_names = X.columns.tolist()

    # Scale
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # KMeans clustering
    kmeans = KMeans(n_clusters=2, n_init=10, random_state=42)
    labels = kmeans.fit_predict(X_scaled)

    # Post-processing: ensure cluster 1 has higher average RTT
    out = pd.concat([non_numeric.reset_index(drop=True), pd.DataFrame(X, columns=feature_names)], axis=1)
    out["cluster"] = labels
    cluster_means = out.groupby("cluster")["average_rtt"].mean()
    # If cluster 1 does not have the higher average RTT, invert clusters
    if len(cluster_means) != 2:
        raise ValueError("Need at least two distinct feature pairs")
    if cluster_means[1] < cluster_means[0]:
        out["cluster"] = out["cluster"].apply(lambda x: 1 - x)
        out = out.sort_values(by="cluster").reset_index(drop=True)

    out.to_csv(output_csv, index=False)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Two-cluster KMeans on a CSV file.")
    parser.add_argument("input_csv", help="Path to input CSV file.")
    parser.add_argument("--output-csv", "--output", default="results.csv", help="Path to save CSV with cluster labels.")
    args = parser.parse_args()
    main(args.input_csv, args.output_csv)
