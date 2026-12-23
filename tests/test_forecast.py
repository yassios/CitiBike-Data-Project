import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.forecast import train
from src.forecast.data import load_daily
from src.forecast.model import FEATURES, dataset, feature_row, features, split
from src.forecast.predict import Forecaster


def synthetic_daily(days=330, seed=0):
    index = pd.date_range("2026-01-01", periods=days, freq="D")
    rng = np.random.default_rng(seed)
    weekly = np.where(index.dayofweek >= 5, 0.7, 1.0)
    season = 1 + 0.4 * np.sin(2 * np.pi * (index.dayofyear - 100) / 365.25)
    values = 120_000 * weekly * season + rng.normal(0, 4_000, days)
    return pd.Series(values, index=index, name="trips")


class FeatureTests(unittest.TestCase):
    def test_features_use_only_the_past(self):
        series = synthetic_daily()
        day = series.index[200]
        before = features(series).loc[day]
        altered = series.copy()
        altered[altered.index >= day] = 0.0  # change today and the future
        after = features(altered).loc[day]
        pd.testing.assert_series_equal(before, after)

    def test_feature_row_needs_recent_history(self):
        series = synthetic_daily()
        series.iloc[-1] = np.nan  # D-1 missing, so lag_1 is unknown
        with self.assertRaises(ValueError):
            feature_row(series, series.index[-1] + pd.Timedelta(days=1))

    def test_split_is_chronological(self):
        tr, va, te = split(dataset(synthetic_daily()))
        self.assertEqual((len(va), len(te)), (60, 60))
        self.assertLess(tr.index.max(), va.index.min())
        self.assertLess(va.index.max(), te.index.min())


class TrainPredictTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.daily_path = self.tmp / "daily.csv"
        synthetic_daily().rename_axis("date").to_csv(self.daily_path)

    def test_train_saves_artifacts_and_predicts_next_day(self):
        out = self.tmp / "artifacts"
        code = train.main(["--daily", str(self.daily_path), "--out", str(out), "--no-gate"])
        self.assertEqual(code, 0)
        for name in ("model.joblib", "metrics.json", "predictions_citibike.csv"):
            self.assertTrue((out / name).exists(), name)

        forecaster = Forecaster(out / "model.joblib", self.daily_path)
        next_day = forecaster.last_day + pd.Timedelta(days=1)
        result = forecaster.predict(next_day)
        self.assertEqual(result["date"], str(next_day.date()))
        self.assertIsNone(result["actual"])
        self.assertGreater(result["prediction"], 0)
        with self.assertRaises(ValueError):
            forecaster.predict(next_day + pd.Timedelta(days=1))

    def test_load_daily_keeps_missing_days_as_nan(self):
        frame = pd.read_csv(self.daily_path).drop(index=[10])
        frame.to_csv(self.daily_path, index=False)
        daily = load_daily(self.daily_path)
        self.assertEqual(int(daily.isna().sum()), 1)
        self.assertEqual(list(FEATURES)[:3], ["lag_1", "lag_7", "lag_14"])


if __name__ == "__main__":
    unittest.main()
