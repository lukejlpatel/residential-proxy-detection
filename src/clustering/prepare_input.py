import argparse
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "packet_analysis" / "data"
MODES = [mode + suffix for mode in ("direct", "proxy", "gsticky", "groundrobin")
         for suffix in ("", "-tc")]


def main():
    parser = argparse.ArgumentParser(description="Combine extracted feature tables by exact mode.")
    parser.add_argument("modes", nargs="+", choices=MODES)
    parser.add_argument("--data-dir", type=Path, default=DATA)
    parser.add_argument("--output", default="aggregated.csv")
    args = parser.parse_args()
    frames = []
    for mode in dict.fromkeys(args.modes):
        files = sorted(args.data_dir.glob(f"stats-*-{mode}.csv"))
        if not files:
            parser.error(f"No stats files for {mode} in {args.data_dir}")
        frame = pd.concat([pd.read_csv(path) for path in files], ignore_index=True)
        if frame.empty or not frame["filename"].str.endswith(f"-{mode}.pcap", na=False).all():
            parser.error(f"Missing or inconsistent capture names for {mode}")
        print(f"{mode}: {len(frame)} rows")
        frames.append(frame)
    pd.concat(frames, ignore_index=True).to_csv(args.output, index=False)


if __name__ == "__main__":
    main()
