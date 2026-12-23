# MLOps : déploiement, CI/CD et monitoring de la prévision

Owner : Amina El Korty. Fabric n'est pas utilisé pour cette partie. Tout est dans `rg-citibike-demo` (Spain Central, Azure for Students).

## Architecture

```
GitHub (push sur main)
  └─ GitHub Actions  forecast-ci-cd
       1. tests unitaires (pas de fuite du futur, API)
       2. entraînement + quality gate : le modèle doit battre la référence J-7 sur le test
       3. vérification que l'image Docker se construit, puis paquet zip (code de l'API + modèle entraîné)
       4. login Azure par OIDC (identité managée id-citibike-github, aucun mot de passe stocké)
       5. az webapp deploy (Azure installe les dépendances) puis smoke test /health et /predict
Azure App Service (Linux, plan F1 gratuit)  app-citibike-forecast-45e52b.azurewebsites.net
  ├─ page d'inférence  /   + API  /predict?date=  /health  /model  /docs
  └─ OpenTelemetry -> Application Insights mlwcitibikedem5384664479 -> Log Analytics mlwcitibikedem2580957202
       ├─ requêtes, latence, erreurs (AppRequests)
       ├─ chaque prédiction (AppTraces, message "prediction")
       └─ alertes : erreurs 5xx, modèle pire que J-7
```

## Code

| Fichier | Rôle |
|---|---|
| `src/forecast/data.py` | Construit `src/forecast/data/daily_trips.csv` (un total par jour) depuis les archives publiques, même logique que le notebook |
| `src/forecast/model.py` | Variables (uniquement le passé), modèles, métriques, découpage chronologique |
| `src/forecast/train.py` | Choix sur la validation, test unique, quality gate, sauvegarde `artifacts/model.joblib` + `metrics.json` |
| `src/forecast/predict.py` | Prédiction pour une date à partir du modèle sauvegardé |
| `src/api/main.py` | API FastAPI + page web + télémétrie Azure Monitor |
| `tests/test_forecast.py`, `tests/test_api.py` | Tests unitaires sur données synthétiques (sans réseau) |
| `Dockerfile` | Image de l'API, modèle inclus |
| `.github/workflows/forecast-ci-cd.yml` | Pipeline CI/CD |
| `deploy/azure_setup.sh` | Mise en place Azure (droits Owner sur le RG suffisants), à lancer une fois dans Cloud Shell |
| `queries/monitoring/*.kql` | Requêtes de supervision (Logs d'Application Insights) |

## Commandes locales

```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements-forecast.txt   # Windows
python -m src.forecast.data --first 2026-01 --last 2026-11   # long : télécharge ~11 archives
python -m unittest -v tests.test_forecast tests.test_api
python -m src.forecast.train --out artifacts                  # code retour 1 si le quality gate échoue
uvicorn src.api.main:app --port 8000                          # http://localhost:8000
```

## Mise en place Azure (une seule fois)

1. Portail Azure > Cloud Shell (Bash). Envoyer `deploy/azure_setup.sh` puis `bash azure_setup.sh`.
2. Copier les trois valeurs affichées dans GitHub > Settings > Secrets and variables > Actions :
   `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`.
3. GitHub > Settings > Environments : l'environnement `production` est créé au premier run. On peut y exiger une approbation manuelle avant déploiement.
4. Le premier déploiement remplace l'image provisoire par le runtime Python 3.10 (code + modèle). Aucun registre d'images n'est utilisé : la publication sur GHCR est refusée (`denied`) pour un collaborateur du repo personnel `yassios`, dont les réglages Actions ne sont accessibles qu'au propriétaire.

**Pourquoi App Service et pas Container Apps.** Container Apps a été le premier choix (mise à zéro automatique), mais le fournisseur `Microsoft.App` n'est pas enregistré sur l'abonnement et l'équipe n'a les droits Owner que sur le resource group. App Service (`Microsoft.Web`) est déjà enregistré et son plan F1 est gratuit.

## Démarrer et arrêter pour la démo

- Démarrer : portail > `app-citibike-forecast-45e52b` > **Start** (ou `az webapp start -g rg-citibike-demo -n app-citibike-forecast-45e52b`). Arrêter : **Stop** / `az webapp stop ...`.
- Le plan F1 met l'application en veille sans trafic : le premier appel peut prendre 30 à 60 s. Ouvrir la page une minute avant la démo. Quota F1 : 60 minutes de CPU par jour.
- Les dépendances Python sont installées par la CI et envoyées dans le zip (`.deps`, `PYTHONPATH`) : une installation sur App Service épuise le quota F1 de 60 minutes de CPU par jour (état `QuotaExceeded`, constaté le 2026-12-23). Le quota se recharge chaque jour.
- Arrêter le compute Azure ML `ci-citibike-ml` après chaque session (portail Azure ML > Compute > Stop).
- Après la soutenance : supprimer `rg-citibike-demo` (voir README, section sécurité).

## Déroulé de la démo (environ 2 minutes)

Préparation, 5 minutes avant : ouvrir la page de l'API (réveil de l'application), l'onglet GitHub Actions sur le dernier run vert, et le portail Azure sur Application Insights > Logs avec la requête `queries/monitoring/02_predictions_log.kql` déjà collée.

1. **Déploiement (20 s).** Schéma de l'architecture ci-dessus : GitHub Actions -> App Service, Application Insights, Log Analytics, tout dans `rg-citibike-demo`. Pourquoi App Service F1 : gratuit, et `Microsoft.App` non enregistré sur l'abonnement.
2. **CI/CD (40 s).** Le dernier run : tests (pas de fuite du futur, API), entraînement, quality gate avec le tableau des MAE dans le résumé du run, déploiement, smoke test. Points à dire : connexion à Azure par OIDC sans mot de passe stocké, identité limitée à la Web App (Website Contributor) et en lecture sur le RG, déploiement seulement depuis `main`.
3. **Inférence (30 s).** Page `https://app-citibike-forecast-45e52b.azurewebsites.net` : prédire le 2026-12-01 (114 234 trajets), puis un jour passé pour afficher le réel. Montrer `/health` (version = commit déployé) et `/model` (métriques de test).
4. **Monitoring (30 s).** Application Insights : requêtes, latence, erreurs (requête 01), journal des prédictions (02), MAE du modèle contre J-7 (03). Les deux alertes : erreurs 5xx et modèle moins bon que J-7.

Phrase honnête à garder : le modèle bat J-7 sur le test (MAE 24 471 contre 30 271), mais pas sur la validation. Le gain n'est donc pas confirmé, et c'est précisément ce que le monitoring permet de suivre dans le temps.

## Limites connues

- Les données s'arrêtent au 2026-11-30 : l'API prédit au plus tard le 2026-12-01. Il n'y a pas encore de mise à jour automatique des données.
- Le modèle de production est réentraîné sur toutes les lignes. Une prédiction pour une date passée utilise donc un modèle qui a vu ce jour : elle sert à la démonstration, pas à mesurer la performance. La performance honnête est celle du test (`/model`).
- L'alerte « modèle pire que J-7 » ne porte que sur les dates servies dont la valeur réelle est connue.
- Le quality gate est évalué sur la fenêtre de test. Sur la validation, la référence J-7 reste meilleure : le gain n'est pas confirmé.
