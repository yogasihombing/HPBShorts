import React from 'react';
import { History, PlusCircle, AlertTriangle, KeyRound, RotateCcw, X } from 'lucide-react';
import KeyInput from './components/KeyInput';
import Gallery from './components/Gallery';
import ThumbnailStudio from './components/ThumbnailStudio';
import SaaShortsTab from './components/SaaShortsTab';
import AiVideoGeneratorScreen from './components/AiVideoGeneratorScreen';
import ObservabilityDashboard from './components/ObservabilityDashboard';
import ScheduleWeekModal from './components/ScheduleWeekModal';
import Sidebar from './components/Sidebar';
import UserProfileSelector from './components/UserProfileSelector';
import SettingsScreen from './components/SettingsScreen';
import MissingApiKeyModal from './components/MissingApiKeyModal';
import DashboardIdleScreen from './components/DashboardIdleScreen';
import DashboardJobScreen from './components/DashboardJobScreen';
import AiAgentScreen from './components/AiAgentScreen';
import useApiKeys from './hooks/useApiKeys';
import useClipJob from './hooks/useClipJob';
import useAutoshorts from './hooks/useAutoshorts';
import useAppUI from './hooks/useAppUI';
import useDrafts from './hooks/useDrafts';
import { startJob, pauseJob, resumeJob, deleteJob } from './lib/clipJobApi';
import { loadDraftById } from './lib/draftsApi';

function App() {
  const {
    aiProvider, setAiProvider,
    apiKey, setApiKey,
    openaiKey, setOpenaiKey,
    openaiKeyDraft, setOpenaiKeyDraft,
    qwenKey, setQwenKey,
    qwenKeyDraft, setQwenKeyDraft,
    uploadPostKey, setUploadPostKey,
    elevenLabsKey, setElevenLabsKey,
    falKey, setFalKey,
    uploadUserId, setUploadUserId,
    userProfiles,
    showKeyModal, setShowKeyModal,
    serverKeys,
    saveOpenaiKey,
    saveQwenKey,
    fetchUserProfiles,
  } = useApiKeys();

  const {
    jobId, setJobId,
    status, setStatus,
    results, setResults,
    logs, setLogs,
    logsVisible, setLogsVisible,
    processingMedia, setProcessingMedia,
    jobMeta, setJobMeta,
    advancedProgress, setAdvancedProgress,
    selectedResultClips,
    batchActionLoading,
    batchActionMessage,
    rerankLoading,
    sessionRecovered, setSessionRecovered,
    toggleResultClipSelect,
    runResultBatchAction,
    rerankCandidates,
  } = useClipJob({ uploadPostKey, uploadUserId });

  const autoshortsProps = useAutoshorts();

  const {
    activeTab, setActiveTab,
    showScheduleWeek, setShowScheduleWeek,
    syncedTime, isSyncedPlaying, syncTrigger,
    handleClipPlay, handleClipPause,
  } = useAppUI();

  const {
    drafts, draftsLoading, draftsError, setDraftsError,
    showDraftsPanel,
    fetchDrafts, handleOpenDrafts,
  } = useDrafts();

  // --- Handlers ---

  const handleProcess = async (data) => {
    const providerKey = aiProvider === 'gemini' ? apiKey : aiProvider === 'openai' ? openaiKey : qwenKey;
    const serverHasProviderKey = aiProvider === 'gemini' ? serverKeys.gemini : aiProvider === 'openai' ? serverKeys.openai : serverKeys.qwen;
    if (!providerKey && !serverHasProviderKey) { setShowKeyModal(true); return; }
    setStatus('processing');
    setLogs(['Memulai proses...']);
    setResults(null);
    setProcessingMedia(data);
    try {
      const resData = await startJob(data, { aiProvider, apiKey, openaiKey, qwenKey });
      setJobId(resData.job_id);
    } catch (e) {
      setStatus('error');
      setLogs((l) => [...l, `Error starting job: ${e.message}`]);
    }
  };

  const handleReset = () => {
    setStatus('idle');
    setJobId(null);
    setResults(null);
    setLogs([]);
    setProcessingMedia(null);
    setJobMeta({ progress_pct: 0, stage: 'queued', rendered_clips: 0, total_clips: null, eta_seconds: null, provider: null, provider_model: null });
    setAdvancedProgress({ latest: '', taskLabel: 'Menunggu log proses', downloadPct: null, transcribePct: null, renderCurrent: null, renderTotal: null });
  };

  const handlePauseJob = async () => {
    if (!jobId) return;
    try {
      const data = await pauseJob(jobId);
      setStatus('paused');
      setJobMeta((prev) => ({ ...prev, progress_pct: Number(data.progress_pct || prev.progress_pct), stage: 'paused' }));
      setLogs((prev) => [...prev, `Job dijeda di stage: ${data.resume_from_stage || 'unknown'}`]);
    } catch (e) {
      setLogs((prev) => [...prev, `Gagal pause: ${e.message}`]);
    }
  };

  const handleResumeJob = async () => {
    if (!jobId) return;
    try {
      await resumeJob(jobId, { aiProvider, apiKey, openaiKey, qwenKey });
      setStatus('processing');
      setLogs((prev) => [...prev, 'Job dilanjutkan kembali.']);
    } catch (e) {
      setLogs((prev) => [...prev, `Gagal resume: ${e.message}`]);
    }
  };

  const handleDeleteJob = async () => {
    if (!jobId) return;
    try {
      await deleteJob(jobId);
      handleReset();
    } catch (e) {
      setLogs((prev) => [...prev, `Gagal hapus job: ${e.message}`]);
    }
  };

  const loadDraft = async (draftId) => {
    try {
      setDraftsError('');
      const finalData = await loadDraftById(draftId);
      setJobId(finalData.job_id || draftId);
      setResults(finalData.result || null);
      setLogs(Array.isArray(finalData.logs) ? finalData.logs : []);
      setJobMeta({
        progress_pct: Number(finalData.progress_pct || 0),
        stage: finalData.stage || 'unknown',
        rendered_clips: Number(finalData.rendered_clips || 0),
        total_clips: finalData.total_clips ?? null,
        eta_seconds: finalData.eta_seconds ?? null,
        provider: finalData.provider || null,
        provider_model: finalData.provider_model || finalData.providerModel || null,
      });
      if (finalData?.source_url) setProcessingMedia({ type: 'url', payload: finalData.source_url });
      const mappedStatus = finalData.status === 'completed' ? 'complete' : (finalData.status || 'processing');
      setStatus(mappedStatus);
      setActiveTab('dashboard');
      if (mappedStatus === 'complete' && (!finalData?.result?.clips || finalData.result.clips.length === 0)) {
        setDraftsError('Draft berhasil dibuka, tapi klip belum tersedia (sedang diproses atau metadata belum lengkap).');
      }
    } catch (e) {
      setDraftsError(`Gagal membuka draft: ${e.message}`);
    }
  };

  const showDevTools = new URLSearchParams(window.location.search).get('debug') === '1';
  const activeProviderKey = aiProvider === 'gemini' ? apiKey : aiProvider === 'openai' ? openaiKey : qwenKey;
  const activeServerKey = aiProvider === 'gemini' ? serverKeys.gemini : aiProvider === 'openai' ? serverKeys.openai : serverKeys.qwen;
  const missingKey = !activeProviderKey && !activeServerKey;

  return (
    <div className="flex h-screen bg-background overflow-hidden selection:bg-primary/30">
      <Sidebar activeTab={activeTab} onTabChange={setActiveTab} showDevTools={showDevTools} />

      <main className="flex-1 flex flex-col h-full overflow-hidden relative">
        <div className="absolute inset-0 overflow-hidden -z-10 pointer-events-none">
          <div className="absolute -top-[10%] -right-[10%] w-[50%] h-[50%] bg-primary/5 rounded-full blur-[120px]" />
        </div>

        <header className="h-16 border-b border-white/5 bg-background/50 backdrop-blur-md flex items-center justify-between px-6 shrink-0 z-10">
          <div className="flex items-center gap-4">
            {activeTab === 'dashboard' && (
              <button onClick={handleOpenDrafts} className="flex items-center gap-2 text-sm text-zinc-400 hover:text-white transition-colors">
                <History size={16} />
                <span className="hidden sm:inline">Draft</span>
              </button>
            )}
            {status !== 'idle' && (
              <button onClick={handleReset} className="flex items-center gap-2 text-sm text-zinc-400 hover:text-white transition-colors">
                <PlusCircle size={16} />
                <span className="hidden sm:inline">New Project</span>
              </button>
            )}
            {jobId && activeTab === 'dashboard' && (
              <>
                {status === 'processing' && (
                  <button onClick={handlePauseJob} className="flex items-center gap-2 text-sm text-amber-400 hover:text-amber-300 transition-colors">
                    <span className="hidden sm:inline">Pause</span>
                  </button>
                )}
                {status === 'paused' && (
                  <button onClick={handleResumeJob} className="flex items-center gap-2 text-sm text-green-400 hover:text-green-300 transition-colors">
                    <span className="hidden sm:inline">Resume</span>
                  </button>
                )}
                <button onClick={handleDeleteJob} className="flex items-center gap-2 text-sm text-red-400 hover:text-red-300 transition-colors">
                  <span className="hidden sm:inline">Hapus Job</span>
                </button>
              </>
            )}
          </div>
          <div className="flex items-center gap-4">
            {userProfiles.length > 0 && (
              <UserProfileSelector profiles={userProfiles} selectedUserId={uploadUserId} onSelect={setUploadUserId} />
            )}
            {missingKey && (
              <button
                onClick={() => setActiveTab('settings')}
                className="text-xs text-amber-400 bg-amber-500/10 hover:bg-amber-500/20 px-3 py-1 rounded-full border border-amber-500/30 transition-colors flex items-center gap-1.5"
                title="Click to configure your API keys"
              >
                <AlertTriangle size={12} />
                {`API Key ${aiProvider.toUpperCase()} belum diatur`}
              </button>
            )}
          </div>
        </header>

        {missingKey && activeTab !== 'settings' && (
          <div className="mx-6 mt-3 p-3 bg-amber-500/10 border border-amber-500/30 rounded-xl flex items-center justify-between gap-4 shrink-0 animate-[fadeIn_0.3s_ease-out]">
            <div className="flex items-center gap-3 text-sm text-amber-200">
              <KeyRound size={16} className="shrink-0 text-amber-400" />
              <div>
                <span className="font-semibold">API key wajib belum lengkap.</span>{' '}
                <span className="text-amber-200/80">{`Atur API key ${aiProvider.toUpperCase()} untuk memakai Hits Pemuda Batak.`}</span>
              </div>
            </div>
            <button onClick={() => setActiveTab('settings')} className="shrink-0 text-xs font-medium px-3 py-1.5 rounded-lg bg-amber-500 hover:bg-amber-400 text-black transition-colors">
              Buka Pengaturan
            </button>
          </div>
        )}

        {sessionRecovered && (
          <div className="mx-6 mt-2 p-3 bg-primary/10 border border-primary/20 rounded-xl flex items-center justify-between animate-[fadeIn_0.3s_ease-out] shrink-0">
            <div className="flex items-center gap-2 text-sm text-primary">
              <RotateCcw size={16} />
              <span className="font-medium">Sesi dipulihkan</span>
              <span className="text-zinc-400 text-xs">Pekerjaan sebelumnya berhasil dikembalikan.</span>
            </div>
            <button onClick={() => setSessionRecovered(false)} className="text-zinc-500 hover:text-white transition-colors">
              <X size={14} />
            </button>
          </div>
        )}

        <div className="flex-1 overflow-hidden relative">
          {activeTab === 'settings' && (
            <SettingsScreen
              aiProvider={aiProvider} setAiProvider={setAiProvider}
              apiKey={apiKey} setApiKey={setApiKey}
              openaiKey={openaiKey} openaiKeyDraft={openaiKeyDraft} setOpenaiKeyDraft={setOpenaiKeyDraft} saveOpenaiKey={saveOpenaiKey}
              qwenKey={qwenKey} qwenKeyDraft={qwenKeyDraft} setQwenKeyDraft={setQwenKeyDraft} saveQwenKey={saveQwenKey}
              uploadPostKey={uploadPostKey} setUploadPostKey={setUploadPostKey} fetchUserProfiles={fetchUserProfiles}
              elevenLabsKey={elevenLabsKey} setElevenLabsKey={setElevenLabsKey}
              falKey={falKey} setFalKey={setFalKey}
            />
          )}
          {activeTab === 'saasshorts' && (
            <SaaShortsTab geminiApiKey={apiKey} elevenLabsKey={elevenLabsKey} falKey={falKey} uploadPostKey={uploadPostKey} uploadUserId={uploadUserId} />
          )}
          {activeTab === 'ai-agent' && <AiAgentScreen {...autoshortsProps} />}
          {activeTab === 'ai-video' && <AiVideoGeneratorScreen />}
          {activeTab === 'observability' && showDevTools && (
            <div className="h-full flex-1 overflow-y-auto bg-background"><ObservabilityDashboard /></div>
          )}
          {activeTab === 'thumbnails' && (
            <ThumbnailStudio geminiApiKey={apiKey} uploadPostKey={uploadPostKey} uploadUserId={uploadUserId} />
          )}
          {activeTab === 'gallery' && (
            <Gallery uploadPostKey={uploadPostKey} uploadUserId={uploadUserId} />
          )}
          {activeTab === 'dashboard' && status === 'idle' && (
            <DashboardIdleScreen
              showDraftsPanel={showDraftsPanel}
              fetchDrafts={fetchDrafts}
              draftsLoading={draftsLoading}
              draftsError={draftsError}
              drafts={drafts}
              loadDraft={loadDraft}
              handleProcess={handleProcess}
              status={status}
            />
          )}
          {activeTab === 'dashboard' && ['processing', 'paused', 'complete', 'error'].includes(status) && (
            <DashboardJobScreen
              status={status} jobId={jobId} jobMeta={jobMeta} advancedProgress={advancedProgress}
              processingMedia={processingMedia} logs={logs} logsVisible={logsVisible} setLogsVisible={setLogsVisible}
              results={results} rerankCandidates={rerankCandidates} rerankLoading={rerankLoading}
              selectedResultClips={selectedResultClips} toggleResultClipSelect={toggleResultClipSelect}
              runResultBatchAction={runResultBatchAction} batchActionLoading={batchActionLoading} batchActionMessage={batchActionMessage}
              uploadPostKey={uploadPostKey} uploadUserId={uploadUserId} apiKey={apiKey} serverKeys={serverKeys}
              elevenLabsKey={elevenLabsKey} aiProvider={aiProvider}
              handleClipPlay={handleClipPlay} handleClipPause={handleClipPause}
              syncedTime={syncedTime} isSyncedPlaying={isSyncedPlaying} syncTrigger={syncTrigger}
              setShowScheduleWeek={setShowScheduleWeek}
            />
          )}
        </div>
      </main>

      <MissingApiKeyModal
        showKeyModal={showKeyModal} setShowKeyModal={setShowKeyModal}
        aiProvider={aiProvider}
        apiKey={apiKey} openaiKey={openaiKey} qwenKey={qwenKey}
        setApiKey={setApiKey} setOpenaiKeyDraft={setOpenaiKeyDraft} setOpenaiKey={setOpenaiKey}
        setQwenKeyDraft={setQwenKeyDraft} setQwenKey={setQwenKey}
        setActiveTab={setActiveTab}
      />
      <ScheduleWeekModal
        isOpen={showScheduleWeek}
        onClose={() => setShowScheduleWeek(false)}
        clips={results?.clips || []}
        jobId={jobId}
        uploadPostKey={uploadPostKey}
        uploadUserId={uploadUserId}
      />
    </div>
  );
}

export default App;
