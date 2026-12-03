import { test } from 'node:test';
import assert from 'node:assert/strict';

globalThis.location = { search: '', port: '' };
const old = new Map([['yapper:personal-api', 'old-secret'], ['yapper:personal-voice', 'old-voice-secret']]);
const choices = new Map();
const storage = values => ({ getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value), removeItem: key => values.delete(key) });
globalThis.sessionStorage = storage(old);
globalThis.localStorage = storage(choices);
let lastHeaders;
let lastBody;
globalThis.fetch = async (_url, options) => { lastHeaders = options.headers; lastBody = options.body; return { ok: true, json: async () => ({}) }; };

const { api } = await import('../js/api.js');

test('legacy browser secrets are removed, and requests contain provider names only', async () => {
  assert.equal(old.size, 0);
  api.setPersonalKey('openrouter');
  api.setPersonalVoice('elevenlabs');
  await api.getLearner(1);
  assert.equal(lastHeaders['X-Tutor-Provider'], 'openrouter');
  assert.equal(lastHeaders['X-Tutor-Voice-Provider'], 'elevenlabs');
  assert.equal(lastHeaders['X-Tutor-Api-Key'], undefined);
  assert.equal(lastHeaders['X-Tutor-Voice-Key'], undefined);
  assert.equal(lastHeaders['X-Tutor-Voice-Id'], undefined);
  assert.deepEqual([...choices.values()].sort(), ['elevenlabs', 'openrouter']);
});

test('choices clear independently', async () => {
  api.clearPersonalVoice();
  await api.getLearner(1);
  assert.equal(lastHeaders['X-Tutor-Provider'], 'openrouter');
  assert.equal(lastHeaders['X-Tutor-Voice-Provider'], undefined);
  api.clearPersonalKey();
  await api.getLearner(1);
  assert.equal(lastHeaders['X-Tutor-Provider'], undefined);
});

test('mic upload uses the recorded container extension and content type', async () => {
  await api.sendTurn(1, { audioBlob: new Blob(['voice'], { type: 'audio/mp4' }) });
  const file = lastBody.get('audio');
  assert.equal(file.name, 'speech.mp4');
  assert.equal(file.type, 'audio/mp4');
});
