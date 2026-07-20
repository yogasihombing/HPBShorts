import React from 'react';
import { Activity, Terminal, Sparkles, Calendar, ChevronDown, Download } from 'lucide-react';
import ResultCard from './ResultCard';
import ProcessingAnimation from './ProcessingAnimation';
import { getApiUrl } from '../config';

export default function DashboardJobScreen({
  status, jobId, jobMeta, advancedProgress,
  processingMedia, logs, logsVisible, setLogsVisible,
  results, rerankCandidates, rerankLoading,
  selectedResultClips, toggleResultClipSelect, runResultBatchAction,
  batchActionLoading, batchActionMessage,
  uploadPostKey, uploadUserId, apiKey, serverKeys, elevenLabsKey, aiProvider,
  handleClipPlay, handleClipPause,
  syncedTime, isSyncedPlaying, syncTrigger,
  setShowScheduleWeek,
}) {
  return (
    <div className="h-full flex flex-col md:flex-row animate-[fadeIn_0.3s_ease-out]">

      {/* Left Panel: Preview & Status */}
      <div className={`${status === 'complete' ? 'w-full md:w-[30%] lg:w-[25%]' : 'w-full md:w-[55%] lg:w-[60%]'} h-full flex flex-col border-r border-white/5 bg-black/20 p-6 overflow-y-auto custom-scrollbar transition-all duration-700 ease-in-out`}>
        <div className="mb-6 flex items-center justify-between">
          <h2 className="text-lg font-semibold flex items-center gap-2">
            <Activity className={`text-primary ${status === 'processing' ? 'animate-pulse' : ''}`} size={20} />
            Analisis Langsung
          </h2>
          <span className={`text-xs px-2 py-1 rounded-full border ${
            status === 'processing' ? 'bg-primary/10 border-primary/20 text-primary' :
            status === 'paused' ? 'bg-amber-500/10 border-amber-500/20 text-amber-400' :
            status === 'complete' ? 'bg-green-500/10 border-green-500/20 text-green-400' :
            'bg-red-500/10 border-red-500/20 text-red-400'
          }`}>
            {status.toUpperCase()}
          </span>
        </div>

        {(status === 'processing' || status === 'paused') && (
          <div className="mb-4 rounded-xl border border-white/10 bg-white/5 p-3 text-xs text-zinc-300 space-y-1">
            <p>Progress: <b className="text-white">{Math.round(Number(jobMeta.progress_pct || 0))}%</b></p>
            <div className="h-2 w-full rounded-full bg-white/10 overflow-hidden mt-1 mb-2">
              <div
                className="h-full bg-primary transition-all duration-500"
                style={{ width: `${Math.max(0, Math.min(100, Number(jobMeta.progress_pct || 0)))}%` }}
              />
            </div>
            <p>Stage: <b className="text-white">{jobMeta.stage || '-'}</b></p>
            <p>Klip render: <b className="text-white">{jobMeta.rendered_clips || 0}/{jobMeta.total_clips ?? '-'}</b></p>
            <p>Tugas aktif: <b className="text-white">{advancedProgress.taskLabel}</b></p>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-2">
              <div className="rounded-lg border border-white/10 bg-black/20 px-2 py-1">
                <p className="text-[10px] text-zinc-500 uppercase">Download</p>
                <p className="text-xs text-white font-semibold">{advancedProgress.downloadPct == null ? '-' : `${Math.round(advancedProgress.downloadPct)}%`}</p>
              </div>
              <div className="rounded-lg border border-white/10 bg-black/20 px-2 py-1">
                <p className="text-[10px] text-zinc-500 uppercase">Transkrip</p>
                <p className="text-xs text-white font-semibold">{advancedProgress.transcribePct == null ? '-' : `${Math.round(advancedProgress.transcribePct)}%`}</p>
              </div>
              <div className="rounded-lg border border-white/10 bg-black/20 px-2 py-1">
                <p className="text-[10px] text-zinc-500 uppercase">Render</p>
                <p className="text-xs text-white font-semibold">{advancedProgress.renderCurrent == null || advancedProgress.renderTotal == null ? '-' : `${advancedProgress.renderCurrent}/${advancedProgress.renderTotal}`}</p>
              </div>
            </div>
          </div>
        )}

        {processingMedia && (
          <ProcessingAnimation
            media={processingMedia}
            isComplete={status === 'complete'}
            isJobPaused={status === 'paused'}
            syncedTime={syncedTime}
            isSyncedPlaying={isSyncedPlaying}
            syncTrigger={syncTrigger}
            aiProvider={jobMeta.provider || aiProvider}
            aiModel={jobMeta.provider_model || null}
          />
        )}

        <div className={`bg-[#0c0c0e] rounded-xl border border-white/10 overflow-hidden flex flex-col transition-all duration-500 ${status === 'complete' ? 'h-32 min-h-0 opacity-50 hover:opacity-100' : 'flex-1 min-h-[200px]'}`}>
          <div className="px-4 py-2 border-b border-white/5 flex items-center justify-between bg-white/5 shrink-0">
            <span className="text-xs font-mono text-zinc-400 flex items-center gap-2">
              <Terminal size={12} /> Log Sistem
            </span>
            <button onClick={() => setLogsVisible(!logsVisible)} className="text-zinc-500 hover:text-white transition-colors">
              {logsVisible ? <ChevronDown size={14} /> : <ChevronDown size={14} className="rotate-180" />}
            </button>
          </div>
          {logsVisible && (
            <div className="flex-1 p-4 overflow-y-auto font-mono text-xs space-y-1.5 custom-scrollbar text-zinc-400">
              {logs.map((log, i) => (
                <div key={i} className={`flex gap-2 ${log.toLowerCase().includes('error') ? 'text-red-400' : 'text-zinc-400'}`}>
                  <span className="text-zinc-700 shrink-0">{new Date().toLocaleTimeString()}</span>
                  <span>{log}</span>
                </div>
              ))}
              {status === 'processing' && <div className="animate-pulse text-primary/70">_</div>}
            </div>
          )}
        </div>
      </div>

      {/* Right Panel: Results Grid */}
      <div className={`${status === 'complete' ? 'w-full md:w-[70%] lg:w-[75%]' : 'w-full md:w-[45%] lg:w-[40%]'} h-full flex flex-col bg-background p-6 transition-all duration-700 ease-in-out`}>
        <h2 className="text-lg font-semibold mb-6 flex items-center gap-2 shrink-0">
          <Sparkles className="text-yellow-400" size={20} />
          Shorts Hasil Generate
          {results?.clips?.length > 0 && (
            <span className="text-xs bg-white/10 text-white px-2 py-0.5 rounded-full ml-auto">
              {Math.min(results.clips.length, 4)} / {results.clips.length} Clips
            </span>
          )}
          {status === 'complete' && jobId && jobMeta.source_url && (
            <a
              href={getApiUrl(`/api/source-video/download/${encodeURIComponent(jobId)}`)}
              className="ml-2 flex items-center gap-1.5 px-3 py-1.5 bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/40 text-emerald-200 rounded-full text-xs font-bold transition-all"
              title="Unduh video YouTube penuh"
            >
              <Download size={14} />
              Unduh Video Full
            </a>
          )}
          {results?.cost_analysis && (
            <span className="text-xs bg-green-500/10 border border-green-500/20 text-green-400 px-2 py-0.5 rounded-full ml-2" title={`Input: ${results.cost_analysis.input_tokens} | Output: ${results.cost_analysis.output_tokens}`}>
              ${results.cost_analysis.total_cost.toFixed(5)}
            </span>
          )}
          {results?.clips?.length > 1 && status === 'complete' && (
            <button
              onClick={() => setShowScheduleWeek(true)}
              className="ml-auto flex items-center gap-1.5 px-3 py-1.5 bg-gradient-to-r from-purple-500/20 to-indigo-500/20 hover:from-purple-500/30 hover:to-indigo-500/30 border border-purple-500/30 text-purple-300 hover:text-purple-200 rounded-full text-xs font-bold transition-all"
            >
              <Calendar size={14} />
              Jadwalkan Mingguan
            </button>
          )}
          {results?.clips?.length > 0 && status === 'complete' && (
            <button
              onClick={rerankCandidates}
              disabled={rerankLoading}
              className="ml-2 flex items-center gap-1.5 px-3 py-1.5 bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/40 text-cyan-200 rounded-full text-xs font-bold transition-all disabled:opacity-60"
            >
              {rerankLoading ? 'Re-ranking...' : 'Re-generate Candidates (Top Score 4)'}
            </button>
          )}
        </h2>

        <div className="flex-1 overflow-y-auto custom-scrollbar p-1">
          {results && results.clips && results.clips.length > 0 ? (
            <>
              <div className="mb-3 rounded-lg border border-cyan-500/20 bg-cyan-500/5 px-3 py-2 text-[11px] text-cyan-100">
                SOP Default: selesai generate → rerank quality_first → pilih top score 4 → QA wajib → publish hanya clip passed/warning.
              </div>
              {Object.values(selectedResultClips).some(Boolean) && (
                <div className="mb-4 rounded-xl border border-white/10 bg-white/5 p-3 flex flex-wrap items-center gap-2">
                  <span className="text-xs text-zinc-300">{Object.values(selectedResultClips).filter(Boolean).length} clip terpilih</span>
                  <button onClick={() => runResultBatchAction('approve')} disabled={batchActionLoading} className="px-2.5 py-1 text-xs rounded bg-emerald-500/20 text-emerald-200 border border-emerald-500/40">Approve selected</button>
                  <button onClick={() => runResultBatchAction('subtitle')} disabled={batchActionLoading} className="px-2.5 py-1 text-xs rounded bg-yellow-500/20 text-yellow-200 border border-yellow-500/40">Apply subtitle</button>
                  <button onClick={() => runResultBatchAction('hook')} disabled={batchActionLoading} className="px-2.5 py-1 text-xs rounded bg-orange-500/20 text-orange-200 border border-orange-500/40">Apply hook</button>
                  <button onClick={() => runResultBatchAction('publish')} disabled={batchActionLoading || !uploadPostKey || !uploadUserId} className="px-2.5 py-1 text-xs rounded bg-blue-500/20 text-blue-200 border border-blue-500/40">Publish selected (QA only)</button>
                  <button onClick={() => runResultBatchAction('schedule')} disabled={batchActionLoading || !uploadPostKey || !uploadUserId} className="px-2.5 py-1 text-xs rounded bg-purple-500/20 text-purple-200 border border-purple-500/40">Schedule selected</button>
                  {batchActionMessage && <span className="text-xs text-zinc-400">{batchActionMessage}</span>}
                </div>
              )}
              <div className={`grid gap-4 pb-10 ${status === 'complete' ? 'grid-cols-1 xl:grid-cols-2' : 'grid-cols-1'}`}>
                {[...results.clips]
                  .map((clip, i) => ({ clip, originalIndex: i }))
                  .sort((a, b) => {
                    const sa = Number(a.clip?.score_breakdown?.total_score ?? a.clip?.viral_score ?? 0);
                    const sb = Number(b.clip?.score_breakdown?.total_score ?? b.clip?.viral_score ?? 0);
                    return sb - sa;
                  })
                  .slice(0, 4)
                  .map(({ clip, originalIndex }) => (
                    <ResultCard
                      key={clip.id || clip.output_path || `${originalIndex}-${clip.start}-${clip.end}`}
                      clip={clip}
                      index={originalIndex}
                      jobId={jobId}
                      uploadPostKey={uploadPostKey}
                      uploadUserId={uploadUserId}
                      geminiApiKey={apiKey}
                      serverGeminiKeyAvailable={serverKeys.gemini}
                      elevenLabsKey={elevenLabsKey}
                      onPlay={(time) => handleClipPlay(time)}
                      onPause={handleClipPause}
                      selected={!!selectedResultClips[`clip_${originalIndex + 1}`]}
                      onToggleSelect={toggleResultClipSelect}
                    />
                  ))}
              </div>
            </>
          ) : (
            status === 'processing' ? (
              <div className="h-full flex flex-col items-center justify-center text-zinc-500 space-y-4 opacity-50">
                <div className="w-12 h-12 rounded-full border-2 border-zinc-800 border-t-primary animate-spin" />
                <p className="text-sm">Menunggu klip...</p>
              </div>
            ) : status === 'error' ? (
              <div className="h-full flex flex-col items-center justify-center text-red-400 space-y-2">
                <p>Generate gagal.</p>
              </div>
            ) : status === 'complete' ? (
              <div className="h-full flex flex-col items-center justify-center text-zinc-400 space-y-2 text-center px-6">
                <p className="text-sm font-semibold">0 klip lolos quality gate</p>
                <p className="text-xs text-zinc-500">
                  {batchActionMessage || 'Skor semua kandidat di bawah ambang minimum (60). Video ini kurang cocok untuk short-form.'}
                </p>
              </div>
            ) : null
          )}
        </div>
      </div>
    </div>
  );
}
