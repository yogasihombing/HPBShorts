import React from 'react';
import { History, Youtube, Instagram } from 'lucide-react';
import MediaInput from './MediaInput';

const TikTokIcon = ({ size = 16, className = "" }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" className={className}>
    <path d="M19.589 6.686a4.793 4.793 0 0 1-3.77-4.245V2h-3.445v13.672a2.896 2.896 0 0 1-5.201 1.743l-.002-.001.002.001a2.895 2.895 0 0 1 3.183-4.51v-3.5a6.329 6.329 0 0 0-5.394 10.692 6.33 6.33 0 0 0 10.857-4.424V8.687a8.182 8.182 0 0 0 4.773 1.526V6.79a4.831 4.831 0 0 1-1.003-.104z" />
  </svg>
);

export default function DashboardIdleScreen({
  showDraftsPanel,
  fetchDrafts,
  draftsLoading,
  draftsError,
  drafts,
  loadDraft,
  handleProcess,
  status,
}) {
  return (
    <div className="h-full flex flex-col items-center justify-center p-6 animate-[fadeIn_0.3s_ease-out]">
      <div className="max-w-xl w-full text-center space-y-8">
        {showDraftsPanel && (
          <div className="glass-panel p-4 text-left space-y-2">
            <div className="flex items-center justify-between">
              <p className="text-sm font-semibold text-white flex items-center gap-2">
                <History size={15} /> Draft Terakhir
              </p>
              <button onClick={fetchDrafts} className="text-xs text-zinc-400 hover:text-white">
                Refresh
              </button>
            </div>
            {draftsLoading && <p className="text-xs text-zinc-500">Memuat draft...</p>}
            {draftsError && <p className="text-xs text-red-400">{draftsError}</p>}
            {!draftsLoading && !draftsError && drafts.length === 0 && (
              <p className="text-xs text-zinc-500">Belum ada draft.</p>
            )}
            {!draftsLoading && drafts.length > 0 && (
              <div className="space-y-1 max-h-44 overflow-y-auto custom-scrollbar">
                {drafts.slice(0, 8).map((d) => (
                  <button
                    key={d.job_id}
                    onClick={() => loadDraft(d.job_id)}
                    className="w-full text-left px-3 py-2 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 transition-colors"
                  >
                    <p className="text-sm text-zinc-200 truncate">{d.title || `Draft ${String(d.job_id || '').slice(0, 8)}`}</p>
                    <p className="text-[11px] text-zinc-500">{d.clip_count || 0} klip • {d.status || '-'}</p>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        <div className="space-y-4">
          <h1 className="text-4xl md:text-5xl font-black bg-gradient-to-b from-white to-white/60 bg-clip-text text-transparent">
            Buat Shorts Viral
          </h1>
          <p className="text-zinc-400 text-lg">
            Taruh video long-form Anda di bawah untuk langsung membuat klip viral dengan AI.
          </p>
        </div>

        <MediaInput onProcess={handleProcess} isProcessing={status === 'processing'} />

        <div className="flex items-center justify-center gap-8 text-zinc-500 text-sm">
          <span className="flex items-center gap-2"><Youtube size={16} /> YouTube</span>
          <span className="flex items-center gap-2"><Instagram size={16} /> Instagram</span>
          <span className="flex items-center gap-2"><TikTokIcon size={16} /> TikTok</span>
        </div>
      </div>
    </div>
  );
}
