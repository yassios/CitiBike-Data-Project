"""Inference API for the next-day Citi Bike trip forecast.

Run locally:
    uvicorn src.api.main:app --port 8000

Environment:
    MODEL_PATH  path to model.joblib (default artifacts/model.joblib)
    DAILY_PATH  path to daily_trips.csv (default src/forecast/data/daily_trips.csv)
    APPLICATIONINSIGHTS_CONNECTION_STRING  enables Azure Monitor (requests, errors, prediction logs)
    APP_VERSION  version shown by /health when no VERSION file is shipped (Docker image, local)
"""
import logging
import os
import time
from datetime import date, timedelta
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse

if os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING"):
    from azure.monitor.opentelemetry import configure_azure_monitor

    configure_azure_monitor(logger_name="citibike")

from src.forecast.data import DEFAULT_DAILY  # noqa: E402
from src.forecast.predict import Forecaster  # noqa: E402

logger = logging.getLogger("citibike.predictions")
logger.setLevel(logging.INFO)
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())

forecaster = Forecaster(os.getenv("MODEL_PATH", "artifacts/model.joblib"), os.getenv("DAILY_PATH", str(DEFAULT_DAILY)))
def read_version():
    """Version shipped inside the deployed package (VERSION file), else APP_VERSION, else local."""
    path = os.path.join(os.path.dirname(__file__), "..", "..", "VERSION")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    return os.getenv("APP_VERSION", "local")


VERSION = read_version()
app = FastAPI(title="Citi Bike daily forecast", version=VERSION)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "version": VERSION,
        "model": forecaster.metrics["model"],
        "trained_at": forecaster.metrics["trained_at"],
        "data_last_day": str(forecaster.last_day.date()),
    }


@app.get("/model")
def model_card():
    return forecaster.metrics


@app.get("/predict")
def predict(day: Optional[date] = Query(None, alias="date", description="YYYY-MM-DD, défaut : lendemain des dernières données")):
    target = day or forecaster.last_day.date() + timedelta(days=1)
    start = time.perf_counter()
    try:
        result = forecaster.predict(target)
    except (ValueError, KeyError, IndexError) as error:
        logger.warning("prediction_rejected", extra={"target_date": str(target), "reason": str(error)})
        raise HTTPException(status_code=422, detail=str(error))
    latency_ms = round((time.perf_counter() - start) * 1000, 1)
    extra = {
        "event": "prediction", "target_date": result["date"], "prediction": result["prediction"],
        "baseline": result["baseline_j-7"], "model": result["model"], "version": VERSION,
        "latency_ms": latency_ms,
    }
    if result["actual"] is not None:
        extra.update(actual=result["actual"],
                     abs_error=abs(result["prediction"] - result["actual"]),
                     baseline_abs_error=abs(result["baseline_j-7"] - result["actual"]))
    logger.info("prediction", extra=extra)
    return result


@app.get("/", response_class=HTMLResponse)
def home():
    next_day = forecaster.last_day.date() + timedelta(days=1)
    first = forecaster.daily.first_valid_index().date() + timedelta(days=28)
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Prévision Citi Bike</title>
<style>body{{font-family:system-ui,sans-serif;max-width:560px;margin:40px auto;padding:0 16px;color:#1b1f24}}
input,button{{font-size:16px;padding:8px}}button{{background:#0b6bcb;color:#fff;border:0;border-radius:6px;cursor:pointer}}
.card{{border:1px solid #d0d7de;border-radius:8px;padding:16px;margin-top:20px}}.big{{font-size:32px;font-weight:700}}
small{{color:#57606a}}</style></head><body>
<h1>Prévision des trajets Citi Bike</h1>
<p>Nombre total de trajets prévus pour un jour, avec les données jusqu'à la veille.
Modèle : <b>{forecaster.metrics['model']}</b>, version <code>{VERSION}</code>.</p>
<form id="f"><input type="date" id="d" value="{next_day}" min="{first}" max="{next_day}">
<button>Prédire</button></form><div id="out"></div>
<p><small>Dernier jour de données : {forecaster.last_day.date()}. API : <a href="/docs">/docs</a> · <a href="/health">/health</a> · <a href="/model">/model</a></small></p>
<script>
const fmt = n => n == null ? "inconnu" : n.toLocaleString("fr-FR");
document.getElementById("f").onsubmit = async e => {{
  e.preventDefault();
  const r = await fetch("/predict?date=" + document.getElementById("d").value);
  const j = await r.json();
  document.getElementById("out").innerHTML = r.ok
    ? `<div class="card"><div>${{j.date}}</div><div class="big">${{fmt(j.prediction)}} trajets</div>
       <div>Référence J-7 : ${{fmt(j["baseline_j-7"])}} · Réel : ${{fmt(j.actual)}}</div></div>`
    : `<div class="card">Erreur : ${{j.detail}}</div>`;
}};
</script></body></html>"""
