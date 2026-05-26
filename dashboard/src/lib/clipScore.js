const SCORE_COMPONENT_KEYS = [
  'hook_strength',
  'emotion_shift',
  'clarity',
  'cta_presence',
  'novelty',
];

const COMPONENT_LABELS = {
  hook_strength: 'Hook',
  emotion_shift: 'Emotion',
  clarity: 'Clarity',
  cta_presence: 'CTA',
  novelty: 'Novelty',
};

function toFiniteNumber(value) {
  const num = Number(value);
  return Number.isFinite(num) ? num : null;
}

export function getClipTotalScore(clip) {
  const total = toFiniteNumber(clip?.score_breakdown?.total_score);
  if (total === null) return null;
  const normalized = Math.max(0, Math.min(100, total));
  return Math.round(normalized);
}

export function getTopScoreComponents(scoreBreakdown, limit = 2) {
  const data = scoreBreakdown || {};
  const parsed = SCORE_COMPONENT_KEYS
    .map((key) => {
      const value = toFiniteNumber(data[key]);
      if (value === null) return null;
      return {
        key,
        label: COMPONENT_LABELS[key] || key,
        value: Math.round(Math.max(0, Math.min(100, value))),
      };
    })
    .filter(Boolean)
    .sort((a, b) => b.value - a.value);

  return parsed.slice(0, Math.max(0, limit));
}

export function getQualityBadge(totalScore) {
  if (typeof totalScore !== 'number' || !Number.isFinite(totalScore)) {
    return { label: 'Unscored', tone: 'zinc' };
  }
  if (totalScore >= 80) return { label: 'High', tone: 'green' };
  if (totalScore >= 60) return { label: 'Medium', tone: 'yellow' };
  return { label: 'Low', tone: 'red' };
}

export function getSelectionReason(clip) {
  const reason = String(clip?.selection_reason || '').trim();
  if (reason) return reason;
  return 'Belum ada alasan pemilihan untuk clip ini.';
}

