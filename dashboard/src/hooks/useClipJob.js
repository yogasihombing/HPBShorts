import { useState, useEffect, useRef } from 'react';
import { getApiUrl } from '../config';
import { getQaStatus } from '../lib/qualityGate';

const SESSION_KEY = 'hpb_session';
const SESSION_MAX_AGE = 3600000;

export const pollJob = async (jobId) => {
  const res = await fetch(getApiUrl(`/api/status/${jobId}`));
  if (!res.ok) throw new Error('Status check failed');
  return res.json();
};

const parseAdvancedProgress = (logs = []) => {
  const normalized = Array.isArray(logs) ? logs.map((l) => String(l || '')) : [];
  const latest = normalized.length ? normalized[normalized.length - 1] : '';

  let downloadPct = null;
  for (let i = normalized.length - 1; i >= 0; i -= 1) {
    const m = normalized[i].match(/\[download\]\s+([0-9]+(?:\.[0-9]+)?)%/i);
    if (m) { downloadPct = Number(m[1]); break; }
  }
  let transcribePct = null;
  for (let i = normalized.length - 1; i >= 0; i -= 1) {
    const m = normalized[i].match(/transcrib(?:e|ing).{0,40}?([0-9]+(?:\.[0-9]+)?)%/i);
    if (m) { transcribePct = Number(m[1]); break; }
  }
  let renderCurrent = null;
  let renderTotal = null;
  for (let i = normalized.length - 1; i >= 0; i -= 1) {
    const m = normalized[i].match(/(?:render|clip).{0,20}?([0-9]+)\s*\/\s*([0-9]+)/i);
    if (m) { renderCurrent = Number(m[1]); renderTotal = Number(m[2]); break; }
  }
  const taskLabel = (() => {
    if (/download/i.test(latest)) return 'Mengunduh video sumber';
    if (/transcrib|whisper/i.test(latest)) return 'Menyalin audio (transkripsi)';
    if (/analyz|gemini|moment/i.test(latest)) return 'Menganalisis momen viral';
    if (/render|ffmpeg|clip/i.test(latest)) return 'Merender klip';
    if (!latest) return 'Menunggu log proses';
    return latest;
  })();
  return { latest, taskLabel, downloadPct, transcribePct, renderCurrent, renderTotal };
};

export default function useClipJob({ uploadPostKey, uploadUserId }) {
  const [jobId, setJobId] = useState(null);
  const [status, setStatus] = useState('idle');
  const [results, setResults] = useState(null);
  const [logs, setLogs] = useState([]);
  const [logsVisible, setLogsVisible] = useState(true);
  const [processingMedia, setProcessingMedia] = useState(null);
  const [jobMeta, setJobMeta] = useState({
    progress_pct: 0, stage: 'queued', rendered_clips: 0,
    total_clips: null, eta_seconds: null, provider: null, provider_model: null,
    source_url: null,
  });
  const [advancedProgress, setAdvancedProgress] = useState({
    latest: '', taskLabel: 'Menunggu log proses',
    downloadPct: null, transcribePct: null, renderCurrent: null, renderTotal: null,
  });
  const [selectedResultClips, setSelectedResultClips] = useState({});
  const [batchActionLoading, setBatchActionLoading] = useState(false);
  const [batchActionMessage, setBatchActionMessage] = useState('');
  const [rerankLoading, setRerankLoading] = useState(false);
  const [sessionRecovered, setSessionRecovered] = useState(false);

  const wsRef = useRef(null);
  const [wsConnected, setWsConnected] = useState(null); // null=attempting, true=connected, false=failed
  const applyJobDataRef = useRef(null);

  // Keep ref fresh every render so WS/polling handlers always see latest state setters.
  applyJobDataRef.current = (data) => {
    if (data.result) setResults(data.result);
    setJobMeta({
      progress_pct: Number(data.progress_pct || 0),
      stage: data.stage || 'unknown',
      rendered_clips: Number(data.rendered_clips || 0),
      total_clips: data.total_clips ?? null,
      eta_seconds: data.eta_seconds ?? null,
      provider: data.provider || null,
      provider_model: data.provider_model || data.providerModel || null,
      source_url: data.source_url || null,
    });
    if (data.status === 'completed') {
      setStatus('complete');
    } else if (data.status === 'failed') {
      setStatus('error');
      const errorMsg = data.error || (data.logs?.length ? data.logs[data.logs.length - 1] : 'Process failed');
      setLogs((prev) => [...prev, 'Error: ' + errorMsg]);
    } else if (data.status === 'paused') {
      setStatus('paused');
      const incomingLogs = Array.isArray(data.logs) ? data.logs : [];
      const safeLogs = incomingLogs.length > 0
        ? incomingLogs
        : [`Job dijeda pada stage ${data.stage || 'unknown'}.`];
      setLogs(safeLogs);
      setAdvancedProgress(parseAdvancedProgress(safeLogs));
    } else {
      const incomingLogs = Array.isArray(data.logs) ? data.logs : [];
      const fallbackLogs = incomingLogs.length > 0
        ? incomingLogs
        : [`Stage: ${data.stage || 'queued'} • Progress: ${Math.round(Number(data.progress_pct || 0))}%`];
      setLogs(fallbackLogs);
      setAdvancedProgress(parseAdvancedProgress(fallbackLogs));
    }
  };

  // Session recovery: restore on mount
  useEffect(() => {
    try {
      const saved = localStorage.getItem(SESSION_KEY);
      if (!saved) return;
      const session = JSON.parse(saved);
      if (Date.now() - session.timestamp > SESSION_MAX_AGE) {
        localStorage.removeItem(SESSION_KEY);
        return;
      }
      if (session.jobId && session.status && session.status !== 'idle') {
        setJobId(session.jobId);
        setResults(session.results || null);
        if (Array.isArray(session.logs)) setLogs(session.logs);
        if (session.jobMeta) setJobMeta(session.jobMeta);
        if (session.advancedProgress) setAdvancedProgress(session.advancedProgress);
        if (session.processingMedia) setProcessingMedia(session.processingMedia);
        setStatus(session.status === 'processing' ? 'processing' : session.status);
        setSessionRecovered(true);
        setTimeout(() => setSessionRecovered(false), 5000);
      }
    } catch (_) {
      localStorage.removeItem(SESSION_KEY);
    }
  }, []);

  // Session recovery: save on state changes
  useEffect(() => {
    if (status === 'idle') {
      localStorage.removeItem(SESSION_KEY);
      return;
    }
    try {
      localStorage.setItem(SESSION_KEY, JSON.stringify({
        jobId, status, results, logs, advancedProgress,
        processingMedia: processingMedia?.type === 'url' ? processingMedia : null,
        jobMeta,
        timestamp: Date.now(),
      }));
    } catch (_) { /* localStorage full — ignore */ }
  }, [jobId, status, results, logs, advancedProgress, jobMeta]); // eslint-disable-line react-hooks/exhaustive-deps

  // WebSocket realtime status — falls back to HTTP polling if connection fails
  useEffect(() => {
    if (!jobId) return;
    setWsConnected(null);
    let intentionalClose = false;
    const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${wsProtocol}//${window.location.host}/api/ws/job/${jobId}`;
    let ws;
    try {
      ws = new WebSocket(wsUrl);
    } catch (_) {
      setWsConnected(false);
      return;
    }
    wsRef.current = ws;
    ws.onopen = () => setWsConnected(true);
    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.error) return;
        applyJobDataRef.current?.(data);
        if (data.status === 'completed' || data.status === 'failed' || data.status === 'paused') {
          intentionalClose = true;
          ws.close(1000);
        }
      } catch (_) { void _; }
    };
    ws.onerror = () => {
      if (!intentionalClose) setWsConnected(false);
    };
    ws.onclose = (event) => {
      wsRef.current = null;
      if (!intentionalClose && event.code !== 1000) setWsConnected(false);
    };
    return () => {
      intentionalClose = true;
      if (wsRef.current) {
        wsRef.current.close(1000);
        wsRef.current = null;
      }
    };
  }, [jobId]);

  // Polling fallback — active only when WebSocket is not connected
  useEffect(() => {
    let interval;
    if (wsConnected !== false) return () => {};
    if ((status === 'processing' || status === 'complete') && jobId) {
      interval = setInterval(async () => {
        try {
          const data = await pollJob(jobId);
          applyJobDataRef.current?.(data);
          if (data.status === 'completed' || data.status === 'failed' || data.status === 'paused') {
            clearInterval(interval);
          }
        } catch (e) {
          console.error('Polling error', e);
          setLogs((prev) => {
            const msg = `Polling status gagal: ${e.message || 'unknown error'}`;
            if (prev[prev.length - 1] === msg) return prev;
            return [...prev, msg];
          });
        }
      }, 5000);
    }
    return () => clearInterval(interval);
  }, [status, jobId, wsConnected]);

  const toggleResultClipSelect = (clipIndex) => {
    const key = `clip_${clipIndex + 1}`;
    setSelectedResultClips((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const runResultBatchAction = async (action) => {
    const clipIds = Object.entries(selectedResultClips).filter(([, v]) => v).map(([k]) => k);
    if (!jobId || clipIds.length === 0) return;
    if (action === 'publish' || action === 'schedule') {
      const blocked = clipIds.some((id) => {
        const idx = Number(String(id).replace('clip_', '')) - 1;
        const clip = results?.clips?.[idx];
        return getQaStatus(clip) === 'blocked';
      });
      if (blocked) {
        setBatchActionMessage('Sebagian clip QA status blocked. Perbaiki dulu sebelum publish.');
        return;
      }
    }
    setBatchActionLoading(true);
    setBatchActionMessage('');
    try {
      let endpoint = '';
      let payload = { job_id: jobId, clip_ids: clipIds };
      if (action === 'approve') {
        endpoint = '/api/batch/approve';
        payload.approved = true;
      } else if (action === 'subtitle') {
        endpoint = '/api/batch/subtitle';
        payload.preset = 'default';
      } else if (action === 'hook') {
        endpoint = '/api/batch/hook';
        payload.preset = 'default';
      } else if (action === 'publish') {
        endpoint = '/api/batch/publish';
        payload.api_key = uploadPostKey;
        payload.user_id = uploadUserId;
        payload.platforms = ['tiktok', 'instagram', 'youtube'];
        payload.schedule_at = null;
      } else if (action === 'schedule') {
        endpoint = '/api/batch/publish';
        payload.api_key = uploadPostKey;
        payload.user_id = uploadUserId;
        payload.platforms = ['tiktok', 'instagram', 'youtube'];
        payload.schedule_at = new Date(Date.now() + 3600000).toISOString();
      }
      const res = await fetch(getApiUrl(endpoint), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data?.detail || 'Batch action gagal');
      const summary = data?.summary || {};
      setBatchActionMessage(`Sukses ${summary.success || 0} • Gagal ${summary.failed || 0} • Skip ${summary.skipped || 0}`);
      setSelectedResultClips({});
      if (jobId) {
        const refreshed = await pollJob(jobId);
        if (refreshed?.result?.clips) setResults((prev) => ({ ...(prev || {}), clips: refreshed.result.clips }));
      }
    } catch (e) {
      setBatchActionMessage(`Gagal: ${e.message}`);
    } finally {
      setBatchActionLoading(false);
    }
  };

  const rerankCandidates = async () => {
    if (!jobId) return;
    setRerankLoading(true);
    setBatchActionMessage('');
    try {
      const res = await fetch(getApiUrl(`/api/process/${jobId}/rerank`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ clip_mode: 'quality_first' }),
      });
      if (!res.ok) {
        const raw = await res.text();
        let detail = raw;
        try { detail = JSON.parse(raw)?.detail || raw; } catch (parseErr) { void parseErr; }
        throw new Error(detail || 'Gagal rerank kandidat');
      }
      const data = await res.json();
      const clips = data?.result?.clips || [];
      const fallbackCount = data?.result?.fallback_clips?.length || 0;
      if (data?.result?.clips) setResults((prev) => ({ ...(prev || {}), clips, fallbackClips: data.result.fallback_clips || [] }));
      if (clips.length === 0) {
        setBatchActionMessage(
          fallbackCount > 0
            ? `0 klip lolos quality gate (skor ≥ 60). ${fallbackCount} klip skor rendah tersedia di fallback, video ini kurang cocok untuk short-form.`
            : 'Tidak ada klip kandidat sama sekali untuk video ini.'
        );
      } else {
        setBatchActionMessage('Kandidat berhasil di-generate ulang (tanpa render ulang).');
      }
    } catch (e) {
      setBatchActionMessage(String(e?.message || 'Gagal rerank kandidat'));
    } finally {
      setRerankLoading(false);
    }
  };

  return {
    jobId, setJobId,
    status, setStatus,
    results, setResults,
    logs, setLogs,
    logsVisible, setLogsVisible,
    processingMedia, setProcessingMedia,
    jobMeta, setJobMeta,
    advancedProgress, setAdvancedProgress,
    selectedResultClips, setSelectedResultClips,
    batchActionLoading, setBatchActionLoading,
    batchActionMessage, setBatchActionMessage,
    rerankLoading,
    sessionRecovered, setSessionRecovered,
    parseAdvancedProgress,
    toggleResultClipSelect,
    runResultBatchAction,
    rerankCandidates,
    SESSION_KEY,
  };
}
