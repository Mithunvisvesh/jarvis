import assert from 'node:assert/strict';
import { test } from 'node:test';
import { splitBold } from '../src/services/boldText.js';

const show = text => splitBold(text).map(p => (p.bold ? `<${p.text}>` : p.text)).join('');

test('bold words lose their stars, everything else stays', () => {
  assert.equal(show('Set for **7 PM daily**, and **done**.'), 'Set for <7 PM daily>, and <done>.');
  assert.equal(show('1. **Capstone project**  \n   - **1–2 hours**'), '1. <Capstone project>  \n   - <1–2 hours>');
  for (const text of ['2 ** 3 ** 4', 'a * b', '**not closed', '****', '', '<b>x</b>', 'a**2 + b**2', 'def f(**kwargs): return g(**kwargs)']) assert.equal(show(text), text);
});
