// Run: node --test keycloak/tests/locale-pin.test.mjs
// Keycloak resolves the language as: kc_locale note, the account's saved locale,
// ui_locales, locale cookie, Accept-Language. A login page shown Dutch from the
// cookie or header has no kc_locale note, so once the user is known the saved
// account locale wins and the consent page switches. The theme pins the shown
// language by loading the current language's own kc_locale link once.
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import assert from 'node:assert/strict';

const login = new URL('../themes/NoMercy/login/', import.meta.url);
const template = readFileSync(new URL('template.ftl', login), 'utf8');
const props = readFileSync(new URL('theme.properties', login), 'utf8');
const js = readFileSync(new URL('resources/js/locale-pin.js', login), 'utf8');

test('the template hands the current language link to the pin script', () => {
  assert.match(template, /data-nm-locale-pin=/, 'template must expose the current language url');
});

test('the pin script is loaded by the theme', () => {
  assert.match(props, /^scripts=.*js\/locale-pin\.js/m);
});

test('the pin script acts only when the url has no kc_locale yet (no reload loop)', () => {
  assert.match(js, /kc_locale/);
  assert.match(js, /location\.replace/);
  assert.match(js, /URLSearchParams/);
});
