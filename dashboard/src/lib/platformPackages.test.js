import test from 'node:test';
import assert from 'node:assert/strict';

import { getClipPackage, normalizeHashtagInput, packageSourceLabel } from './platformPackages.js';

test('getClipPackage safe for legacy clips', () => {
  assert.equal(getClipPackage({}, 'tiktok'), null);
});

test('packageSourceLabel mapping', () => {
  assert.equal(packageSourceLabel('manual'), 'Edited');
  assert.equal(packageSourceLabel('static_fallback'), 'Fallback');
});

test('normalizeHashtagInput prefixes hash', () => {
  assert.deepEqual(normalizeHashtagInput('viral, batak #shorts'), ['#viral', '#batak', '#shorts']);
});
