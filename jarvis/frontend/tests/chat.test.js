import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { askJarvis, historyFor } from '../src/services/chat.js';

const realFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = realFetch; });

const ANSWER = { status: 'success', message: 'Saved.' };

const sse = (...events) => events.map(e => `data: ${JSON.stringify(e)}\n\n`).join('');

/** Fakes the server: the stream sends these chunks, then ends or breaks. */
function fakeServer(chunks, { breaks = false } = {}) {
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ path: new URL(url).pathname, body: JSON.parse(options.body) });
    if (!url.endsWith('/stream')) return Response.json(ANSWER);
    const stream = new ReadableStream({
      start(controller) {
        chunks.forEach(chunk => controller.enqueue(chunk));
        if (breaks) controller.error(new Error('cut'));
        else controller.close();
      },
    });
    return new Response(stream);
  };
  return calls;
}

const encode = text => new TextEncoder().encode(text);
const ask = (extra = {}) => askJarvis({ text: 'remember it', messageId: 'm1', history: [], onEvent: () => {}, ...extra });

test('a complete stream gives the answer and sends the message once', async () => {
  const calls = fakeServer([encode(sse({ event_type: 'COMPLETE', payload: { data: ANSWER } }))]);
  assert.deepEqual(await ask(), ANSWER);
  assert.deepEqual(calls.map(c => c.path), ['/api/chat/stream']);
});

for (const breaks of [false, true]) {
  test(`a stream cut just after a save asks again with the same IDs (${breaks ? 'broken' : 'ended early'})`, async () => {
    const calls = fakeServer([encode(sse({ event_type: 'MEMORY_STORED', payload: { data: {} } }))], { breaks });
    let retried = 0;
    assert.deepEqual(await ask({ onRetry: () => { retried += 1; } }), ANSWER);
    assert.deepEqual(calls.map(c => c.path), ['/api/chat/stream', '/api/chat']);
    assert.deepEqual(calls[0].body, calls[1].body);
    assert.equal(calls[1].body.message_id, 'm1');
    assert.equal(retried, 1);
  });
}

test('events split in the middle of a character are read whole', async () => {
  const bytes = encode(sse({ event_type: 'PARTIAL_TEXT', payload: { data: { text: 'café ☕' } } }, { event_type: 'COMPLETE', payload: { data: ANSWER } }));
  fakeServer([...bytes].map(byte => Uint8Array.of(byte)));
  const seen = [];
  await ask({ onEvent: e => seen.push(e) });
  assert.equal(seen[0].payload.data.text, 'café ☕');
  assert.equal(seen.length, 2);
});

test('a server that is not running gives a clear message', async () => {
  globalThis.fetch = async () => { throw new TypeError('Failed to fetch'); };
  await assert.rejects(ask(), err => err.offline && /can't reach the Jarvis server/.test(err.message));
});

test('the reason for a refusal reaches the user', async () => {
  globalThis.fetch = async () => Response.json({ detail: 'One moment, I am still busy.' }, { status: 429 });
  await assert.rejects(ask(), /still busy/);
});

test('local-only answers, their questions, failures and greetings are not sent along', () => {
  const messages = [
    { id: 'init-1', sender: 'jarvis', text: 'Hi' },
    { id: '1', sender: 'user', text: 'what is in my diary?', localOnly: true },
    { id: '2', sender: 'jarvis', text: 'secret', localOnly: true },
    { id: '3', sender: 'user', text: 'broken', failed: true },
    { id: '4', sender: 'user', text: 'hello' },
    { id: '5', sender: 'jarvis', text: 'Hello.' },
  ];
  assert.deepEqual(historyFor(messages), [{ role: 'user', text: 'hello' }, { role: 'assistant', text: 'Hello.' }]);
});
