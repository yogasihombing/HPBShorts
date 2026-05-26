export function getQaStatus(clip) {
  const byPlatform = clip?.quality_gate_v2_by_platform;
  if (!byPlatform || typeof byPlatform !== 'object') return 'not_checked';
  const first = Object.values(byPlatform)[0];
  const status = String(first?.status || '').toLowerCase();
  if (status === 'passed' || status === 'warning' || status === 'blocked') return status;
  return 'not_checked';
}

export function qaBadgeLabel(status) {
  if (status === 'passed') return 'QA Passed';
  if (status === 'warning') return 'QA Warning';
  if (status === 'blocked') return 'QA Blocked';
  return 'QA Not Checked';
}
