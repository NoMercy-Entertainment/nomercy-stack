#!/bin/bash
# Proves the nomercy-api service account can still use the Keycloak admin REST API.
#
# Run it after every Keycloak image bump, on every instance. Keycloak 26.8 began to refuse admin
# calls from a token without the kc-admin-api scope; the website's service account lost its
# access on 2026-12-18 and nobody saw it for four days.
#
# Read-only: one sign-in and one count.
#
# Usage:
#   ./check-admin-service-account.sh <auth-base-url> <env-file>
#   ./check-admin-service-account.sh https://auth.nomercy.tv     /opt/nomercy-stack/website/data/.env
#   ./check-admin-service-account.sh https://auth-dev.nomercy.tv ./website/data/.env

set -euo pipefail

BASE="${1:?auth base url required, e.g. https://auth.nomercy.tv}"
ENV_FILE="${2:?path to an env file holding KEYCLOAK_ADMIN_CLIENT_ID/SECRET}"

# shellcheck source=keycloak/service-account-auth.sh
. "$(dirname "${BASH_SOURCE[0]}")/service-account-auth.sh"

STATUS=$(curl -s --max-time 30 -H @"$AUTH_ARG" -o /dev/null -w '%{http_code}' "$ADMIN/users/count")

if [ "$STATUS" != "200" ]; then
  echo "admin service account: FAIL ($BASE answered HTTP $STATUS to users/count)"
  echo "  401 after an image bump: give the nomercy-api client the default client scope kc-admin-api"
  exit 1
fi

echo "admin service account: PASS ($BASE answered HTTP 200 to users/count)"
