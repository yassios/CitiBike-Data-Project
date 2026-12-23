#!/usr/bin/env bash
# One-time Azure setup for the forecast API. Run in Azure Cloud Shell (Bash).
# Needs Owner on rg-citibike-demo only (no subscription-level rights).
# Creates: App Service plan F1 (free, Linux) + Web App for Containers, logs -> existing Log Analytics,
# a user-assigned managed identity trusted by GitHub Actions (OIDC, no password), and two alerts.
# Re-running is safe: existing resources are reused.
set -euo pipefail

SUBSCRIPTION=45e52b11-1d39-41d6-9c7e-e65595425f1e
RG=rg-citibike-demo
LOCATION=spaincentral                       # only region allowed by the RG policy
LAW=mlwcitibikedem2580957202                # existing Log Analytics workspace
APPI=mlwcitibikedem5384664479               # existing Application Insights (workspace-based)
PLAN=asp-citibike
SKU=${SKU:-F1}                              # F1 = free; use SKU=B1 if F1 is refused
APP=app-citibike-forecast-45e52b            # globally unique -> https://$APP.azurewebsites.net
IDENTITY=id-citibike-github
GITHUB_REPO=yassios/CitiBike-Data-Project
GITHUB_ENVIRONMENT=production               # must match "environment:" in the workflow

az account set --subscription $SUBSCRIPTION

echo "== App Service plan ($SKU, Linux) and Web App (placeholder image, replaced by the first CD run)"
az appservice plan show -g $RG -n $PLAN -o none 2>/dev/null || \
  az appservice plan create -g $RG -n $PLAN -l $LOCATION --is-linux --sku $SKU -o none
az webapp show -g $RG -n $APP -o none 2>/dev/null || \
  az webapp create -g $RG -p $PLAN -n $APP \
    --container-image-name mcr.microsoft.com/azuredocs/aci-helloworld:latest -o none
APPI_CS=$(az resource show -g $RG -n $APPI --resource-type microsoft.insights/components --query properties.ConnectionString -o tsv)
az webapp config appsettings set -g $RG -n $APP -o none --settings \
  WEBSITES_PORT=8000 WEBSITES_ENABLE_APP_SERVICE_STORAGE=false \
  APPLICATIONINSIGHTS_CONNECTION_STRING="$APPI_CS"
az webapp update -g $RG -n $APP --https-only true -o none
az webapp config set -g $RG -n $APP --min-tls-version 1.2 --ftps-state Disabled \
  --generic-configurations '{"healthCheckPath": "/health"}' -o none
az webapp log config -g $RG -n $APP --docker-container-logging filesystem -o none
APP_ID=$(az webapp show -g $RG -n $APP --query id -o tsv)

echo "== Platform logs -> Log Analytics (HTTP + console)"
LAW_RID=$(az monitor log-analytics workspace show -g $RG -n $LAW --query id -o tsv)
az monitor diagnostic-settings show --resource "$APP_ID" -n to-log-analytics -o none 2>/dev/null || \
  az monitor diagnostic-settings create --resource "$APP_ID" -n to-log-analytics --workspace "$LAW_RID" -o none \
    --logs '[{"category":"AppServiceHTTPLogs","enabled":true},{"category":"AppServiceConsoleLogs","enabled":true},{"category":"AppServicePlatformLogs","enabled":true}]' \
  || echo "WARNING: diagnostic settings refused for this tier; Application Insights still collects requests and logs."

echo "== Identity for GitHub Actions (OIDC federated credential)"
az identity show -g $RG -n $IDENTITY -o none 2>/dev/null || az identity create -g $RG -n $IDENTITY -l $LOCATION -o none
CLIENT_ID=$(az identity show -g $RG -n $IDENTITY --query clientId -o tsv)
PRINCIPAL_ID=$(az identity show -g $RG -n $IDENTITY --query principalId -o tsv)
az identity federated-credential show -g $RG --identity-name $IDENTITY -n github-production -o none 2>/dev/null || \
  az identity federated-credential create -g $RG --identity-name $IDENTITY -n github-production \
    --issuer https://token.actions.githubusercontent.com \
    --subject "repo:${GITHUB_REPO}:environment:${GITHUB_ENVIRONMENT}" \
    --audiences api://AzureADTokenExchange -o none
# GitHub now sends a subject with immutable owner/repo IDs; trust that form too (seen in the token error).
GITHUB_SUBJECT_IDS="repo:yassios@206066356/CitiBike-Data-Project@1466699031:environment:${GITHUB_ENVIRONMENT}"
az identity federated-credential show -g $RG --identity-name $IDENTITY -n github-production-immutable -o none 2>/dev/null ||   az identity federated-credential create -g $RG --identity-name $IDENTITY -n github-production-immutable     --issuer https://token.actions.githubusercontent.com --subject "$GITHUB_SUBJECT_IDS"     --audiences api://AzureADTokenExchange -o none

echo "== Least privilege: Website Contributor on the Web App only, Reader on the RG"
RG_ID=$(az group show -n $RG --query id -o tsv)
sleep 20   # let the new identity replicate before assigning roles
az role assignment create --assignee-object-id $PRINCIPAL_ID --assignee-principal-type ServicePrincipal \
  --role "Website Contributor" --scope "$APP_ID" -o none 2>/dev/null || echo "(role already assigned)"
az role assignment create --assignee-object-id $PRINCIPAL_ID --assignee-principal-type ServicePrincipal \
  --role Reader --scope "$RG_ID" -o none 2>/dev/null || echo "(role already assigned)"

echo "== Alerts (log search on Application Insights)"
APPI_ID=$(az resource show -g $RG -n $APPI --resource-type microsoft.insights/components --query id -o tsv)
az extension add --name scheduled-query --upgrade --only-show-errors
az monitor scheduled-query show -g $RG -n alert-citibike-api-5xx -o none 2>/dev/null || \
  az monitor scheduled-query create -g $RG -n alert-citibike-api-5xx --scopes "$APPI_ID" -l $LOCATION \
    --description "API forecast : erreurs serveur" --severity 2 \
    --condition "count 'Errors' > 0" \
    --condition-query Errors="requests | where toint(resultCode) >= 500" \
    --evaluation-frequency 15m --window-size 15m -o none
az monitor scheduled-query show -g $RG -n alert-citibike-model-worse-than-baseline -o none 2>/dev/null || \
  az monitor scheduled-query create -g $RG -n alert-citibike-model-worse-than-baseline --scopes "$APPI_ID" -l $LOCATION \
    --description "Modele : MAE superieure a la reference J-7 sur les jours servis" --severity 3 \
    --condition "count 'Worse' > 0" \
    --condition-query Worse="traces | where message == 'prediction' and isnotempty(customDimensions.actual) | summarize m = avg(todouble(customDimensions.abs_error)), b = avg(todouble(customDimensions.baseline_abs_error)) | where m > b" \
    --evaluation-frequency 15m --window-size 1d -o none

echo
echo "Add these as GitHub secrets (Settings > Secrets and variables > Actions):"
echo "  AZURE_CLIENT_ID=$CLIENT_ID"
echo "  AZURE_TENANT_ID=$(az account show --query tenantId -o tsv)"
echo "  AZURE_SUBSCRIPTION_ID=$SUBSCRIPTION"
echo "API URL: https://$APP.azurewebsites.net"
