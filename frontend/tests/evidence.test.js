import test from 'node:test';
import assert from 'node:assert/strict';
import { validateEvidence } from '../src/services/evidence.js';

test('accepts empty results and preserves saved evidence', () => {
  const rows = [{ session_id: 'a', evidence_id: 'ev1' }];
  assert.equal(validateEvidence('a', rows), rows);
  assert.deepEqual(validateEvidence('a', []), []);
});

test('rejects malformed and mixed-session exports', () => {
  const a = { session_id: 'a', evidence_id: 'ev1' };
  for (const rows of [null, {}, [null], [{}], [a, { ...a, session_id: 'b' }]]) {
    assert.throws(() => validateEvidence('a', rows));
  }
});
