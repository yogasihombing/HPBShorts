import { useCallback, useEffect, useRef, useState } from 'react';
import { getApiUrl } from '../../../config';
import { generateAiVideo, getAiVideoStatus, retryAiVideoJob } from '../api/aiVideoApi';

export const useAiVideoGeneration = ({ loadHistory, loadUsage }) => {
  const [job, setJob] = useState(null);
  const [status, setStatus] = useState('idle');
  const [error, setError] = useState('');
  const [errorCode, setErrorCode] = useState('');
  const timerRef = useRef(null);

  const stopPolling = useCallback(() => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const pollStatus = useCallback(async (jobId) => {
    try {
      const data = await getAiVideoStatus(jobId);
      setJob(data);
      setStatus(data.status);
      if (data.status === 'failed' && data.errorMessage) {
        setError(data.errorMessage);
        setErrorCode(data.errorCode || '');
      }
      if (data.status === 'completed' || data.status === 'failed') {
        stopPolling();
        await loadHistory();
      }
    } catch (e) {
      stopPolling();
      setError(e.message || 'Gagal mengecek status video');
      setErrorCode('provider_unknown_error');
      setStatus('failed');
    }
  }, [loadHistory, stopPolling]);

  const startPolling = useCallback((jobId) => {
    stopPolling();
    timerRef.current = setInterval(() => pollStatus(jobId), 5000);
  }, [pollStatus, stopPolling]);

  const handleGenerate = useCallback(async ({ prompt, style, aspectRatio, duration, resolution, withAudio }) => {
    setError('');
    setErrorCode('');
    setStatus('queued');
    setJob(null);

    try {
      const data = await generateAiVideo({ prompt, style, aspectRatio, duration, resolution, withAudio });
      setStatus(data.status);
      await pollStatus(data.jobId);
      startPolling(data.jobId);
      await loadUsage();
    } catch (e) {
      setStatus('failed');
      setError(e.message || 'Gagal membuat video');
      setErrorCode(e.errorCode || '');
    }
  }, [loadUsage, pollStatus, startPolling]);

  const handleRetryJob = useCallback(async (targetJobId) => {
    try {
      setError('');
      setErrorCode('');
      const data = await retryAiVideoJob(targetJobId);
      setStatus(data.status);
      await pollStatus(data.jobId);
      startPolling(data.jobId);
      await loadUsage();
      await loadHistory();
    } catch (e) {
      setError(e.message || 'Gagal retry job');
      setErrorCode(e.errorCode || '');
    }
  }, [loadHistory, loadUsage, pollStatus, startPolling]);

  const handleDownload = useCallback((item = job) => {
    if (!item?.videoUrl) return;
    const a = document.createElement('a');
    a.href = getApiUrl(item.videoUrl);
    a.download = `ai-video-${item.jobId || Date.now()}.mp4`;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }, [job]);

  const handleShare = useCallback(async (prompt) => {
    if (!job?.videoUrl) return;
    const absolute = `${window.location.origin}${getApiUrl(job.videoUrl)}`;
    try {
      if (navigator.share) {
        await navigator.share({ title: 'Generate Video AI', text: prompt.slice(0, 120), url: absolute });
      } else {
        await navigator.clipboard.writeText(absolute);
      }
    } catch {
      // ignore
    }
  }, [job]);

  useEffect(() => () => stopPolling(), [stopPolling]);

  return {
    job,
    setJob,
    status,
    error,
    errorCode,
    setError,
    setErrorCode,
    handleGenerate,
    handleRetryJob,
    handleDownload,
    handleShare,
  };
};
