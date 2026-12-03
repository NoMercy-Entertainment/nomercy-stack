// Run: node --test keycloak/tests/done-messages.test.mjs
// The device sign-in result pages must not tell the user to close the window:
// the app signs in by itself and the window closes or moves on.
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import assert from 'node:assert/strict';

const dir = new URL('../themes/NoMercy/login/messages/', import.meta.url);
const keys = ['oauth2DeviceVerificationCompleteMessage', 'oauth2DeviceVerificationFailedMessage',
  'delegationCompleteMessage', 'delegationFailedMessage'];

for (const lang of ['en', 'nl']) {
  test(`${lang}: result messages are defined and do not ask to close the window`, () => {
    const text = readFileSync(new URL(`messages_${lang}.properties`, dir), 'utf8');
    for (const key of keys) {
      const line = text.split(/\r?\n/).find((l) => l.startsWith(`${key}=`));
      assert.ok(line, `${key} missing in ${lang}`);
      assert.doesNotMatch(line, /close this|venster sluiten|sluit dit/i, key);
    }
  });
}
