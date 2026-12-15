"""Recompute both combined evaluations and check them against the reference tables."""
from pathlib import Path

import pandas as pd

from cluster import main as cluster
from evaluate import evaluate

ROOT = Path(__file__).resolve().parents[2]


def verify(condition, subset):
    output = ROOT / "reproduced" / condition
    output.mkdir(parents=True, exist_ok=True)
    reference = ROOT / "results" / condition
    print(f"\n{condition} ({len(subset)} observations)")
    subset.to_csv(output / "features.csv", index=False)
    cluster(output / "features.csv", output / "results.csv")
    evaluate(output / "results.csv", output / "evaluation.csv")

    for name in ("results.csv", "evaluation.csv"):
        actual = pd.read_csv(output / name)
        expected = pd.read_csv(reference / name)
        if name == "results.csv":
            actual = actual.set_index("filename", verify_integrity=True).sort_index()
            expected = expected.set_index("filename", verify_integrity=True).sort_index()
        pd.testing.assert_frame_equal(actual, expected, rtol=1e-10, atol=1e-12)


def main():
    data = pd.read_csv(ROOT / "data" / "aggregated.csv")
    controlled = data["filename"].str.endswith("-tc.pcap")
    verify("baseline", data[~controlled])
    verify("traffic_control", data[controlled])
    print("Both runs match the reference features, cluster labels and metrics.")


if __name__ == "__main__":
    main()
