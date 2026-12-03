// Run: node --test keycloak/tests/consent-card.test.mjs
// In the short sign-in window the consent card must fit: Allow and Cancel sit
// side by side and the scope list shrinks, so Cancel is never cut off.
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import assert from 'node:assert/strict';

const login = new URL('../themes/NoMercy/login/', import.meta.url);
const css = readFileSync(new URL('resources/css/styles.css', login), 'utf8');

function shortBlock() {
  const start = css.indexOf('@media (max-height:');
  assert.notEqual(start, -1, 'no short-viewport media block');
  let depth = 0;
  for (let i = css.indexOf('{', start); i < css.length; i++) {
    if (css[i] === '{') depth++;
    if (css[i] === '}' && --depth === 0) return css.slice(start, i + 1);
  }
  assert.fail('unterminated media block');
}

test('short windows put the consent buttons side by side', () => {
  assert.match(shortBlock(), /\.nm-consent__form \.nm-btn-stack\{[^}]*flex-direction:\s*row/);
});

test('short windows give the scope list less height', () => {
  assert.match(shortBlock(), /\.nm-scopes\{[^}]*max-height:/);
});
