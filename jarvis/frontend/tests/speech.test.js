import assert from 'node:assert/strict';
import { afterEach, beforeEach, test } from 'node:test';
import { speak, splitForSpeech, stopSpeech } from '../src/services/speech.js';
import { alertState, setAlertsWanted, showDesktopAlert } from '../src/services/alerts.js';

let spoken;
let finish;

beforeEach(() => {
  spoken = [];
  globalThis.SpeechSynthesisUtterance = class { constructor(text) { this.text = text; } };
  globalThis.window = {
    focus() {},
    speechSynthesis: {
      speak: utterance => { spoken.push(utterance.text); finish = utterance; },
      cancel() {},
    },
  };
  const store = new Map();
  globalThis.localStorage = { getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, v) };
});

afterEach(() => {
  for (const name of ['window', 'localStorage', 'Notification', 'document', 'SpeechSynthesisUtterance']) delete globalThis[name];
});

test('long replies are split without losing words', () => {
  const text = `${'word '.repeat(120)}end. **Bold** sentence! 3.5 GB is left.\n- first\n- second`;
  const parts = splitForSpeech(text);
  assert.ok(parts.every(part => part.length <= 200 && part));
  assert.equal(parts.join(' ').split(/\s+/).length, 121 + 2 + 4 + 2);
  assert.ok(parts.includes('3.5 GB is left.') && parts.includes('Bold sentence!') && parts.includes('second'));
});

test('text without spaces and empty text', () => {
  assert.deepEqual(splitForSpeech('x'.repeat(450)).map(p => p.length), [200, 200, 50]);
  assert.deepEqual(splitForSpeech(' \n '), []);
});

test('parts are spoken one after another, then onEnd is called', () => {
  let ended = null;
  speak('One. Two.', null, ok => { ended = ok; });
  assert.deepEqual(spoken, ['One.']);
  finish.onend();
  assert.deepEqual(spoken, ['One.', 'Two.']);
  finish.onend();
  assert.equal(ended, true);
});

test('stop ends it: no further part, no onEnd', () => {
  let ended = false;
  speak('One. Two.', null, () => { ended = true; });
  stopSpeech();
  finish.onend();
  assert.deepEqual(spoken, ['One.']);
  assert.equal(ended, false);
});

function fakeNotifications(permission, answer = permission) {
  const shown = [];
  globalThis.Notification = class {
    static permission = permission;
    static async requestPermission() { Notification.permission = answer; }
    constructor(title, options) { shown.push([title, options.body]); }
    close() {}
  };
  return shown;
}

test('alerts: off by default, shown only in the background once allowed', async () => {
  const shown = fakeNotifications('default', 'granted');
  const due = [{ id: '1', title: 'gym', when: 'today at 6:00 PM', due_at: 'x' }];
  globalThis.document = { hidden: true };
  showDesktopAlert(due);
  assert.equal(shown.length, 0);
  assert.equal(await setAlertsWanted(true), 'on');
  document.hidden = false;
  showDesktopAlert(due);
  assert.equal(shown.length, 0);
  document.hidden = true;
  showDesktopAlert(due);
  assert.deepEqual(shown, [['gym', 'Reminder, today at 6:00 PM']]);
  assert.equal(await setAlertsWanted(false), 'off');
});

test('alerts: blocked and unsupported', async () => {
  assert.equal(alertState(), 'unsupported');
  fakeNotifications('default', 'denied');
  assert.equal(await setAlertsWanted(true), 'blocked');
});
