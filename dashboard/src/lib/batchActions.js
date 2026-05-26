export function toggleSelectionMap(prev, key) {
  return { ...(prev || {}), [key]: !(prev || {})[key] };
}

export function selectedKeys(map) {
  return Object.entries(map || {})
    .filter(([, selected]) => !!selected)
    .map(([key]) => key);
}

export function buildBatchPayload(action, options) {
  const {
    jobId,
    clipIds,
    uploadPostKey = '',
    uploadUserId = '',
    scheduleAt = null,
  } = options || {};
  const base = { job_id: jobId, clip_ids: clipIds };
  if (action === 'approve') return { endpoint: '/api/batch/approve', payload: { ...base, approved: true } };
  if (action === 'subtitle') return { endpoint: '/api/batch/subtitle', payload: { ...base, preset: 'default' } };
  if (action === 'hook') return { endpoint: '/api/batch/hook', payload: { ...base, preset: 'default' } };
  if (action === 'publish') {
    return {
      endpoint: '/api/batch/publish',
      payload: {
        ...base,
        api_key: uploadPostKey,
        user_id: uploadUserId,
        platforms: ['tiktok', 'instagram', 'youtube'],
        schedule_at: scheduleAt,
      },
    };
  }
  throw new Error(`Unknown action: ${action}`);
}
