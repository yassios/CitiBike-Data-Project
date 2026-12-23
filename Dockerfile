# Inference API image. The model must be trained first (python -m src.forecast.train),
# so that artifacts/model.joblib exists in the build context.
FROM python:3.10-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements-forecast.txt .
RUN pip install --no-cache-dir -r requirements-forecast.txt

COPY src/forecast src/forecast
COPY src/api src/api
COPY artifacts/model.joblib artifacts/model.joblib

ARG APP_VERSION=local
ENV APP_VERSION=${APP_VERSION} MODEL_PATH=artifacts/model.joblib

RUN useradd --create-home appuser
USER appuser
EXPOSE 8000
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
