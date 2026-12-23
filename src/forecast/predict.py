"""Predict the number of trips for a given day from the saved model and the daily history.

Usage:
    python -m src.forecast.predict --date 2026-12-01 [--model artifacts/model.joblib]
"""
import argparse

import joblib
import pandas as pd

from .data import DEFAULT_DAILY, load_daily
from .model import feature_row


class Forecaster:
    def __init__(self, model_path, daily_path=DEFAULT_DAILY):
        bundle = joblib.load(model_path)
        self.model = bundle["model"]
        self.metrics = bundle["metrics"]
        self.daily = load_daily(daily_path)

    @property
    def last_day(self):
        return self.daily.last_valid_index()

    def predict(self, day):
        day = pd.Timestamp(day)
        if day > self.last_day + pd.Timedelta(days=1):
            raise ValueError(f"Date trop lointaine : au plus tard {(self.last_day + pd.Timedelta(days=1)).date()}")
        row = feature_row(self.daily, day)
        actual = self.daily.get(day)
        return {
            "date": str(day.date()),
            "prediction": int(round(float(self.model.predict(row)[0]))),
            "baseline_j-7": int(row["lag_7"].iloc[0]),
            "actual": None if actual is None or pd.isna(actual) else int(actual),
            "model": self.metrics["model"],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", required=True)
    parser.add_argument("--model", default="artifacts/model.joblib")
    parser.add_argument("--daily", default=str(DEFAULT_DAILY))
    args = parser.parse_args()
    print(Forecaster(args.model, args.daily).predict(args.date))


if __name__ == "__main__":
    main()
