import test from 'node:test';
import assert from 'node:assert/strict';

import { buildBatchPayload, selectedKeys, toggleSelectionMap } from './batchActions.js';

test('toggle selection select/unselect clip', () => {
  const one = toggleSelectionMap({}, 'clip_1');
  assert.equal(one.clip_1, true);
  const two = toggleSelectionMap(one, 'clip_1');
  assert.equal(two.clip_1, false);
});

test('selectedKeys returns selected only', () => {
  const out = selectedKeys({ a: true, b: false, c: true });
  assert.deepEqual(out, ['a', 'c']);
});

test('build payload for subtitle', () => {
  const out = buildBatchPayload('subtitle', { jobId: 'j1', clipIds: ['clip_1'] });
  assert.equal(out.endpoint, '/api/batch/subtitle');
  assert.equal(out.payload.preset, 'default');
});

test('build payload for publish includes platform defaults', () => {
  const out = buildBatchPayload('publish', {
    jobId: 'j1',
    clipIds: ['clip_1'],
    uploadPostKey: 'k',
    uploadUserId: 'u',
    scheduleAt: null,
  });
  assert.equal(out.endpoint, '/api/batch/publish');
  assert.equal(out.payload.api_key, 'k');
  assert.equal(out.payload.user_id, 'u');
  assert.equal(out.payload.platforms.length, 3);
});
