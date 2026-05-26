import React, { useState } from 'react';
import { getApiUrl } from '../config';

export default function AdminAiVideoJobsPanel() {
  const [apiKey, setApiKey] = useState('');
  const [jobs, setJobs] = useState([]);
  const [error, setError] = useState('');

  const loadJobs = async () => {
    try {
      setError('');
      const res = await fetch(getApiUrl('/api/admin/ai-video/jobs?limit=20'), {
        headers: { 'X-Admin-Api-Key': apiKey },
      });
      if (!res.ok) {
        const t = await res.text();
        throw new Error(t || 'Gagal memuat job admin');
      }
      const data = await res.json();
      setJobs(data.jobs || []);
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <div className="glass-panel p-4 space-y-3">
      <h3 className="text-white font-semibold">Admin AI Video Jobs</h3>
      <div className="flex gap-2">
        <input value={apiKey} onChange={(e) => setApiKey(e.target.value)} placeholder="X-Admin-Api-Key" className="input-field" />
        <button onClick={loadJobs} className="btn-primary">Load</button>
      </div>
      {error && <p className="text-sm text-red-300">{error}</p>}
      <div className="space-y-2 max-h-72 overflow-auto custom-scrollbar">
        {jobs.map((j) => (
          <div key={j.jobId} className="p-2 rounded border border-white/10 bg-white/5 text-xs text-zinc-200">
            <p>{j.jobId}</p>
            <p>{j.status}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
