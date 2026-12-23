"""Build the daily trip counts from the public monthly archives (same logic as the notebook).

Usage:
    python -m src.forecast.data --first 2026-01 --last 2026-11 --out src/forecast/data/daily_trips.csv
"""
import argparse
import os
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

BASE_URL = "https://s3.amazonaws.com/tripdata"
DEFAULT_DAILY = Path(__file__).resolve().parent / "data" / "daily_trips.csv"


def month_counts(month, base_url=BASE_URL):
    stem = month.strftime("%Y%m") + "-citibike-tripdata"
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "m.zip")
        last_error = None
        for suffix in (".zip", ".csv.zip"):
            try:
                urllib.request.urlretrieve(f"{base_url}/{stem}{suffix}", path)
                break
            except urllib.error.URLError as error:
                last_error = error
        else:
            print("ABSENT :", stem, last_error)
            return None
        parts = []
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if name.endswith(".csv") and "__MACOSX" not in name:
                    with z.open(name) as f:
                        parts.append(pd.read_csv(f, usecols=["ride_id", "started_at"], dtype=str))
    trips = pd.concat(parts).drop_duplicates("ride_id")
    days = pd.to_datetime(trips["started_at"].str[:10], format="%Y-%m-%d")
    print(stem, ":", len(trips), "trajets", flush=True)
    return days.value_counts()


def build_daily(first_month, last_month):
    months = pd.period_range(first_month, last_month, freq="M")
    results = {m: month_counts(m) for m in months}
    loaded = [m for m, c in results.items() if c is not None]
    counts = pd.concat([results[m] for m in loaded]).groupby(level=0).sum()
    calendar = pd.date_range(loaded[0].start_time, loaded[-1].end_time.normalize(), freq="D")
    daily = counts.reindex(calendar).astype(float)  # day without data = NaN, not zero
    daily[~daily.index.to_period("M").isin(loaded)] = np.nan
    daily.index.name = "date"
    return daily.rename("trips")


def load_daily(path=DEFAULT_DAILY):
    """Daily series indexed by a continuous calendar; missing days are NaN."""
    frame = pd.read_csv(path, parse_dates=["date"])
    series = frame.set_index("date")["trips"].astype(float)
    calendar = pd.date_range(series.index.min(), series.index.max(), freq="D")
    return series.reindex(calendar).rename("trips")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first", default="2026-01")
    parser.add_argument("--last", default="2026-11")
    parser.add_argument("--out", default=str(DEFAULT_DAILY))
    args = parser.parse_args()
    daily = build_daily(args.first, args.last)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    daily.to_csv(args.out)
    print("Saved", daily.count(), "days to", args.out)


if __name__ == "__main__":
    main()
