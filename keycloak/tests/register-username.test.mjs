// Run: node --test keycloak/tests/register-username.test.mjs
// A sign-up asks for a username. It is the custom attribute display_name;
// the Keycloak username stays the email address.
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import assert from 'node:assert/strict';

const root = new URL('../', import.meta.url);
const read = (path) => readFileSync(new URL(path, root), 'utf8');

const profileOf = (realm) => {
  const component = Object.values(realm.components).flat()
    .find((entry) => entry.providerId === 'declarative-user-profile');
  return JSON.parse(component.config['kc.user.profile.config'][0]);
};

test('the sign-up form has a required username field that posts display_name', () => {
  const form = read('themes/NoMercy/login/register.ftl');
  const field = form.match(/<input[^>]*name="display_name"[^>]*>/s);
  assert.ok(field, 'no input named display_name');
  assert.match(field[0], /\srequired[\s/>]/, 'the field is not required');
  assert.match(form, /<label for="display_name">\$\{msg\("username"\)\}/, 'no username label');
  assert.match(form, /messagesPerField\.get\('display_name'\)/, 'its error is not shown');
});

test('the realm keeps display_name as a profile attribute the user may set', () => {
  const profile = profileOf(JSON.parse(read('realm-export.json')));
  const attribute = profile.attributes.find((entry) => entry.name === 'display_name');
  assert.ok(attribute, 'display_name is not in the user profile');
  assert.deepEqual(attribute.permissions.edit, ['admin', 'user']);
  assert.equal(attribute.validations.length.max, 255);
});

test('the email address stays the Keycloak username', () => {
  const realm = JSON.parse(read('realm-export.json'));
  assert.equal(realm.registrationEmailAsUsername, true);
});

test('the apply script writes the same attribute as the realm file', () => {
  const script = read('apply-user-profile.sh');
  const fromScript = JSON.parse(script.match(/^ATTRIBUTE='(.+)'$/m)[1]);
  const profile = profileOf(JSON.parse(read('realm-export.json')));
  assert.deepEqual(fromScript, profile.attributes.find((entry) => entry.name === 'display_name'));
});
