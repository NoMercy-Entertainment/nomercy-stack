#!/bin/bash
# Sourced, not run. Signs in to the Keycloak admin REST API as the nomercy-api service account
# and leaves three things behind: ADMIN (the realm's admin url), AUTH_ARG (a header file only
# this user can read) and get().
#
# Needs BASE (auth base url) and ENV_FILE (an env file holding KEYCLOAK_ADMIN_CLIENT_ID and
# KEYCLOAK_ADMIN_CLIENT_SECRET). The secret is never echoed and never put on a command line
# (stack#8): any user on the host can read process arguments.

REALM="${REALM:-NoMercyTV}"
ADMIN="$BASE/admin/realms/$REALM"

# "|| true": under pipefail a missing line would end the script before the message below.
CLIENT_ID=$(grep -E '^KEYCLOAK_ADMIN_CLIENT_ID=' "$ENV_FILE" | cut -d= -f2- | tr -d '"' | tr -d "'" || true)
CLIENT_SECRET=$(grep -E '^KEYCLOAK_ADMIN_CLIENT_SECRET=' "$ENV_FILE" | cut -d= -f2- | tr -d '"' | tr -d "'" || true)
: "${CLIENT_ID:?KEYCLOAK_ADMIN_CLIENT_ID missing from $ENV_FILE}"
: "${CLIENT_SECRET:?KEYCLOAK_ADMIN_CLIENT_SECRET missing from $ENV_FILE}"

# The client secret goes to curl on stdin (printf is a shell builtin).
TOKEN=$(printf '%s' "$CLIENT_SECRET" | curl -s --max-time 20 \
  -d 'grant_type=client_credentials' \
  -d "client_id=$CLIENT_ID" \
  --data-urlencode "client_secret@-" \
  "$BASE/realms/$REALM/protocol/openid-connect/token" \
  | python3 -c "import sys,json;print(json.load(sys.stdin).get('access_token',''))")
[ -n "$TOKEN" ] || { echo "could not obtain a service-account token from $BASE" >&2; exit 1; }

AUTH_FILE=$(umask 077 && mktemp)
trap 'rm -f "$AUTH_FILE"' EXIT
printf 'Authorization: Bearer %s\n' "$TOKEN" > "$AUTH_FILE"
unset TOKEN CLIENT_SECRET
# On Git Bash, curl is a native program, so it gets the file's Windows path.
AUTH_ARG="$AUTH_FILE"
command -v cygpath > /dev/null 2>&1 && AUTH_ARG=$(cygpath -m "$AUTH_FILE")

get() { curl -s --max-time 30 -H @"$AUTH_ARG" "$ADMIN$1"; }
