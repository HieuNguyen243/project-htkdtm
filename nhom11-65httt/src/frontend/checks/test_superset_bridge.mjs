// Execute the actual bridge script in an isolated JS context. No browser or Superset connection.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import vm from 'node:vm';

const html = readFileSync(new URL('../components/superset_bridge/index.html', import.meta.url), 'utf8');
const script = [...html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)]
  .map(match => match[1]).find(text => text.includes('fetchGuestToken'));
assert.ok(script, 'Bridge inline script exists');

function harness({ failMount = false } = {}) {
  const handlers = new Map(), messages = [], timers = new Map();
  const status = { textContent: '', className: '' }, dashboard = {};
  let nextTimer = 0, options, mounts = 0, unmounts = 0;
  const parent = { postMessage: (message, origin) => messages.push({ message, origin }) };
  const window = { parent, addEventListener: (type, fn) => handlers.set(type, fn) };
  vm.runInNewContext(script, {
    window, document: { getElementById: id => id === 'status' ? status : dashboard },
    setTimeout: (fn, delay) => { const id = ++nextTimer; timers.set(id, { fn, delay }); return id; },
    clearTimeout: id => timers.delete(id),
    supersetEmbeddedSdk: { embedDashboard: async opts => {
      options = opts; mounts++;
      if (failMount) throw new Error('Synthetic mount failure');
      const token = await opts.fetchGuestToken();
      assert.equal(token, 'initial-guest-token');
      return { unmount: () => unmounts++ };
    } },
  });
  const args = { base_url: 'https://superset.example.test', embedded_id: 'dashboard-uuid',
    guest_token: 'initial-guest-token', slug: 'phongtro-market', instance: 'instance-1', height: 820 };
  return {
    args, handlers, messages, timers, status,
    options: () => options, mounts: () => mounts, unmounts: () => unmounts,
    render: (updated = args, origin = 'https://portal.example.test', source = parent) =>
      handlers.get('message')({ source, origin, data: { type: 'streamlit:render', args: updated } }),
    flush: async () => { for (let i = 0; i < 8; i++) await Promise.resolve(); },
  };
}

test('handshake and valid props mount once with visible dashboard tabs', async () => {
  const h = harness();
  assert.equal(h.messages[0].message.type, 'streamlit:componentReady');
  h.render(); await h.flush();
  assert.equal(h.mounts(), 1);
  assert.equal(h.options().id, h.args.embedded_id);
  assert.equal(h.options().dashboardUiConfig.hideTab, false);
  assert.equal(h.options().referrerPolicy, 'strict-origin-when-cross-origin');
  assert.match(h.status.textContent, /sẵn sàng/);
  h.render(); await h.flush();
  assert.equal(h.mounts(), 1);
  assert.equal(h.messages.at(-1).message.height, 820);
});

test('messages from another source or a changed parent origin are ignored', async () => {
  const h = harness();
  h.render(h.args, 'https://portal.example.test', {});
  assert.equal(h.mounts(), 0);
  h.render(); await h.flush();
  const count = h.messages.length;
  h.render({ ...h.args, guest_token: 'untrusted-token' }, 'https://untrusted.example.test');
  assert.equal(h.messages.length, count);
});

test('missing embedding configuration never starts the SDK', () => {
  const h = harness();
  h.render({ ...h.args, guest_token: '' });
  assert.equal(h.mounts(), 0);
});

test('guest token refresh publishes an event and resolves with updated props', async () => {
  const h = harness(); h.render(); await h.flush();
  const pending = h.options().fetchGuestToken();
  const event = h.messages.at(-1);
  assert.equal(event.message.value.type, 'refresh_token');
  assert.equal(event.message.value.slug, h.args.slug);
  assert.equal(event.message.value.instance, h.args.instance);
  assert.equal(event.origin, 'https://portal.example.test');
  h.render({ ...h.args, guest_token: 'refreshed-guest-token' });
  assert.equal(await pending, 'refreshed-guest-token');
  assert.equal([...h.timers.values()].some(timer => timer.delay === 25000), false);
  assert.equal(h.mounts(), 1);
});

test('token refresh timeout rejects instead of waiting indefinitely', async () => {
  const h = harness(); h.render(); await h.flush();
  const pending = h.options().fetchGuestToken();
  const rejection = assert.rejects(pending, /Token refresh timed out/);
  [...h.timers.values()].find(timer => timer.delay === 25000).fn();
  await rejection;
});

test('SDK startup error produces a safe error event', async () => {
  const h = harness({ failMount: true }); h.render(); await h.flush();
  assert.equal(h.status.className, 'error');
  assert.equal(h.messages.at(-1).message.value.type, 'bridge_error');
  assert.doesNotMatch(h.status.textContent, /Synthetic mount failure/);
});

test('leaving the page unmounts the dashboard', async () => {
  const h = harness(); h.render(); await h.flush();
  h.handlers.get('pagehide')();
  assert.equal(h.unmounts(), 1);
});
