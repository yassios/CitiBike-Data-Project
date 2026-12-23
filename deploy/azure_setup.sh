#!/usr/bin/env bash
# One-time Azure setup for the forecast API. Run in Azure Cloud Shell (Bash), in rg-citibike-demo.
# Creates: Container Apps environment (logs -> existing Log Analytics), Container App (scale to zero),
# a user-assigned managed identity trusted by GitHub Actions (OIDC, no password), and two alerts.
# Re-running is safe: existing resources are reused.
set -euo pipefail

RG=rg-citibike-demo
LOCATION=spaincentral                       # only region allowed by the RG policy
LAW=mlwcitibikedem2580957202                # existing Log Analytics workspace
APPI=mlwcitibikedem5384664479               # existing Application Insights (workspace-based)
ENV_NAME=cae-citibike
APP=ca-citibike-api
IDENTITY=id-citibike-github
GITHUB_REPO=yassios/CitiBike-Data-Project
GITHUB_ENVIRONMENT=production               # must match "environment:" in the workflow

az extension add --name containerapp --upgrade --only-show-errors
az provider register --namespace Microsoft.App --wait
az provider register --namespace Microsoft.OperationalInsights --wait

echo "== Container Apps environment"
LAW_ID=$(az monitor log-analytics workspace show -g $RG -n $LAW --query customerId -o tsv)
LAW_KEY=$(az monitor log-analytics workspace get-shared-keys -g $RG -n $LAW --query primarySharedKey -o tsv)
az containerapp env show -g $RG -n $ENV_NAME -o none 2>/dev/null || \
  az containerapp env create -g $RG -n $ENV_NAME -l $LOCATION \
    --logs-workspace-id "$LAW_ID" --logs-workspace-key "$LAW_KEY" -o none

echo "== Container App (placeholder image, replaced by the first CD run)"
APPI_CS=$(az resource show -g $RG -n $APPI --resource-type microsoft.insights/components --query properties.ConnectionString -o tsv)
if ! az containerapp show -g $RG -n $APP -o none 2>/dev/null; then
  az containerapp create -g $RG -n $APP --environment $ENV_NAME \
    --image mcr.microsoft.com/k8se/quickstart:latest --target-port 80 --ingress external \
    --min-replicas 0 --max-replicas 1 --cpu 0.5 --memory 1.0Gi \
    --secrets appinsights-cs="$APPI_CS" \
    --env-vars APPLICATIONINSIGHTS_CONNECTION_STRING=secretref:appinsights-cs -o none
fi
APP_ID=$(az containerapp show -g $RG -n $APP --query id -o tsv)

echo "== Identity for GitHub Actions (OIDC federated credential)"
az identity show -g $RG -n $IDENTITY -o none 2>/dev/null || az identity create -g $RG -n $IDENTITY -l $LOCATION -o none
CLIENT_ID=$(az identity show -g $RG -n $IDENTITY --query clientId -o tsv)
PRINCIPAL_ID=$(az identity show -g $RG -n $IDENTITY --query principalId -o tsv)
az identity federated-credential show -g $RG --identity-name $IDENTITY -n github-production -o none 2>/dev/null || \
  az identity federated-credential create -g $RG --identity-name $IDENTITY -n github-production \
    --issuer https://token.actions.githubusercontent.com \
    --subject "repo:${GITHUB_REPO}:environment:${GITHUB_ENVIRONMENT}" \
    --audiences api://AzureADTokenExchange -o none

echo "== Least privilege: Contributor on the Container App only, Reader on the RG"
RG_ID=$(az group show -n $RG --query id -o tsv)
az role assignment create --assignee-object-id $PRINCIPAL_ID --assignee-principal-type ServicePrincipal \
  --role Contributor --scope "$APP_ID" -o none 2>/dev/null || true
az role assignment create --assignee-object-id $PRINCIPAL_ID --assignee-principal-type ServicePrincipal \
  --role Reader --scope "$RG_ID" -o none 2>/dev/null || true

echo "== Alerts (log search, evaluated every 15 min on Application Insights)"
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
    --description "Modèle : MAE supérieure à la référence J-7 sur les jours servis" --severity 3 \
    --condition "count 'Worse' > 0" \
    --condition-query Worse="traces | where message == 'prediction' and isnotempty(customDimensions.actual) | summarize m = avg(todouble(customDimensions.abs_error)), b = avg(todouble(customDimensions.baseline_abs_error)) | where m > b" \
    --evaluation-frequency 15m --window-size 1d -o none

echo
echo "Add these as GitHub secrets (Settings > Secrets and variables > Actions):"
echo "  AZURE_CLIENT_ID=$CLIENT_ID"
echo "  AZURE_TENANT_ID=$(az account show --query tenantId -o tsv)"
echo "  AZURE_SUBSCRIPTION_ID=$(az account show --query id -o tsv)"
echo "API URL: https://$(az containerapp show -g $RG -n $APP --query properties.configuration.ingress.fqdn -o tsv)"
