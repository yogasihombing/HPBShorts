import { getApiUrl } from '../../../config';

export const generateAiVideo = async (payload) => {
  const res = await fetch(getApiUrl('/api/ai-video/generate'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    let detail = 'Gagal membuat video';
    let errorCode = '';
    try {
      const data = await res.json();
      detail = data.message || data.detail || detail;
      errorCode = data.errorCode || '';
    } catch {
      // ignore
    }
    errorCode = res.headers.get('X-Error-Code') || '';
    const err = new Error(detail);
    err.errorCode = errorCode;
    throw err;
  }
  return res.json();
};

export const getAiVideoStatus = async (jobId) => {
  const res = await fetch(getApiUrl(`/api/ai-video/status/${jobId}`));
  if (!res.ok) {
    throw new Error('Status check failed');
  }
  return res.json();
};

export const getAiVideoHistory = async (limit = 20) => {
  const res = await fetch(getApiUrl(`/api/ai-video/history?limit=${limit}`));
  if (!res.ok) {
    throw new Error('History load failed');
  }
  return res.json();
};

export const getAiVideoUsage = async () => {
  const res = await fetch(getApiUrl('/api/ai-video/usage'));
  if (!res.ok) {
    throw new Error('Usage load failed');
  }
  return res.json();
};

export const retryAiVideoJob = async (jobId) => {
  const res = await fetch(getApiUrl(`/api/ai-video/jobs/${jobId}/retry`), { method: 'POST' });
  if (!res.ok) {
    let detail = 'Gagal retry job';
    let errorCode = '';
    try {
      const data = await res.json();
      detail = data.detail || detail;
      errorCode = data.errorCode || '';
    } catch {
      // ignore
    }
    const err = new Error(detail);
    err.errorCode = errorCode;
    throw err;
  }
  return res.json();
};
