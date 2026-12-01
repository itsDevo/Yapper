import { test } from 'node:test';
import assert from 'node:assert/strict';

globalThis.location = { search: '', port: '' };
const values = new Map();
globalThis.sessionStorage = {
  getItem: (key) => values.get(key) ?? null,
  setItem: (key, value) => values.set(key, value),
  removeItem: (key) => values.delete(key),
};
let lastHeaders;
globalThis.fetch = async (_url, options) => {
  lastHeaders = options.headers;
  return { ok: true, json: async () => ({}) };
};

const { api } = await import('../js/api.js');

test('voice and chat credentials travel together but clear independently', async () => {
  api.setPersonalKey('openrouter', 'chat-a');
  api.setPersonalVoice('voice-a', 'Voice123');
  await api.getLearner(1);
  assert.equal(lastHeaders['X-Tutor-Provider'], 'openrouter');
  assert.equal(lastHeaders['X-Tutor-Api-Key'], 'chat-a');
  assert.equal(lastHeaders['X-Tutor-Voice-Key'], 'voice-a');
  assert.equal(lastHeaders['X-Tutor-Voice-Id'], 'Voice123');

  api.clearPersonalVoice();
  await api.getLearner(1);
  assert.equal(lastHeaders['X-Tutor-Provider'], 'openrouter');
  assert.equal(lastHeaders['X-Tutor-Voice-Key'], undefined);
  api.clearPersonalKey();
  await api.getLearner(1);
  assert.equal(lastHeaders['X-Tutor-Api-Key'], undefined);
});
