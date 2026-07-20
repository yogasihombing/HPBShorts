import React from 'react';
import { RotateCcw, Copy } from 'lucide-react';
import { getApiUrl } from '../config';

export default function AiAgentSkillPanel({
  autoshortsStatus, autoshortsLoading, autoshortsError, autoshortsPreflight,
  autoshortsLocalPath, setAutoshortsLocalPath,
  autoshortsLocalFile, setAutoshortsLocalFile,
  autoshortsOverwrite, setAutoshortsOverwrite,
  autoshortsInputVideos, autoshortsSelectedVideo, setAutoshortsSelectedVideo,
  autoshortsRunResult, autoshortsArtifacts, autoshortsTranscript,
  autoshortsClipCandidates, autoshortsSelectedCandidate, setAutoshortsSelectedCandidate,
  autoshortsCandidateActionResult, autoshortsCandidateArtifacts, setAutoshortsCandidateArtifacts,
  autoshortsApprovals, autoshortsApprovalFilter, setAutoshortsApprovalFilter,
  autoshortsApprovalSummary, autoshortsApprovalReportPath,
  autoshortsPublishPlan, autoshortsPublishPlanPath,
  autoshortsReviewBundle, autoshortsReviewBundlePath, autoshortsReviewBundleZipPath,
  autoshortsBridgeReadiness, autoshortsFileInputRef,
  fetchAutoshortsStatus, runAutoshortsPreflight, runAutoshortsSafeCommand,
  fetchAutoshortsArtifacts, runAutoshortsCandidateAction, refreshCandidateArtifacts,
  getCandidateApprovalStatus, setCandidateApproval, setCandidateApprovalNote,
  saveAutoshortsApprovals, exportAutoshortsApprovalReport, buildAutoshortsPublishPlan,
  updateAutoshortsPublishPlanItem, loadAutoshortsReviewBundle,
  exportAutoshortsReviewBundle, exportAutoshortsReviewBundleZip,
  checkAutoshortsBridgeReadiness, fetchAutoshortsInputVideos, importAutoshortsVideo,
}) {
  return (
    <div className="rounded-xl border border-white/10 bg-black/20 p-4 space-y-3">
      <p className="text-xs text-zinc-400">
        Skill ini mengasumsikan video sudah vertical 9:16 dan tidak membakar subtitle.
      </p>
      <p className="text-xs text-amber-300">
        Analyze may call Gemini if configured. Publish is still disabled.
      </p>

      {/* Action buttons */}
      <div className="flex flex-wrap gap-2">
        <button onClick={fetchAutoshortsStatus} className="px-3 py-1.5 text-xs rounded border border-white/15 text-zinc-200 hover:bg-white/5">Check Skill Status</button>
        <button onClick={runAutoshortsPreflight} className="px-3 py-1.5 text-xs rounded border border-white/15 text-zinc-200 hover:bg-white/5">Run Preflight</button>
        <button onClick={() => navigator.clipboard.writeText('external/skill-autoshorts')} className="px-3 py-1.5 text-xs rounded border border-white/15 text-zinc-200 hover:bg-white/5">Copy Local Path</button>
        <button onClick={() => runAutoshortsSafeCommand({ command: 'pick', dryRun: true })} className="px-3 py-1.5 text-xs rounded border border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/10">Run Pick</button>
        <button onClick={() => runAutoshortsSafeCommand({ command: 'list-processed', dryRun: true })} className="px-3 py-1.5 text-xs rounded border border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/10">Run List Processed</button>
        <button onClick={() => runAutoshortsSafeCommand({ command: 'transcribe', dryRun: false, requireVideo: true })} className="px-3 py-1.5 text-xs rounded border border-blue-500/30 text-blue-300 hover:bg-blue-500/10">Transcribe Selected</button>
        <button onClick={() => runAutoshortsSafeCommand({ command: 'analyze', dryRun: false, requireVideo: true })} className="px-3 py-1.5 text-xs rounded border border-purple-500/30 text-purple-300 hover:bg-purple-500/10">Analyze Selected</button>
        <button onClick={fetchAutoshortsInputVideos} className="px-3 py-1.5 text-xs rounded border border-white/15 text-zinc-200 hover:bg-white/5">Refresh Input Videos</button>
        <button onClick={() => fetchAutoshortsArtifacts('artifacts')} className="px-3 py-1.5 text-xs rounded border border-cyan-500/30 text-cyan-300 hover:bg-cyan-500/10">Load Artifacts</button>
        <button onClick={() => fetchAutoshortsArtifacts('transcript')} className="px-3 py-1.5 text-xs rounded border border-cyan-500/30 text-cyan-300 hover:bg-cyan-500/10">View Transcript</button>
        <button onClick={() => fetchAutoshortsArtifacts('clips')} className="px-3 py-1.5 text-xs rounded border border-cyan-500/30 text-cyan-300 hover:bg-cyan-500/10">View Clip Candidates</button>
      </div>

      {/* Import video */}
      <div className="rounded-lg border border-white/10 p-3 space-y-2">
        <p className="text-xs text-zinc-400">Import video lokal ke folder input AutoShorts (copy only, source tidak dipindah).</p>
        <input
          type="text"
          value={autoshortsLocalPath}
          onChange={(e) => setAutoshortsLocalPath(e.target.value)}
          placeholder="/path/ke/video.mp4"
          className="w-full bg-black/40 border border-white/10 rounded px-2 py-1.5 text-xs text-white"
        />
        <input
          ref={autoshortsFileInputRef}
          type="file"
          accept=".mp4,.mov,.mkv,.m4v,.webm,video/mp4,video/quicktime,video/x-matroska,video/webm"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0] || null;
            setAutoshortsLocalFile(f);
            if (f) setAutoshortsLocalPath('');
          }}
        />
        <div className="flex items-center gap-2">
          <button onClick={() => autoshortsFileInputRef.current?.click()} className="px-3 py-1.5 text-xs rounded border border-cyan-500/30 text-cyan-300 hover:bg-cyan-500/10">Pilih File</button>
          {autoshortsLocalFile && <span className="text-xs text-zinc-400 truncate">{autoshortsLocalFile.name}</span>}
        </div>
        <label className="flex items-center gap-2 text-xs text-zinc-400">
          <input type="checkbox" checked={autoshortsOverwrite} onChange={(e) => setAutoshortsOverwrite(e.target.checked)} />
          Overwrite jika file nama sama sudah ada
        </label>
        <button onClick={importAutoshortsVideo} className="px-3 py-1.5 text-xs rounded border border-blue-500/30 text-blue-300 hover:bg-blue-500/10">Import Video</button>
      </div>

      {/* Status displays */}
      {autoshortsLoading && <p className="text-xs text-zinc-500">Memeriksa skill...</p>}
      {autoshortsError && <p className="text-xs text-red-400">{autoshortsError}</p>}
      {autoshortsStatus && (
        <div className="grid sm:grid-cols-2 gap-2 text-xs">
          <div className="p-2 rounded border border-white/10">Installed: <b>{autoshortsStatus.installed ? 'Yes' : 'No'}</b></div>
          <div className="p-2 rounded border border-white/10">Configured (Core): <b>{autoshortsStatus.missing_env_core?.length ? 'Missing env' : 'Ready'}</b></div>
          <div className="p-2 rounded border border-white/10">FFmpeg: <b>{autoshortsStatus.ffmpeg_available ? 'Available' : 'Missing'}</b></div>
          <div className="p-2 rounded border border-white/10">Venv: <b>{autoshortsStatus.venv_available ? 'Available' : 'Missing'}</b></div>
          <div className="p-2 rounded border border-white/10">Safe to run: <b>{autoshortsStatus.safe_to_run ? 'Yes' : 'No'}</b></div>
          <div className="p-2 rounded border border-white/10">Analyze ready: <b>{autoshortsStatus.analyze_ready ? 'Yes' : 'No'}</b></div>
          <div className="p-2 rounded border border-white/10">Publish ready: <b>{autoshortsStatus.publish_ready ? 'Yes' : 'No'}</b></div>
          <div className="p-2 rounded border border-white/10 truncate" title={autoshortsStatus.skill_path}>Path: <b>{autoshortsStatus.skill_path}</b></div>
        </div>
      )}
      {autoshortsStatus?.missing_env_core?.length > 0 && <p className="text-xs text-amber-300">Missing env (core): {autoshortsStatus.missing_env_core.join(', ')}</p>}
      {autoshortsStatus?.missing_env_analyze?.length > 0 && <p className="text-xs text-zinc-400">Missing env (analyze): {autoshortsStatus.missing_env_analyze.join(', ')}</p>}
      {autoshortsStatus?.missing_env_publish?.length > 0 && <p className="text-xs text-zinc-500">Missing env (publish opsional): {autoshortsStatus.missing_env_publish.join(', ')}</p>}
      {autoshortsPreflight && <pre className="text-[11px] text-zinc-400 bg-black/30 border border-white/10 rounded p-2 overflow-x-auto">{JSON.stringify(autoshortsPreflight, null, 2)}</pre>}

      {/* Input videos */}
      {autoshortsInputVideos.length > 0 && (
        <div className="rounded-lg border border-white/10 p-2">
          <p className="text-xs text-zinc-400 mb-2">Input videos ({autoshortsInputVideos.length})</p>
          <select
            value={autoshortsSelectedVideo}
            onChange={(e) => setAutoshortsSelectedVideo(e.target.value)}
            className="w-full mb-2 bg-black/40 border border-white/10 rounded px-2 py-1.5 text-xs text-white"
          >
            <option value="">Pilih 1 video untuk transcribe/analyze</option>
            {autoshortsInputVideos.map((v) => <option key={v.path} value={v.path}>{v.name}</option>)}
          </select>
          <div className="space-y-1 max-h-40 overflow-y-auto custom-scrollbar">
            {autoshortsInputVideos.slice(0, 20).map((v) => (
              <div key={v.path} className="text-[11px] text-zinc-400 border border-white/5 rounded px-2 py-1">
                <div className="truncate">{v.name}</div>
                <div className="text-zinc-600">{v.width && v.height ? `${v.width}x${v.height}` : 'no-resolution'} • {v.duration_sec ?? '-'}s • {v.vertical_ok === false ? 'not-vertical' : v.vertical_ok === true ? 'vertical-ok' : 'unknown'}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Run result */}
      {autoshortsRunResult && (
        <div className="rounded-lg border border-white/10 p-2 space-y-2">
          <p className="text-xs text-zinc-300">Command Result</p>
          <pre className="text-[11px] text-zinc-400 bg-black/30 border border-white/10 rounded p-2 overflow-x-auto">{JSON.stringify({ ok: autoshortsRunResult?.ok, command: autoshortsRunResult?.command, artifacts: autoshortsRunResult?.artifacts || [], stdout: autoshortsRunResult?.stdout || '', stderr: autoshortsRunResult?.stderr || '' }, null, 2)}</pre>
        </div>
      )}
      {autoshortsArtifacts && (
        <div className="rounded-lg border border-white/10 p-2 space-y-2">
          <p className="text-xs text-zinc-300">Artifact Status</p>
          <pre className="text-[11px] text-zinc-400 bg-black/30 border border-white/10 rounded p-2 overflow-x-auto">{JSON.stringify(autoshortsArtifacts, null, 2)}</pre>
        </div>
      )}
      {autoshortsTranscript && (
        <div className="rounded-lg border border-white/10 p-2 space-y-2">
          <p className="text-xs text-zinc-300">Transcript Segments</p>
          {!autoshortsTranscript?.ok && <p className="text-xs text-amber-300">Transcript belum tersedia: {autoshortsTranscript?.reason || 'unknown'}</p>}
          {autoshortsTranscript?.ok && (
            <div className="space-y-1 max-h-56 overflow-y-auto custom-scrollbar">
              {(autoshortsTranscript?.segments || []).map((seg, idx) => (
                <div key={`${seg.start}-${idx}`} className="text-[11px] text-zinc-300 border border-white/5 rounded px-2 py-1">
                  <div className="text-zinc-500">{seg.start ?? '-'}s - {seg.end ?? '-'}s</div>
                  <div>{seg.text || '-'}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Clip candidates */}
      {autoshortsClipCandidates && (
        <div className="rounded-lg border border-white/10 p-2 space-y-2">
          {autoshortsApprovalSummary && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
              <div className="p-2 rounded border border-white/10 text-zinc-300">Total: <b>{autoshortsApprovalSummary.total_candidates ?? 0}</b></div>
              <div className="p-2 rounded border border-emerald-500/30 text-emerald-300">Approved: <b>{autoshortsApprovalSummary.approved ?? 0}</b></div>
              <div className="p-2 rounded border border-red-500/30 text-red-300">Rejected: <b>{autoshortsApprovalSummary.rejected ?? 0}</b></div>
              <div className="p-2 rounded border border-zinc-500/30 text-zinc-300">Pending: <b>{autoshortsApprovalSummary.pending ?? 0}</b></div>
            </div>
          )}
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs text-zinc-300">Clip Candidates</p>
            <div className="flex items-center gap-2 flex-wrap">
              <select value={autoshortsApprovalFilter} onChange={(e) => setAutoshortsApprovalFilter(e.target.value)} className="bg-black/40 border border-white/10 rounded px-2 py-1 text-[11px] text-white">
                <option value="all">All</option>
                <option value="approved">Approved</option>
                <option value="rejected">Rejected</option>
                <option value="pending">Pending</option>
              </select>
              <button onClick={saveAutoshortsApprovals} className="px-2 py-1 text-[11px] rounded border border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/10">Save Approvals</button>
              <button onClick={exportAutoshortsApprovalReport} className="px-2 py-1 text-[11px] rounded border border-cyan-500/30 text-cyan-300 hover:bg-cyan-500/10">Export Approval Report</button>
              <button onClick={buildAutoshortsPublishPlan} className="px-2 py-1 text-[11px] rounded border border-violet-500/30 text-violet-300 hover:bg-violet-500/10">Build Draft Publish Plan</button>
              <button onClick={exportAutoshortsReviewBundle} className="px-2 py-1 text-[11px] rounded border border-amber-500/30 text-amber-300 hover:bg-amber-500/10">Export Review Bundle</button>
              <button onClick={exportAutoshortsReviewBundleZip} className="px-2 py-1 text-[11px] rounded border border-orange-500/30 text-orange-300 hover:bg-orange-500/10">Create ZIP Review Bundle</button>
              <button onClick={checkAutoshortsBridgeReadiness} className="px-2 py-1 text-[11px] rounded border border-sky-500/30 text-sky-300 hover:bg-sky-500/10">Check Bridge Readiness</button>
            </div>
          </div>
          <p className="text-[11px] text-amber-300">Draft plan only. No publish/upload is performed.</p>
          {autoshortsApprovalReportPath && (
            <div className="text-[11px] text-zinc-400 border border-white/5 rounded px-2 py-1 flex items-center justify-between gap-2">
              <span className="truncate">Report: {autoshortsApprovalReportPath}</span>
              <button onClick={() => navigator.clipboard.writeText(autoshortsApprovalReportPath)} className="text-zinc-500 hover:text-white shrink-0" title="Copy path"><Copy size={12} /></button>
            </div>
          )}
          {autoshortsPublishPlanPath && (
            <div className="text-[11px] text-zinc-400 border border-white/5 rounded px-2 py-1 flex items-center justify-between gap-2">
              <span className="truncate">Publish Plan: {autoshortsPublishPlanPath}</span>
              <button onClick={() => navigator.clipboard.writeText(autoshortsPublishPlanPath)} className="text-zinc-500 hover:text-white shrink-0" title="Copy path"><Copy size={12} /></button>
            </div>
          )}
          {autoshortsReviewBundlePath && (
            <div className="text-[11px] text-zinc-400 border border-white/5 rounded px-2 py-1 flex items-center justify-between gap-2">
              <span className="truncate">Review Bundle: {autoshortsReviewBundlePath}</span>
              <div className="flex items-center gap-2 shrink-0">
                <button onClick={loadAutoshortsReviewBundle} className="text-zinc-500 hover:text-white" title="Refresh bundle"><RotateCcw size={12} /></button>
                <button onClick={() => navigator.clipboard.writeText(autoshortsReviewBundlePath)} className="text-zinc-500 hover:text-white" title="Copy path"><Copy size={12} /></button>
              </div>
            </div>
          )}
          {autoshortsReviewBundleZipPath && (
            <div className="text-[11px] text-zinc-400 border border-white/5 rounded px-2 py-1 flex items-center justify-between gap-2">
              <span className="truncate">Review Bundle ZIP: {autoshortsReviewBundleZipPath}</span>
              <div className="flex items-center gap-2 shrink-0">
                <a href={getApiUrl(`/api/autoshorts/review-bundle/zip?video_path=${encodeURIComponent(autoshortsSelectedVideo || '')}`)} className="text-zinc-500 hover:text-white" title="Download ZIP">Download</a>
                <button onClick={() => navigator.clipboard.writeText(autoshortsReviewBundleZipPath)} className="text-zinc-500 hover:text-white" title="Copy path"><Copy size={12} /></button>
              </div>
            </div>
          )}
          {autoshortsBridgeReadiness && (
            <div className="rounded border border-sky-500/20 bg-sky-500/5 p-2 space-y-2">
              <p className="text-xs text-sky-300">Bridge Readiness: <b>{autoshortsBridgeReadiness?.ready ? 'Ready' : 'Not Ready'}</b></p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-1 text-[11px] text-zinc-300">
                {Object.entries(autoshortsBridgeReadiness?.checks || {}).map(([k, v]) => (
                  <div key={`ready-${k}`} className="border border-white/10 rounded px-2 py-1">{k}: <b>{String(v)}</b></div>
                ))}
              </div>
              {(autoshortsBridgeReadiness?.warnings || []).length > 0 && <p className="text-[11px] text-amber-300">Warnings: {(autoshortsBridgeReadiness.warnings || []).join(', ')}</p>}
            </div>
          )}
          {autoshortsReviewBundle && (
            <div className="rounded border border-amber-500/20 bg-amber-500/5 p-2 space-y-2">
              <p className="text-xs text-amber-300">Review Bundle Manifest</p>
              {(autoshortsReviewBundle?.warnings || []).length > 0 && <p className="text-[11px] text-amber-200">Warnings: {(autoshortsReviewBundle.warnings || []).join(', ')}</p>}
              <div className="space-y-1 max-h-40 overflow-y-auto custom-scrollbar">
                {(autoshortsReviewBundle?.files || []).map((f, idx) => (
                  <div key={`bundle-file-${idx}`} className="text-[11px] text-zinc-300 border border-white/10 rounded px-2 py-1 flex items-center justify-between gap-2">
                    <span className="truncate">{f.type}{f.clip_id ? `#${f.clip_id}` : ''}: {f.exists ? 'exists' : 'missing'} • {f.path}</span>
                    {f.path && <button onClick={() => navigator.clipboard.writeText(f.path)} className="text-zinc-500 hover:text-white shrink-0" title="Copy path"><Copy size={12} /></button>}
                  </div>
                ))}
              </div>
            </div>
          )}
          {!autoshortsClipCandidates?.ok && <p className="text-xs text-amber-300">Clip candidates belum tersedia: {autoshortsClipCandidates?.reason || 'unknown'}</p>}
          {autoshortsClipCandidates?.ok && (
            <div className="space-y-1 max-h-56 overflow-y-auto custom-scrollbar">
              {(autoshortsClipCandidates?.clips || [])
                .filter((clip) => autoshortsApprovalFilter === 'all' ? true : getCandidateApprovalStatus(clip.id) === autoshortsApprovalFilter)
                .map((clip, idx) => (
                  <div key={`${clip.id}-${idx}`} className="text-[11px] text-zinc-300 border border-white/5 rounded px-2 py-1">
                    <div className="text-zinc-500">{clip.id} • {clip.start ?? '-'}s - {clip.end ?? '-'}s • dur {clip.duration ?? '-'}s</div>
                    <div className="text-[10px] mb-1">
                      <span className={`px-1.5 py-0.5 rounded border ${getCandidateApprovalStatus(clip.id) === 'approved' ? 'border-emerald-500/40 text-emerald-300' : getCandidateApprovalStatus(clip.id) === 'rejected' ? 'border-red-500/40 text-red-300' : 'border-zinc-500/40 text-zinc-400'}`}>
                        {getCandidateApprovalStatus(clip.id) === 'approved' ? 'Approved' : getCandidateApprovalStatus(clip.id) === 'rejected' ? 'Rejected' : 'Pending'}
                      </span>
                    </div>
                    <div className="text-zinc-300">Hook: {clip.hook_text || '-'}</div>
                    <div className="text-zinc-300">Score: {clip.viral_score ?? '-'}</div>
                    <div className="text-zinc-400">Reason: {clip.reason || '-'}</div>
                    <div className="mt-1 flex flex-wrap gap-1">
                      <button onClick={() => setCandidateApproval(clip.id, true)} className="px-2 py-1 text-[10px] rounded border border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/10">Approve</button>
                      <button onClick={() => setCandidateApproval(clip.id, false)} className="px-2 py-1 text-[10px] rounded border border-red-500/30 text-red-300 hover:bg-red-500/10">Reject</button>
                    </div>
                    <input
                      type="text"
                      value={autoshortsApprovals[String(clip.id)]?.note || ''}
                      onChange={(e) => setCandidateApprovalNote(clip.id, e.target.value)}
                      placeholder="Note opsional (maks 500)"
                      className="mt-1 w-full bg-black/40 border border-white/10 rounded px-2 py-1 text-[10px] text-white"
                      maxLength={500}
                    />
                    <button onClick={() => { setAutoshortsSelectedCandidate(clip); setAutoshortsCandidateArtifacts(null); }} className="mt-1 px-2 py-1 text-[10px] rounded border border-cyan-500/30 text-cyan-300 hover:bg-cyan-500/10">Select Candidate</button>
                  </div>
                ))}
            </div>
          )}
        </div>
      )}

      {/* Selected candidate */}
      {autoshortsSelectedCandidate && (
        <div className="rounded-lg border border-cyan-500/30 p-2 space-y-2">
          <p className="text-xs text-cyan-300">Selected Candidate</p>
          <div className="text-[11px] text-zinc-300 space-y-1">
            <div>ID: {autoshortsSelectedCandidate.id}</div>
            <div>Start-End: {autoshortsSelectedCandidate.start ?? '-'}s - {autoshortsSelectedCandidate.end ?? '-'}s</div>
            <div>Duration: {autoshortsSelectedCandidate.duration ?? '-'}s</div>
            <div>Hook: {autoshortsSelectedCandidate.hook_text || '-'}</div>
            <div>Score: {autoshortsSelectedCandidate.viral_score ?? '-'}</div>
            <div>Reason: {autoshortsSelectedCandidate.reason || '-'}</div>
          </div>
          <div className="flex flex-wrap gap-2">
            <button onClick={refreshCandidateArtifacts} className="px-3 py-1.5 text-xs rounded border border-cyan-500/30 text-cyan-300 hover:bg-cyan-500/10">Refresh Candidate Artifacts</button>
            <button onClick={() => runAutoshortsCandidateAction('extract')} className="px-3 py-1.5 text-xs rounded border border-blue-500/30 text-blue-300 hover:bg-blue-500/10">Extract Candidate</button>
            <button onClick={() => runAutoshortsCandidateAction('hook')} className="px-3 py-1.5 text-xs rounded border border-purple-500/30 text-purple-300 hover:bg-purple-500/10">Add Hook Overlay</button>
            <button onClick={() => runAutoshortsCandidateAction('preview')} className="px-3 py-1.5 text-xs rounded border border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/10">Generate Preview Frame</button>
          </div>
        </div>
      )}

      {/* Publish plan */}
      {autoshortsPublishPlan?.items?.length > 0 && (
        <div className="rounded-lg border border-violet-500/30 p-2 space-y-2">
          <p className="text-xs text-violet-300">Draft Publish Plan Items</p>
          <div className="space-y-2 max-h-80 overflow-y-auto custom-scrollbar">
            {(autoshortsPublishPlan.items || []).map((item) => (
              <div key={`plan-${item.clip_id}`} className="text-[11px] text-zinc-300 border border-white/5 rounded px-2 py-2 space-y-1">
                <div className="text-zinc-400">Clip {item.clip_id} • {item.status}</div>
                <div className="text-zinc-400">Platforms: {(item.platforms || []).join(', ')}</div>
                <div className="text-zinc-400">Schedule: {item.schedule_at || '-'}</div>
                <div className="text-zinc-400">Final clip: {item.source_final_clip || '-'}</div>
                <div className="text-zinc-400">Preview: {item.preview_image || '-'}</div>
                <input type="text" defaultValue={item.title || ''} placeholder="Title" className="w-full bg-black/40 border border-white/10 rounded px-2 py-1 text-[11px] text-white" onBlur={(e) => { if ((e.target.value || '') !== (item.title || '')) updateAutoshortsPublishPlanItem(item.clip_id, { title: e.target.value }); }} />
                <textarea defaultValue={item.description || ''} placeholder="Description" className="w-full bg-black/40 border border-white/10 rounded px-2 py-1 text-[11px] text-white min-h-[60px]" onBlur={(e) => { if ((e.target.value || '') !== (item.description || '')) updateAutoshortsPublishPlanItem(item.clip_id, { description: e.target.value }); }} />
                <div className="flex flex-wrap gap-2">
                  <input type="datetime-local" defaultValue={item.schedule_at ? item.schedule_at.slice(0, 16) : ''} className="bg-black/40 border border-white/10 rounded px-2 py-1 text-[11px] text-white" onBlur={(e) => { const val = e.target.value ? new Date(e.target.value).toISOString() : null; if (val) updateAutoshortsPublishPlanItem(item.clip_id, { schedule_at: val }); }} />
                  <select defaultValue={(item.platforms || ['tiktok', 'instagram', 'youtube']).join(',')} className="bg-black/40 border border-white/10 rounded px-2 py-1 text-[11px] text-white" onChange={(e) => { updateAutoshortsPublishPlanItem(item.clip_id, { platforms: e.target.value.split(',') }); }}>
                    <option value="tiktok">TikTok</option>
                    <option value="instagram">Instagram</option>
                    <option value="youtube">YouTube</option>
                    <option value="tiktok,instagram,youtube">All</option>
                  </select>
                  <button onClick={() => updateAutoshortsPublishPlanItem(item.clip_id, {})} className="px-2 py-1 text-[10px] rounded border border-violet-500/30 text-violet-300 hover:bg-violet-500/10">Save Plan Item</button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Candidate artifacts */}
      {autoshortsCandidateArtifacts && (
        <div className="rounded-lg border border-white/10 p-2 space-y-2">
          <p className="text-xs text-zinc-300">Candidate Artifact Status</p>
          {(autoshortsCandidateArtifacts?.warnings || []).length > 0 && <p className="text-xs text-amber-300">Warnings: {(autoshortsCandidateArtifacts.warnings || []).join(', ')}</p>}
          <div className="space-y-1">
            {['raw_clip', 'final_clip', 'preview_image'].map((key) => {
              const item = autoshortsCandidateArtifacts?.artifacts?.[key] || {};
              return (
                <div key={key} className="text-[11px] text-zinc-400 border border-white/5 rounded px-2 py-1 flex items-center justify-between gap-2">
                  <span className="truncate">{key}: {item.exists ? 'exists' : 'missing'} • {item.size_mb ?? 0} MB • {item.path || '-'}</span>
                  {item.path && <button onClick={() => navigator.clipboard.writeText(item.path)} className="text-zinc-500 hover:text-white shrink-0" title="Copy path"><Copy size={12} /></button>}
                </div>
              );
            })}
          </div>
          {autoshortsCandidateArtifacts?.artifacts?.preview_image?.url && autoshortsCandidateArtifacts?.artifacts?.preview_image?.exists && (
            <div className="space-y-1">
              <p className="text-xs text-zinc-400">Inline Preview</p>
              <img src={getApiUrl(autoshortsCandidateArtifacts.artifacts.preview_image.url)} alt="AutoShorts preview" className="max-h-56 rounded border border-white/10" />
            </div>
          )}
        </div>
      )}

      {/* Candidate action result */}
      {autoshortsCandidateActionResult && (
        <div className="rounded-lg border border-white/10 p-2 space-y-2">
          <p className="text-xs text-zinc-300">Candidate Action Result</p>
          <pre className="text-[11px] text-zinc-400 bg-black/30 border border-white/10 rounded p-2 overflow-x-auto">{JSON.stringify(autoshortsCandidateActionResult, null, 2)}</pre>
          {(autoshortsCandidateActionResult?.artifacts || []).length > 0 && (
            <div className="space-y-1">
              {(autoshortsCandidateActionResult.artifacts || []).map((a, idx) => (
                <div key={`${a.type}-${idx}`} className="text-[11px] text-zinc-400 border border-white/5 rounded px-2 py-1 flex items-center justify-between gap-2">
                  <span className="truncate">{a.type}: {a.path}</span>
                  <button onClick={() => navigator.clipboard.writeText(a.path)} className="text-zinc-500 hover:text-white shrink-0" title="Copy path"><Copy size={12} /></button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
