import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.etl import build_tidy_df


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", required=True)
    parser.add_argument(
        "--output",
        default=Path(__file__).resolve().parents[1] / "backend/data/series.csv",
    )
    args = parser.parse_args()

    paths = sorted(Path(args.input_dir).glob("AVAILABILITY-data*.csv"))
    if not paths:
        parser.error(f"no AVAILABILITY-data*.csv files found in {args.input_dir}")
    df = build_tidy_df(paths)

    out = df.copy()
    out["timestamp"] = [ts.isoformat() for ts in df["timestamp"]]
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(output, index=False)

    print(
        f"{len(df)} points, {df['timestamp'].iloc[0].isoformat()} -> "
        f"{df['timestamp'].iloc[-1].isoformat()}"
    )


if __name__ == "__main__":
    main()
