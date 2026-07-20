import test from 'node:test';
import assert from 'node:assert/strict';

import {
  getClipTotalScore,
  getLowestScoreComponent,
  getScoreRecommendation,
  getTopScoreComponents,
  getQualityBadge,
  getSelectionReason,
} from './clipScore.js';

test('getClipTotalScore returns number when available', () => {
  assert.equal(getClipTotalScore({ score_breakdown: { total_score: 84.4 } }), 84);
});

test('getTopScoreComponents returns top two from complete breakdown', () => {
  const top = getTopScoreComponents({
    hook_strength: 90,
    emotion_shift: 70,
    clarity: 86,
    cta_presence: 65,
    novelty: 80,
  }, 2);
  assert.equal(top.length, 2);
  assert.equal(top[0].key, 'hook_strength');
  assert.equal(top[1].key, 'clarity');
});

test('getTopScoreComponents handles partial/missing safely', () => {
  const top = getTopScoreComponents({ hook_strength: '88', novelty: null }, 2);
  assert.equal(top.length, 2);
  assert.equal(top[0].value, 88);
});

test('getQualityBadge maps score bands', () => {
  assert.equal(getQualityBadge(85).label, 'High');
  assert.equal(getQualityBadge(70).label, 'Medium');
  assert.equal(getQualityBadge(45).label, 'Low');
});

test('getQualityBadge handles missing score', () => {
  assert.equal(getQualityBadge(null).label, 'Unscored');
});

test('getSelectionReason fallback', () => {
  assert.equal(getSelectionReason({}), 'Belum ada alasan pemilihan untuk clip ini.');
});

test('getLowestScoreComponent returns the weakest component', () => {
  const lowest = getLowestScoreComponent({
    hook_strength: 78,
    emotion_shift: 66,
    clarity: 40,
    cta_presence: 72,
    novelty: 60,
  });
  assert.equal(lowest?.key, 'clarity');
});

test('getScoreRecommendation handles missing metadata', () => {
  const out = getScoreRecommendation(null);
  assert.ok(out.includes('Belum ada data skor'));
});

test('getScoreRecommendation gives actionable advice', () => {
  const out = getScoreRecommendation({
    hook_strength: 65,
    emotion_shift: 70,
    clarity: 34,
    cta_presence: 55,
    novelty: 62,
  });
  assert.ok(out.includes('Clarity rendah'));
});
