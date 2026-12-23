"""Train, select on validation, evaluate once on test, apply the quality gate, save the model.

Usage:
    python -m src.forecast.train [--daily PATH] [--out artifacts] [--no-gate]

Outputs in --out: model.joblib, metrics.json, predictions_citibike.csv.
Exit code 1 if the selected model does not beat the D-7 baseline on the test window.
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd

from .data import DEFAULT_DAILY, load_daily
from .model import FEATURES, dataset, make_models, scores, split


def run(daily):
    data = dataset(daily)
    train, val, test = split(data)
    models = make_models()

    validation = {"baseline_j-7": scores(val.y, val.lag_7)}
    for name, model in models.items():
        model.fit(train[FEATURES], train.y)
        validation[name] = scores(val.y, model.predict(val[FEATURES]))

    best = min(models, key=lambda n: validation[n]["mae"])
    past = pd.concat([train, val])
    model = models[best].fit(past[FEATURES], past.y)
    pred = pd.Series(model.predict(test[FEATURES]), index=test.index)
    test_scores = {"baseline_j-7": scores(test.y, test.lag_7), best: scores(test.y, pred)}

    predictions = pd.DataFrame({
        "date": test.index.date, "reel": test.y.values, "prediction": pred.values.round(),
        "baseline": test.lag_7.values, "modele": best,
    })

    # Production model: refit on all available rows (as in the notebook's inference cell).
    final_model = make_models()[best].fit(data[FEATURES], data.y)
    metrics = {
        "model": best,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data_first_day": str(daily.first_valid_index().date()),
        "data_last_day": str(daily.last_valid_index().date()),
        "rows": {"train": len(train), "validation": len(val), "test": len(test)},
        "validation": validation,
        "test": test_scores,
        "beats_baseline_on_test": test_scores[best]["mae"] < test_scores["baseline_j-7"]["mae"],
    }
    return final_model, metrics, predictions


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daily", default=str(DEFAULT_DAILY))
    parser.add_argument("--out", default="artifacts")
    parser.add_argument("--no-gate", action="store_true", help="save even if the gate fails")
    args = parser.parse_args(argv)

    daily = load_daily(args.daily)
    model, metrics, predictions = run(daily)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "metrics": metrics}, out / "model.joblib")
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    predictions.to_csv(out / "predictions_citibike.csv", index=False)
    print(json.dumps({k: metrics[k] for k in ("model", "validation", "test")}, indent=2))

    if not metrics["beats_baseline_on_test"]:
        print("QUALITY GATE FAILED: le modèle ne bat pas la référence J-7 sur le test.")
        return 0 if args.no_gate else 1
    print("QUALITY GATE OK: le modèle bat la référence J-7 sur le test.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
