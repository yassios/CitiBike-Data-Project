import importlib
import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from src.forecast import train
from tests.test_forecast import synthetic_daily


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = Path(tempfile.mkdtemp())
        daily = tmp / "daily.csv"
        synthetic_daily().rename_axis("date").to_csv(daily)
        train.main(["--daily", str(daily), "--out", str(tmp), "--no-gate"])
        os.environ.update(MODEL_PATH=str(tmp / "model.joblib"), DAILY_PATH=str(daily), APP_VERSION="test")
        os.environ.pop("APPLICATIONINSIGHTS_CONNECTION_STRING", None)
        cls.client = TestClient(importlib.import_module("src.api.main").app)

    def test_health(self):
        body = self.client.get("/health").json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["version"], "test")

    def test_predict_next_day_by_default(self):
        response = self.client.get("/predict")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIsNone(body["actual"])
        self.assertGreater(body["prediction"], 0)

    def test_predict_past_day_returns_actual(self):
        body = self.client.get("/predict", params={"date": "2026-10-15"}).json()
        self.assertIsNotNone(body["actual"])

    def test_predict_too_far_is_rejected(self):
        self.assertEqual(self.client.get("/predict", params={"date": "2030-01-01"}).status_code, 422)

    def test_home_page(self):
        self.assertIn("Prévision", self.client.get("/").text)


if __name__ == "__main__":
    unittest.main()
