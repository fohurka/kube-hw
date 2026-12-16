#!/usr/bin/env bash
set -euo pipefail

RELEASE_NAME="webapp"
CHART_PATH="./helm/webapp"
NAMESPACE="cys05y"

if ! command -v helm >/dev/null 2>&1; then
  echo "Error: helm is not installed or not in PATH." >&2
  exit 1
fi

echo "Deploying Helm release '${RELEASE_NAME}' into namespace '${NAMESPACE}'..."
helm upgrade --install "${RELEASE_NAME}" "${CHART_PATH}" \
  --namespace "${NAMESPACE}" \
  --create-namespace \
  --force-conflicts

echo ""
echo "Helm release status:"
helm status "${RELEASE_NAME}" --namespace "${NAMESPACE}"
