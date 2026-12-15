#!/usr/bin/env python3
"""Fail when a realm client holds an authorization policy that grants everyone.

A "time" policy with no upper bound and no calendar limit is true for every
evaluation. Keycloak 26 also dropped js policies, so a js policy is stale. When
such a policy sits in a permission, the permission grants any user.
nomercy-api uses no authorization services (nothing asks for a uma-ticket), so
it must also keep them off.
Arguments, optional: the realm export.
"""
import json
import sys
from pathlib import Path

DEFAULT = Path(__file__).resolve().parent.parent / 'keycloak' / 'realm-export.json'
TIME_LIMITS = ('notOnOrAfter', 'month', 'monthEnd', 'dayMonth', 'dayMonthEnd',
               'hour', 'hourEnd', 'minute', 'minuteEnd')
NO_AUTHORIZATION_SERVICES = ('nomercy-api',)

realm = json.loads(Path(sys.argv[1] if len(sys.argv) > 1 else DEFAULT).read_text(encoding='utf-8'))
failures = 0


def judge(passed, label):
    global failures
    failures += 0 if passed else 1
    print(f'{"PASS" if passed else "FAIL"} {label}')


def always_true(policy):
    if policy.get('type') == 'js':
        return True
    config = policy.get('config', {})
    return policy.get('type') == 'time' and not any(config.get(key) for key in TIME_LIMITS)


for client in realm.get('clients', []):
    client_id = client.get('clientId')
    for policy in client.get('authorizationSettings', {}).get('policies', []):
        if policy.get('type') in ('time', 'js'):
            judge(not always_true(policy), f'client {client_id} policy "{policy.get("name")}" is not always true')
    if client_id in NO_AUTHORIZATION_SERVICES:
        judge(not client.get('authorizationServicesEnabled'), f'client {client_id} has authorization services off')
        judge('authorizationSettings' not in client, f'client {client_id} carries no authorizationSettings')

print(f'always-grant policy: {failures} problem(s)' if failures else 'always-grant policy: PASS')
sys.exit(1 if failures else 0)
