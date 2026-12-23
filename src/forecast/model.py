"""Features, models and metrics, identical to the notebook. Features only use the past."""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

TEST_DAYS, VAL_DAYS = 60, 60


def features(series):
    X = pd.DataFrame(index=series.index)
    for lag in (1, 7, 14):
        X[f"lag_{lag}"] = series.shift(lag)
    X["mean_7"] = series.shift(1).rolling(7, min_periods=5).mean()
    X["mean_28"] = series.shift(1).rolling(28, min_periods=20).mean()
    for d in range(7):
        X[f"dow_{d}"] = (X.index.dayofweek == d).astype(int)
    angle = 2 * np.pi * X.index.dayofyear / 365.25
    X["sin_year"], X["cos_year"] = np.sin(angle), np.cos(angle)
    return X


FEATURES = list(features(pd.Series(dtype=float, index=pd.DatetimeIndex([]))).columns)


def make_models():
    return {
        "ridge": make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        "random_forest": RandomForestRegressor(n_estimators=300, min_samples_leaf=3, random_state=42),
    }


def scores(y, p):
    return {"mae": float(mean_absolute_error(y, p)), "rmse": float(mean_squared_error(y, p) ** 0.5)}


def dataset(daily):
    return features(daily).assign(y=daily).dropna()


def split(data, val_days=VAL_DAYS, test_days=TEST_DAYS):
    train = data.iloc[:-(val_days + test_days)]
    val = data.iloc[-(val_days + test_days):-test_days]
    test = data.iloc[-test_days:]
    return train, val, test


def feature_row(series, day):
    """Feature row for `day`, using only observations strictly before it."""
    day = pd.Timestamp(day)
    past = series[series.index < day]
    extended = past.reindex(pd.date_range(past.index[0], day, freq="D"))
    row = features(extended).loc[[day], FEATURES]
    if row.isna().any().any():
        raise ValueError(f"Historique récent incomplet pour {day.date()}")
    return row
