import test from 'node:test';
import assert from 'node:assert/strict';

import { getQaStatus, qaBadgeLabel } from './qualityGate.js';

test('legacy clip without quality_gate metadata is safe', () => {
  assert.equal(getQaStatus({}), 'not_checked');
});

test('quality gate statuses map correctly', () => {
  assert.equal(
    getQaStatus({ quality_gate_v2_by_platform: { tiktok: { status: 'passed' } } }),
    'passed'
  );
  assert.equal(qaBadgeLabel('blocked'), 'QA Blocked');
});

test('latest publish qa result maps correctly', () => {
  assert.equal(getQaStatus({ qa_last: { pass: true } }), 'passed');
  assert.equal(getQaStatus({ qa_last: { pass: false } }), 'blocked');
});
