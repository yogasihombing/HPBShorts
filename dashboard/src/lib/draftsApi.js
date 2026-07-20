import { getApiUrl } from '../config';

export async function listDrafts() {
  const res = await fetch(getApiUrl('/api/drafts?limit=20&offset=0'));
  if (!res.ok) throw new Error(await res.text());
  const data = await res.json();
  return Array.isArray(data.drafts) ? data.drafts : [];
}

export async function loadDraftById(draftId) {
  const res = await fetch(getApiUrl(`/api/drafts/${draftId}`));
  if (!res.ok) {
    let detail = await res.text();
    try {
      const parsed = JSON.parse(detail);
      detail = parsed?.detail || detail;
    } catch (_) {
      // Keep raw text when response is not JSON.
    }
    throw new Error(String(detail || 'Gagal membuka draft'));
  }

  const data = await res.json();
  let finalData = data;

  // Fallback: some legacy states can return partial draft payloads.
  // Hydrate from status endpoint so UI still opens draft reliably.
  const hasClips = Array.isArray(data?.result?.clips) && data.result.clips.length > 0;
  if (!hasClips) {
    try {
      const sres = await fetch(getApiUrl(`/api/status/${draftId}`));
      if (sres.ok) {
        const sdata = await sres.json();
        finalData = {
          ...data,
          ...sdata,
          job_id: sdata.job_id || data.job_id || draftId,
          result: sdata.result || data.result,
          logs: Array.isArray(sdata.logs) ? sdata.logs : data.logs,
          status: sdata.status || data.status,
          stage: sdata.stage || data.stage,
          progress_pct: sdata.progress_pct ?? data.progress_pct,
          rendered_clips: sdata.rendered_clips ?? data.rendered_clips,
          total_clips: sdata.total_clips ?? data.total_clips,
          eta_seconds: sdata.eta_seconds ?? data.eta_seconds,
          source_url: sdata.source_url || data.source_url,
        };
      }
    } catch (_) {
      // Ignore fallback failures; we'll still try to open with draft payload.
    }
  }

  return finalData;
}
