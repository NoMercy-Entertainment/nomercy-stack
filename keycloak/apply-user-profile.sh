#!/bin/bash
# Adds the display_name attribute to the realm's user profile, so the sign-up form can save it.
# The attribute is the username people see; the Keycloak username stays the email address.
#
# Reads before it writes and prints both. A realm that already has the attribute is left as it is.
#
# Usage:
#   ./apply-user-profile.sh <auth-base-url> <env-file>
#   ./apply-user-profile.sh https://auth.nomercy.tv     /opt/nomercy-stack/website/data/.env
#   ./apply-user-profile.sh https://auth-dev.nomercy.tv ./website/data/.env

set -euo pipefail

BASE="${1:?auth base url required, e.g. https://auth.nomercy.tv}"
ENV_FILE="${2:?path to an env file holding KEYCLOAK_ADMIN_CLIENT_ID/SECRET}"
# shellcheck source=keycloak/service-account-auth.sh
. "$(dirname "${BASH_SOURCE[0]}")/service-account-auth.sh"

# Kept equal to the entry in realm-export.json by tests/register-username.test.mjs.
ATTRIBUTE='{"name":"display_name","displayName":"${username}","validations":{"length":{"max":255}},"permissions":{"view":["admin","user"],"edit":["admin","user"]},"multivalued":false}'

names() { python3 -c "
import json, sys
print('   ', ' '.join(entry['name'] for entry in json.load(sys.stdin)['attributes']))
"; }

echo "==> $BASE  realm $REALM  user profile"
PROFILE=$(get '/users/profile')
echo "  BEFORE"
printf '%s' "$PROFILE" | names

STATUS=$(printf '%s' "$PROFILE" | NM_ATTRIBUTE="$ATTRIBUTE" python3 -c "
import json, os, sys
profile = json.load(sys.stdin)
attribute = json.loads(os.environ['NM_ATTRIBUTE'])
# An attribute that is already there keeps its own settings.
if all(entry['name'] != attribute['name'] for entry in profile['attributes']):
    profile['attributes'].append(attribute)
json.dump(profile, sys.stdout)
" | curl -s --max-time 30 -X PUT -H @"$AUTH_ARG" -H 'Content-Type: application/json' \
      -d @- "$ADMIN/users/profile" -o /dev/null -w '%{http_code}')
echo "  PUT users/profile HTTP $STATUS"
[ "$STATUS" = "200" ] || exit 1

echo "  AFTER"
get '/users/profile' | names
