#!/usr/bin/env python3
"""Fail when a service-account client in keycloak/realm-export.json would lose the admin REST API.

Keycloak 26.8 refuses admin calls from a token without the admin audience. The
audience comes from the client scope kc-admin-api, so the export must define
that scope and give it to every client that signs in as a service account.
"""
import json
import sys
from pathlib import Path

SCOPE = 'kc-admin-api'
MAPPER = 'oidc-admin-api-audience-mapper'
path = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / 'keycloak' / 'realm-export.json')
realm = json.loads(path.read_text(encoding='utf-8'))

problems = []
defined = [scope for scope in realm.get('clientScopes', []) if scope.get('name') == SCOPE]
if not defined:
    problems.append(f'the export defines no client scope {SCOPE}')
elif MAPPER not in {mapper.get('protocolMapper') for mapper in defined[0].get('protocolMappers', [])}:
    problems.append(f'client scope {SCOPE} has no {MAPPER}')

service_clients = [client for client in realm.get('clients', []) if client.get('serviceAccountsEnabled')]
for client in service_clients:
    if SCOPE not in client.get('defaultClientScopes', []):
        problems.append(f'service-account client {client["clientId"]} lacks the default client scope {SCOPE}')

for line in problems:
    print(f'FAIL {line}')
print(
    f'realm export admin scope: {len(problems)} problem(s)'
    if problems
    else f'realm export admin scope: PASS ({len(service_clients)} service-account client(s))'
)
sys.exit(1 if problems else 0)
