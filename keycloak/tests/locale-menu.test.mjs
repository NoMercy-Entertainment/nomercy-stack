// Run: node --test keycloak/tests/locale-menu.test.mjs
// The language menu lists every supported language (about 24). In a small
// sign-in window it must scroll inside the viewport and show it is a menu.
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import assert from 'node:assert/strict';

const login = new URL('../themes/NoMercy/login/', import.meta.url);
const css = readFileSync(new URL('resources/css/styles.css', login), 'utf8');

function rule(selector) {
  const start = css.indexOf(`${selector}{`);
  assert.notEqual(start, -1, `no rule for ${selector}`);
  return css.slice(start, css.indexOf('}', start));
}

test('the language list scrolls inside the viewport instead of running under it', () => {
  const list = rule('#kc-locale ul');
  assert.match(list, /max-height:\s*min\(/, 'list needs a max-height tied to the viewport');
  assert.match(list, /overflow-y:\s*auto/, 'list needs its own scroll');
});

test('the language trigger shows a chevron, so it reads as a menu', () => {
  assert.match(css, /#kc-current-locale-link::after\{/, 'trigger needs a chevron');
});

test('the current language is marked in the list', () => {
  const marked = rule('#kc-locale ul li a[aria-current]');
  assert.match(marked, /background:/, 'current item needs a tint, not only a color');
});
