import { getApiUrl } from '../config';

export async function startJob(data, { aiProvider, apiKey, openaiKey, qwenKey }) {
  const providerKey = aiProvider === 'gemini' ? apiKey : aiProvider === 'openai' ? openaiKey : qwenKey;
  const headers = { 'X-AI-Provider': aiProvider };
  if (aiProvider === 'gemini' && providerKey) headers['X-Gemini-Key'] = providerKey;
  if (aiProvider === 'openai' && providerKey) headers['X-OpenAI-Key'] = providerKey;
  if (aiProvider === 'qwen' && providerKey) headers['X-Qwen-Key'] = providerKey;

  let body;
  if (data.type === 'url') {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify({ url: data.payload, acknowledged: !!data.acknowledged });
  } else {
    const formData = new FormData();
    formData.append('file', data.payload);
    formData.append('acknowledged', data.acknowledged ? 'true' : 'false');
    body = formData;
  }

  const res = await fetch(getApiUrl('/api/process'), {
    method: 'POST',
    headers: data.type === 'url' ? headers : { ...headers },
    body,
  });

  if (!res.ok) {
    const errText = await res.text();
    if (res.status === 413 || /request entity too large|file too large/i.test(errText)) {
      throw new Error('File terlalu besar untuk diunggah. Kompres video atau naikkan MAX_FILE_SIZE_MB dan client_max_body_size.');
    }
    throw new Error(errText);
  }
  return res.json();
}

export async function pauseJob(jobId) {
  const res = await fetch(getApiUrl(`/api/job/${jobId}/stop`), { method: 'POST' });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function resumeJob(jobId, { aiProvider, apiKey, openaiKey, qwenKey }) {
  const providerKey = aiProvider === 'gemini' ? apiKey : aiProvider === 'openai' ? openaiKey : qwenKey;
  const res = await fetch(getApiUrl(`/api/job/${jobId}/resume`), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      provider: aiProvider,
      ...(aiProvider === 'gemini' ? { gemini_key: providerKey } : {}),
      ...(aiProvider === 'openai' ? { openai_key: providerKey } : {}),
      ...(aiProvider === 'qwen' ? { qwen_key: providerKey } : {}),
    }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function deleteJob(jobId) {
  const res = await fetch(getApiUrl(`/api/job/${jobId}`), { method: 'DELETE' });
  if (!res.ok) throw new Error(await res.text());
}
