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

export function getLowestScoreComponent(scoreBreakdown) {
  const top = getTopScoreComponents(scoreBreakdown, SCORE_COMPONENT_KEYS.length);
  if (!top.length) return null;
  const sorted = [...top].sort((a, b) => a.value - b.value);
  return sorted[0] || null;
}

export function getScoreRecommendation(scoreBreakdown) {
  const lowest = getLowestScoreComponent(scoreBreakdown);
  if (!lowest) {
    return 'Belum ada data skor. Jalankan generate ulang kandidat untuk analisis lebih detail.';
  }
  const key = String(lowest.key || '');
  if (key === 'clarity') return 'Clarity rendah: trim jeda awal 1-2 detik dan fokus kalimat pembuka.';
  if (key === 'cta_presence') return 'CTA rendah: tambahkan ajakan aksi singkat di penutup.';
  if (key === 'hook_strength') return 'Hook rendah: ganti 3-5 kata pertama dengan kalimat pemicu rasa penasaran.';
  if (key === 'emotion_shift') return 'Emotion shift rendah: pilih momen dengan perubahan emosi yang lebih terasa.';
  if (key === 'novelty') return 'Novelty rendah: cari angle yang lebih unik atau kontra-intuitif.';
  return 'Perkuat komponen skor terendah untuk meningkatkan potensi performa clip.';
}
