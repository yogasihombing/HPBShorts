export function getQaStatus(clip) {
  const byPlatform = clip?.quality_gate_v2_by_platform;
  const first = byPlatform && typeof byPlatform === 'object' ? Object.values(byPlatform)[0] : null;
  let status = String(first?.status || '').toLowerCase();
  if (status === 'passed' || status === 'warning' || status === 'blocked') return status;

  const qaLast = clip?.qa_last;
  if (qaLast && typeof qaLast === 'object') {
    status = String(qaLast?.status || '').toLowerCase();
    if (status === 'passed' || status === 'warning' || status === 'blocked') return status;
    if (qaLast.pass === true) return 'passed';
    if (qaLast.pass === false) return 'blocked';
  }

  return 'not_checked';
}

export function qaBadgeLabel(status) {
  if (status === 'passed') return 'QA Passed';
  if (status === 'warning') return 'QA Warning';
  if (status === 'blocked') return 'QA Blocked';
  return 'QA Not Checked';
}
