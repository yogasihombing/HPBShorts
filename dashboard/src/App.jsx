import React, { useState, useEffect } from 'react';
import { Upload, FileVideo, Sparkles, Youtube, Instagram, Share2, LogOut, ChevronDown, Check, Activity, LayoutDashboard, Settings, PlusCircle, History, Menu, X, Terminal, Shield, LayoutGrid, Image, Globe, RotateCcw, Calendar, AlertTriangle, KeyRound, Bot, Users, Smartphone, ExternalLink, Copy, CheckCircle2, TrendingUp } from 'lucide-react';
import KeyInput from './components/KeyInput';
import MediaInput from './components/MediaInput';
import ResultCard from './components/ResultCard';
import ProcessingAnimation from './components/ProcessingAnimation';
import Gallery from './components/Gallery';
import ThumbnailStudio from './components/ThumbnailStudio';
import SaaShortsTab from './components/SaaShortsTab';
import UGCGallery from './components/UGCGallery';
import AiVideoGeneratorScreen from './components/AiVideoGeneratorScreen';
import ScheduleWeekModal from './components/ScheduleWeekModal';
import ObservabilityDashboard from './components/ObservabilityDashboard';
import { getApiUrl } from './config';

// Enhanced "Encryption" using XOR + Base64 with a Salt
// This is better than plain Base64 but still client-side.
const SECRET_KEY = import.meta.env.VITE_ENCRYPTION_KEY || "Hits Pemuda Batak-Static-Salt-Change-Me";
const ENCRYPTION_PREFIX = "ENC:";

const encrypt = (text) => {
  if (!text) return '';
  try {
    const xor = text.split('').map((c, i) =>
      String.fromCharCode(c.charCodeAt(0) ^ SECRET_KEY.charCodeAt(i % SECRET_KEY.length))
    ).join('');
    return ENCRYPTION_PREFIX + btoa(xor);
  } catch (e) {
    console.error("Encryption failed", e);
    return text;
  }
};

const decrypt = (text) => {
  if (!text) return '';
  if (text.startsWith(ENCRYPTION_PREFIX)) {
    try {
      const raw = text.slice(ENCRYPTION_PREFIX.length);
      // Check if it's plain base64 or our custom XOR (simple try)
      const xor = atob(raw);
      const result = xor.split('').map((c, i) =>
        String.fromCharCode(c.charCodeAt(0) ^ SECRET_KEY.charCodeAt(i % SECRET_KEY.length))
      ).join('');
      return result;
    } catch (e) {
      // Fallback if decryption fails (might be old plain text)
      return '';
    }
  }
  // Backward compatibility: If no prefix, assume old plain text (or return empty if you want to force re-login)
  // For migration: Return text as is, so it populates the field, and next save will encrypt it.
  return text;
};

// Simple TikTok icon sine Lucide might not have it or it varies
const TikTokIcon = ({ size = 16, className = "" }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" className={className}>
    <path d="M19.589 6.686a4.793 4.793 0 0 1-3.77-4.245V2h-3.445v13.672a2.896 2.896 0 0 1-5.201 1.743l-.002-.001.002.001a2.895 2.895 0 0 1 3.183-4.51v-3.5a6.329 6.329 0 0 0-5.394 10.692 6.33 6.33 0 0 0 10.857-4.424V8.687a8.182 8.182 0 0 0 4.773 1.526V6.79a4.831 4.831 0 0 1-1.003-.104z" />
  </svg>
);

const UserProfileSelector = ({ profiles, selectedUserId, onSelect }) => {
  const [isOpen, setIsOpen] = useState(false);

  if (!profiles || profiles.length === 0) return null;

  const selectedProfile = profiles.find(p => p.username === selectedUserId) || profiles[0];

  return (
    <div className="relative z-50">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center justify-between bg-surface border border-white/10 rounded-lg px-3 py-2 text-sm text-zinc-300 hover:bg-white/5 transition-colors min-w-[180px]"
      >
        <span className="flex items-center gap-2">
          <div className="w-5 h-5 rounded-full bg-gradient-to-br from-primary to-purple-600 flex items-center justify-center text-[10px] font-bold text-white">
            {selectedProfile?.username?.substring(0, 1).toUpperCase() || "U"}
          </div>
          <span className="font-medium text-white truncate max-w-[100px]">{selectedProfile?.username || "Select User"}</span>
        </span>
        <ChevronDown size={14} className={`text-zinc-500 transition-transform ${isOpen ? 'rotate-180' : ''}`} />
      </button>

      {isOpen && (
        <div className="absolute top-full mt-2 right-0 w-64 bg-[#1a1a1a] border border-white/10 rounded-xl shadow-2xl overflow-hidden">
          <div className="max-h-60 overflow-y-auto custom-scrollbar">
            {profiles.map((profile) => (
              <button
                key={profile.username}
                onClick={() => {
                  onSelect(profile.username);
                  setIsOpen(false);
                }}
                className="w-full flex items-center justify-between px-4 py-3 hover:bg-white/5 transition-colors text-left group border-b border-white/5 last:border-0"
              >
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-full bg-gradient-to-br from-primary/20 to-purple-500/20 flex items-center justify-center text-xs font-bold text-white border border-white/10 shrink-0">
                    {profile.username.substring(0, 2).toUpperCase()}
                  </div>
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-zinc-200 group-hover:text-white transition-colors truncate">
                      {profile.username}
                    </div>
                    <div className="flex gap-2 mt-0.5">
                      {/* Status indicators */}
                      <div className={`flex items-center gap-1 text-[10px] ${profile.connected.includes('tiktok') ? 'text-zinc-300' : 'text-zinc-600'}`}>
                        <TikTokIcon size={10} />
                      </div>
                      <div className={`flex items-center gap-1 text-[10px] ${profile.connected.includes('instagram') ? 'text-pink-400' : 'text-zinc-600'}`}>
                        <Instagram size={10} />
                      </div>
                      <div className={`flex items-center gap-1 text-[10px] ${profile.connected.includes('youtube') ? 'text-red-400' : 'text-zinc-600'}`}>
                        <Youtube size={10} />
                      </div>
                    </div>
                  </div>
                </div>
                {selectedUserId === profile.username && <Check size={14} className="text-primary shrink-0" />}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

const SESSION_KEY = 'openshorts_session';
const SESSION_MAX_AGE = 3600000; // 1 hour (matches server job retention)

// Mock polling function
const pollJob = async (jobId) => {
  const res = await fetch(getApiUrl(`/api/status/${jobId}`));
  if (!res.ok) throw new Error('Status check failed');
  return res.json();
};

function App() {
  const parseAdvancedProgress = (logs = []) => {
    const normalized = Array.isArray(logs) ? logs.map((l) => String(l || '')) : [];
    const latest = normalized.length ? normalized[normalized.length - 1] : '';

    let downloadPct = null;
    for (let i = normalized.length - 1; i >= 0; i -= 1) {
      const m = normalized[i].match(/\[download\]\s+([0-9]+(?:\.[0-9]+)?)%/i);
      if (m) {
        downloadPct = Number(m[1]);
        break;
      }
    }

    let transcribePct = null;
    for (let i = normalized.length - 1; i >= 0; i -= 1) {
      const m = normalized[i].match(/transcrib(?:e|ing).{0,40}?([0-9]+(?:\.[0-9]+)?)%/i);
      if (m) {
        transcribePct = Number(m[1]);
        break;
      }
    }

    let renderCurrent = null;
    let renderTotal = null;
    for (let i = normalized.length - 1; i >= 0; i -= 1) {
      const m = normalized[i].match(/(?:render|clip).{0,20}?([0-9]+)\s*\/\s*([0-9]+)/i);
      if (m) {
        renderCurrent = Number(m[1]);
        renderTotal = Number(m[2]);
        break;
      }
    }

    const taskLabel = (() => {
      if (/download/i.test(latest)) return 'Mengunduh video sumber';
      if (/transcrib|whisper/i.test(latest)) return 'Menyalin audio (transkripsi)';
      if (/analyz|gemini|moment/i.test(latest)) return 'Menganalisis momen viral';
      if (/render|ffmpeg|clip/i.test(latest)) return 'Merender klip';
      if (!latest) return 'Menunggu log proses';
      return latest;
    })();

    return {
      latest,
      taskLabel,
      downloadPct,
      transcribePct,
      renderCurrent,
      renderTotal,
    };
  };

  const [aiProvider, setAiProvider] = useState(() => localStorage.getItem('ai_provider') || 'gemini');
  const [apiKey, setApiKey] = useState(localStorage.getItem('gemini_key') || '');
  const [openaiKey, setOpenaiKey] = useState(() => {
    const stored = localStorage.getItem('openaiKey_v1');
    return stored ? decrypt(stored) : '';
  });
  const [openaiKeyDraft, setOpenaiKeyDraft] = useState('');
  const [qwenKey, setQwenKey] = useState(() => {
    const stored = localStorage.getItem('qwenKey_v1');
    return stored ? decrypt(stored) : '';
  });
  const [qwenKeyDraft, setQwenKeyDraft] = useState('');
  // Social API State - Load encrypted or plain
  const [uploadPostKey, setUploadPostKey] = useState(() => {
    const stored = localStorage.getItem('uploadPostKey_v3');
    if (stored) return decrypt(stored);
    return '';
  });
  // ElevenLabs API State - Load encrypted
  const [elevenLabsKey, setElevenLabsKey] = useState(() => {
    const stored = localStorage.getItem('elevenLabsKey_v1');
    if (stored) return decrypt(stored);
    return '';
  });

  // fal.ai API State - Load encrypted
  const [falKey, setFalKey] = useState(() => {
    const stored = localStorage.getItem('falKey_v1');
    if (stored) return decrypt(stored);
    return '';
  });

  const [uploadUserId, setUploadUserId] = useState(() => localStorage.getItem('uploadUserId') || '');
  const [userProfiles, setUserProfiles] = useState([]); // List of {username, connected: []}
  const [showKeyModal, setShowKeyModal] = useState(false);
  const [jobId, setJobId] = useState(null);
  const [status, setStatus] = useState('idle'); // idle, processing, complete, error
  const [results, setResults] = useState(null);
  const [logs, setLogs] = useState([]);
  const [logsVisible, setLogsVisible] = useState(true);
  const [processingMedia, setProcessingMedia] = useState(null);
  const [activeTab, setActiveTab] = useState('dashboard'); // dashboard, settings
  const [jobMeta, setJobMeta] = useState({ progress_pct: 0, stage: 'queued', rendered_clips: 0, total_clips: null, eta_seconds: null, provider: null, provider_model: null });
  const [serverKeys, setServerKeys] = useState({ gemini: false, openai: false, qwen: false, elevenlabs: false, fal: false, uploadpost: false });
  const [advancedProgress, setAdvancedProgress] = useState({
    latest: '',
    taskLabel: 'Menunggu log proses',
    downloadPct: null,
    transcribePct: null,
    renderCurrent: null,
    renderTotal: null,
  });
  const [drafts, setDrafts] = useState([]);
  const [draftsLoading, setDraftsLoading] = useState(false);
  const [draftsError, setDraftsError] = useState('');
  const [showDraftsPanel, setShowDraftsPanel] = useState(false);

  const [sessionRecovered, setSessionRecovered] = useState(false);
  const [showScheduleWeek, setShowScheduleWeek] = useState(false);
  const [autoshortsStatus, setAutoshortsStatus] = useState(null);
  const [autoshortsLoading, setAutoshortsLoading] = useState(false);
  const [autoshortsError, setAutoshortsError] = useState('');
  const [autoshortsPreflight, setAutoshortsPreflight] = useState(null);
  const [autoshortsLocalPath, setAutoshortsLocalPath] = useState('');
  const [autoshortsOverwrite, setAutoshortsOverwrite] = useState(false);
  const [autoshortsInputVideos, setAutoshortsInputVideos] = useState([]);
  const [autoshortsSelectedVideo, setAutoshortsSelectedVideo] = useState('');
  const [autoshortsRunResult, setAutoshortsRunResult] = useState(null);
  const [autoshortsArtifacts, setAutoshortsArtifacts] = useState(null);
  const [autoshortsTranscript, setAutoshortsTranscript] = useState(null);
  const [autoshortsClipCandidates, setAutoshortsClipCandidates] = useState(null);
  const [autoshortsSelectedCandidate, setAutoshortsSelectedCandidate] = useState(null);
  const [autoshortsCandidateActionResult, setAutoshortsCandidateActionResult] = useState(null);
  const [autoshortsCandidateArtifacts, setAutoshortsCandidateArtifacts] = useState(null);
  const [autoshortsApprovals, setAutoshortsApprovals] = useState({});
  const [autoshortsApprovalFilter, setAutoshortsApprovalFilter] = useState('all');
  const [autoshortsApprovalSummary, setAutoshortsApprovalSummary] = useState(null);
  const [autoshortsApprovalReportPath, setAutoshortsApprovalReportPath] = useState('');
  const [autoshortsPublishPlan, setAutoshortsPublishPlan] = useState(null);
  const [autoshortsPublishPlanPath, setAutoshortsPublishPlanPath] = useState('');
  const [autoshortsReviewBundle, setAutoshortsReviewBundle] = useState(null);
  const [autoshortsReviewBundlePath, setAutoshortsReviewBundlePath] = useState('');
  const [autoshortsReviewBundleZipPath, setAutoshortsReviewBundleZipPath] = useState('');
  const [autoshortsBridgeReadiness, setAutoshortsBridgeReadiness] = useState(null);
  const [selectedResultClips, setSelectedResultClips] = useState({});
  const [batchActionLoading, setBatchActionLoading] = useState(false);
  const [batchActionMessage, setBatchActionMessage] = useState('');

  useEffect(() => {
    const loadConfig = async () => {
      try {
        const res = await fetch(getApiUrl('/api/config'));
        if (!res.ok) return;
        const data = await res.json();
        if (data?.serverKeys) {
          setServerKeys({
            gemini: !!data.serverKeys.gemini,
            openai: !!data.serverKeys.openai,
            qwen: !!data.serverKeys.qwen,
            elevenlabs: !!data.serverKeys.elevenlabs,
            fal: !!data.serverKeys.fal,
            uploadpost: !!data.serverKeys.uploadpost,
          });
        }
      } catch (_) {
        // Non-blocking; local keys remain usable.
      }
    };
    loadConfig();
  }, []);

  useEffect(() => {
    setAutoshortsApprovals({});
    setAutoshortsApprovalFilter('all');
    setAutoshortsApprovalSummary(null);
    setAutoshortsApprovalReportPath('');
    setAutoshortsPublishPlan(null);
    setAutoshortsPublishPlanPath('');
    setAutoshortsReviewBundle(null);
    setAutoshortsReviewBundlePath('');
    setAutoshortsReviewBundleZipPath('');
    setAutoshortsBridgeReadiness(null);
  }, [autoshortsSelectedVideo]);

  // Sync state for original video playback
  const [syncedTime, setSyncedTime] = useState(0);
  const [isSyncedPlaying, setIsSyncedPlaying] = useState(false);
  const [syncTrigger, setSyncTrigger] = useState(0);

  const handleClipPlay = (startTime) => {
    setSyncedTime(startTime);
    setIsSyncedPlaying(true);
    setSyncTrigger(prev => prev + 1);
  };

  const handleClipPause = () => {
    setIsSyncedPlaying(false);
  };

  const fetchAutoshortsStatus = async () => {
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/status'));
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setAutoshortsStatus(data);
    } catch (e) {
      setAutoshortsError(e.message || 'gagal membaca status skill');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const runAutoshortsPreflight = async () => {
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/preflight'), { method: 'POST' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setAutoshortsPreflight(data);
    } catch (e) {
      setAutoshortsError(e.message || 'gagal preflight skill');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const runAutoshortsSafeCommand = async ({ command, dryRun = true, requireVideo = false }) => {
    const args = {};
    if (requireVideo) {
      if (!autoshortsSelectedVideo) {
        setAutoshortsError('Pilih video input terlebih dahulu.');
        return;
      }
      args.video_path = autoshortsSelectedVideo;
    }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    setAutoshortsRunResult(null);
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/run'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ command, args, dry_run: dryRun }),
      });
      if (!res.ok) {
        const err = await res.json().catch(async () => ({ detail: await res.text() }));
        throw new Error(err?.detail || 'gagal menjalankan command');
      }
      const data = await res.json();
      setAutoshortsRunResult(data);
    } catch (e) {
      setAutoshortsError(e.message || 'gagal menjalankan command');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const fetchAutoshortsArtifacts = async (kind = 'artifacts') => {
    if (!autoshortsSelectedVideo) {
      setAutoshortsError('Pilih video input terlebih dahulu.');
      return;
    }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      let path = '/api/autoshorts/artifacts';
      if (kind === 'transcript') path = '/api/autoshorts/transcript?limit=20';
      if (kind === 'clips') path = '/api/autoshorts/clips?limit=20';
      const sep = path.includes('?') ? '&' : '?';
      const res = await fetch(getApiUrl(`${path}${sep}video_path=${encodeURIComponent(autoshortsSelectedVideo)}`));
      if (!res.ok) {
        const err = await res.json().catch(async () => ({ detail: await res.text() }));
        throw new Error(err?.detail || 'gagal membaca artifact');
      }
      const data = await res.json();
      if (kind === 'artifacts') setAutoshortsArtifacts(data);
      if (kind === 'transcript') setAutoshortsTranscript(data);
      if (kind === 'clips') {
        setAutoshortsClipCandidates(data);
        setAutoshortsSelectedCandidate(null);
        await loadAutoshortsApprovals();
        await loadAutoshortsApprovalSummary();
      }
    } catch (e) {
      setAutoshortsError(e.message || 'gagal membaca artifact');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const runAutoshortsCandidateAction = async (action) => {
    if (!autoshortsSelectedVideo) {
      setAutoshortsError('Pilih video input terlebih dahulu.');
      return;
    }
    const selectedId = autoshortsSelectedCandidate?.id;
    if (!selectedId) {
      setAutoshortsError('Pilih candidate clip terlebih dahulu.');
      return;
    }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    setAutoshortsCandidateActionResult(null);
    try {
      const res = await fetch(getApiUrl(`/api/autoshorts/${action}`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ video_path: autoshortsSelectedVideo, clip_id: selectedId }),
      });
      if (!res.ok) {
        const err = await res.json().catch(async () => ({ detail: await res.text() }));
        throw new Error(err?.detail || `gagal ${action} candidate`);
      }
      const data = await res.json();
      setAutoshortsCandidateActionResult(data);
    } catch (e) {
      setAutoshortsError(e.message || `gagal ${action} candidate`);
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const refreshCandidateArtifacts = async () => {
    if (!autoshortsSelectedVideo) {
      setAutoshortsError('Pilih video input terlebih dahulu.');
      return;
    }
    const selectedId = autoshortsSelectedCandidate?.id;
    if (!selectedId) {
      setAutoshortsError('Pilih candidate clip terlebih dahulu.');
      return;
    }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(
        getApiUrl(`/api/autoshorts/candidate-artifacts?video_path=${encodeURIComponent(autoshortsSelectedVideo)}&clip_id=${encodeURIComponent(selectedId)}`)
      );
      if (!res.ok) {
        const err = await res.json().catch(async () => ({ detail: await res.text() }));
        throw new Error(err?.detail || 'gagal membaca candidate artifacts');
      }
      const data = await res.json();
      setAutoshortsCandidateArtifacts(data);
    } catch (e) {
      setAutoshortsError(e.message || 'gagal membaca candidate artifacts');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const getCandidateApprovalStatus = (clipId) => {
    const row = autoshortsApprovals[String(clipId)];
    if (!row) return 'pending';
    return row.approved ? 'approved' : 'rejected';
  };

  const setCandidateApproval = (clipId, approved) => {
    setAutoshortsApprovals((prev) => ({
      ...prev,
      [String(clipId)]: {
        ...(prev[String(clipId)] || {}),
        clip_id: String(clipId),
        approved: !!approved,
      },
    }));
  };

  const setCandidateApprovalNote = (clipId, note) => {
    setAutoshortsApprovals((prev) => ({
      ...prev,
      [String(clipId)]: {
        ...(prev[String(clipId)] || {}),
        clip_id: String(clipId),
        approved: prev[String(clipId)]?.approved ?? false,
        note: String(note || '').slice(0, 500),
      },
    }));
  };

  const loadAutoshortsApprovals = async () => {
    if (!autoshortsSelectedVideo) return;
    try {
      const res = await fetch(getApiUrl(`/api/autoshorts/approvals?video_path=${encodeURIComponent(autoshortsSelectedVideo)}`));
      if (!res.ok) return;
      const data = await res.json();
      const mapped = {};
      (data?.approvals || []).forEach((row) => {
        const id = String(row?.clip_id || '');
        if (!id) return;
        mapped[id] = {
          clip_id: id,
          approved: !!row?.approved,
          note: String(row?.note || ''),
          updated_at: row?.updated_at,
        };
      });
      setAutoshortsApprovals(mapped);
    } catch (_) {
      // non-blocking
    }
  };

  const saveAutoshortsApprovals = async () => {
    if (!autoshortsSelectedVideo) {
      setAutoshortsError('Pilih video input terlebih dahulu.');
      return;
    }
    const approvals = Object.values(autoshortsApprovals).map((row) => ({
      clip_id: row.clip_id,
      approved: !!row.approved,
      note: String(row.note || ''),
    }));
    if (approvals.length === 0) {
      setAutoshortsError('Belum ada approval yang diubah.');
      return;
    }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/approvals/bulk'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ video_path: autoshortsSelectedVideo, approvals }),
      });
      if (!res.ok) {
        const err = await res.json().catch(async () => ({ detail: await res.text() }));
        throw new Error(err?.detail || 'gagal simpan approvals');
      }
      await loadAutoshortsApprovals();
      await loadAutoshortsApprovalSummary();
    } catch (e) {
      setAutoshortsError(e.message || 'gagal simpan approvals');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const loadAutoshortsApprovalSummary = async () => {
    if (!autoshortsSelectedVideo) return;
    try {
      const res = await fetch(getApiUrl(`/api/autoshorts/approval-summary?video_path=${encodeURIComponent(autoshortsSelectedVideo)}`));
      if (!res.ok) return;
      const data = await res.json();
      setAutoshortsApprovalSummary(data?.summary || null);
    } catch (_) {
      // non-blocking
    }
  };

  const exportAutoshortsApprovalReport = async () => {
    if (!autoshortsSelectedVideo) {
      setAutoshortsError('Pilih video input terlebih dahulu.');
      return;
    }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/approval-report'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ video_path: autoshortsSelectedVideo, format: 'json' }),
      });
      if (!res.ok) {
        const err = await res.json().catch(async () => ({ detail: await res.text() }));
        throw new Error(err?.detail || 'gagal export approval report');
      }
      const data = await res.json();
      setAutoshortsApprovalReportPath(data?.report_path || data?.json_report_path || '');
      if (data?.summary) setAutoshortsApprovalSummary(data.summary);
    } catch (e) {
      setAutoshortsError(e.message || 'gagal export approval report');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const loadAutoshortsPublishPlan = async () => {
    if (!autoshortsSelectedVideo) return;
    try {
      const res = await fetch(getApiUrl(`/api/autoshorts/publish-plan?video_path=${encodeURIComponent(autoshortsSelectedVideo)}`));
      if (!res.ok) return;
      const data = await res.json();
      setAutoshortsPublishPlan(data);
      setAutoshortsPublishPlanPath(data?.plan_file || '');
    } catch (_) {
      // non-blocking
    }
  };

  const buildAutoshortsPublishPlan = async () => {
    if (!autoshortsSelectedVideo) {
      setAutoshortsError('Pilih video input terlebih dahulu.');
      return;
    }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/publish-plan'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          video_path: autoshortsSelectedVideo,
          platforms: ['tiktok', 'instagram', 'youtube'],
          timezone: 'Asia/Jakarta',
          start_at: null,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(async () => ({ detail: await res.text() }));
        throw new Error(err?.detail || 'gagal build draft publish plan');
      }
      const data = await res.json();
      setAutoshortsPublishPlan(data);
      setAutoshortsPublishPlanPath(data?.plan_file || '');
    } catch (e) {
      setAutoshortsError(e.message || 'gagal build draft publish plan');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const updateAutoshortsPublishPlanItem = async (clipId, updates) => {
    if (!autoshortsSelectedVideo) return;
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/publish-plan/item'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ video_path: autoshortsSelectedVideo, clip_id: clipId, updates }),
      });
      if (!res.ok) {
        const err = await res.json().catch(async () => ({ detail: await res.text() }));
        throw new Error(err?.detail || 'gagal simpan plan item');
      }
      const data = await res.json();
      setAutoshortsPublishPlan(data);
      setAutoshortsPublishPlanPath(data?.plan_file || '');
    } catch (e) {
      setAutoshortsError(e.message || 'gagal simpan plan item');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const loadAutoshortsReviewBundle = async () => {
    if (!autoshortsSelectedVideo) return;
    try {
      const res = await fetch(getApiUrl(`/api/autoshorts/review-bundle?video_path=${encodeURIComponent(autoshortsSelectedVideo)}`));
      if (!res.ok) return;
      const data = await res.json();
      setAutoshortsReviewBundle(data);
      setAutoshortsReviewBundlePath(data?.bundle_dir || '');
    } catch (_) {
      // non-blocking
    }
  };

  const exportAutoshortsReviewBundle = async () => {
    if (!autoshortsSelectedVideo) {
      setAutoshortsError('Pilih video input terlebih dahulu.');
      return;
    }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/review-bundle'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          video_path: autoshortsSelectedVideo,
          include_previews: true,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(async () => ({ detail: await res.text() }));
        throw new Error(err?.detail || 'gagal export review bundle');
      }
      const data = await res.json();
      setAutoshortsReviewBundle(data);
      setAutoshortsReviewBundlePath(data?.bundle_dir || '');
    } catch (e) {
      setAutoshortsError(e.message || 'gagal export review bundle');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const exportAutoshortsReviewBundleZip = async () => {
    if (!autoshortsSelectedVideo) {
      setAutoshortsError('Pilih video input terlebih dahulu.');
      return;
    }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/review-bundle/zip'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ video_path: autoshortsSelectedVideo }),
      });
      if (!res.ok) {
        const err = await res.json().catch(async () => ({ detail: await res.text() }));
        throw new Error(err?.detail || 'gagal create zip review bundle');
      }
      const data = await res.json();
      setAutoshortsReviewBundleZipPath(data?.zip_path || '');
    } catch (e) {
      setAutoshortsError(e.message || 'gagal create zip review bundle');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const checkAutoshortsBridgeReadiness = async () => {
    if (!autoshortsSelectedVideo) {
      setAutoshortsError('Pilih video input terlebih dahulu.');
      return;
    }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl(`/api/autoshorts/bridge-ready?video_path=${encodeURIComponent(autoshortsSelectedVideo)}`));
      if (!res.ok) {
        const err = await res.json().catch(async () => ({ detail: await res.text() }));
        throw new Error(err?.detail || 'gagal cek readiness');
      }
      const data = await res.json();
      setAutoshortsBridgeReadiness(data);
    } catch (e) {
      setAutoshortsError(e.message || 'gagal cek readiness');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const fetchAutoshortsInputVideos = async () => {
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/input-videos'));
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setAutoshortsInputVideos(Array.isArray(data.videos) ? data.videos : []);
    } catch (e) {
      setAutoshortsError(e.message || 'gagal membaca input videos');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const importAutoshortsVideo = async () => {
    if (!autoshortsLocalPath.trim()) {
      setAutoshortsError('path video lokal wajib diisi');
      return;
    }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/import-video'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          source_path: autoshortsLocalPath.trim(),
          overwrite: autoshortsOverwrite,
        }),
      });
      if (!res.ok) {
        const text = await res.text();
        throw new Error(text);
      }
      const data = await res.json();
      setAutoshortsPreflight({
        ok: true,
        checks: { import: true },
        missing_env: [],
        safe_to_run: autoshortsStatus?.safe_to_run || false,
        import_result: data,
      });
      await fetchAutoshortsInputVideos();
    } catch (e) {
      setAutoshortsError(e.message || 'gagal import video');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const toggleResultClipSelect = (clipIndex) => {
    const key = `clip_${clipIndex + 1}`;
    setSelectedResultClips((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const runResultBatchAction = async (action) => {
    const clipIds = Object.entries(selectedResultClips).filter(([, v]) => v).map(([k]) => k);
    if (!jobId || clipIds.length === 0) return;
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
      if (!res.ok) {
        throw new Error(data?.detail || 'Batch action gagal');
      }
      const summary = data?.summary || {};
      setBatchActionMessage(`Sukses ${summary.success || 0} • Gagal ${summary.failed || 0} • Skip ${summary.skipped || 0}`);
      setSelectedResultClips({});
      if (jobId) {
        const refreshed = await pollJob(jobId);
        if (refreshed?.result?.clips) {
          setResults({ ...(results || {}), clips: refreshed.result.clips });
        }
      }
    } catch (e) {
      setBatchActionMessage(`Gagal: ${e.message}`);
    } finally {
      setBatchActionLoading(false);
    }
  };

  // Session Recovery: Restore on mount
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
        if (session.activeTab) setActiveTab(session.activeTab);
        // If was processing, resume polling; if complete/error, just show results
        setStatus(session.status === 'processing' ? 'processing' : session.status);
        setSessionRecovered(true);
        setTimeout(() => setSessionRecovered(false), 5000);
      }
    } catch (e) {
      localStorage.removeItem(SESSION_KEY);
    }
  }, []);

  // Session Recovery: Save state changes
  useEffect(() => {
    if (status === 'idle') {
      localStorage.removeItem(SESSION_KEY);
      return;
    }
    try {
      const sessionData = {
        jobId,
        status,
        results,
        logs,
        advancedProgress,
        processingMedia: processingMedia?.type === 'url' ? processingMedia : null,
        activeTab,
        jobMeta,
        timestamp: Date.now()
      };
      localStorage.setItem(SESSION_KEY, JSON.stringify(sessionData));
    } catch (e) {
      // localStorage full or serialization error - ignore
    }
  }, [jobId, status, results, logs, advancedProgress, activeTab, jobMeta]);

  useEffect(() => {
    // Encrypt Gemini Key too for consistency if desired, but user asked specifically about Social integration not saving well.
    // For now keeping gemini plain for compatibility unless requested.
    if (apiKey) localStorage.setItem('gemini_key', apiKey);
  }, [apiKey]);

  useEffect(() => {
    localStorage.setItem('ai_provider', aiProvider);
  }, [aiProvider]);

  useEffect(() => {
    setOpenaiKeyDraft(openaiKey || '');
  }, [openaiKey]);

  useEffect(() => {
    setQwenKeyDraft(qwenKey || '');
  }, [qwenKey]);

  const saveOpenaiKey = () => {
    const value = openaiKeyDraft.trim();
    setOpenaiKey(value);
    if (value) {
      localStorage.setItem('openaiKey_v1', encrypt(value));
    } else {
      localStorage.removeItem('openaiKey_v1');
    }
  };

  const saveQwenKey = () => {
    const value = qwenKeyDraft.trim();
    setQwenKey(value);
    if (value) {
      localStorage.setItem('qwenKey_v1', encrypt(value));
    } else {
      localStorage.removeItem('qwenKey_v1');
    }
  };

  useEffect(() => {
    if (uploadPostKey) {
      localStorage.setItem('uploadPostKey_v3', encrypt(uploadPostKey));
    }
    if (uploadUserId) {
      localStorage.setItem('uploadUserId', uploadUserId);
    }
  }, [uploadPostKey, uploadUserId]);

  useEffect(() => {
    if (elevenLabsKey) {
      localStorage.setItem('elevenLabsKey_v1', encrypt(elevenLabsKey));
    }
  }, [elevenLabsKey]);

  useEffect(() => {
    if (falKey) {
      localStorage.setItem('falKey_v1', encrypt(falKey));
    }
  }, [falKey]);

  useEffect(() => {
    if (uploadPostKey && userProfiles.length === 0) {
      fetchUserProfiles();
    }
  }, [uploadPostKey]);

  useEffect(() => {
    let interval;
    if ((status === 'processing' || status === 'complete') && jobId) {
      interval = setInterval(async () => {
        try {
          const data = await pollJob(jobId);
          console.log("Job status:", data);

          // Update results if available (real-time)
          if (data.result) {
            setResults(data.result);
          }
          setJobMeta({
            progress_pct: Number(data.progress_pct || 0),
            stage: data.stage || 'unknown',
            rendered_clips: Number(data.rendered_clips || 0),
            total_clips: data.total_clips ?? null,
            eta_seconds: data.eta_seconds ?? null,
            provider: data.provider || null,
            provider_model: data.provider_model || data.providerModel || null,
          });

          if (data.status === 'completed') {
            setStatus('complete');
            clearInterval(interval);
          } else if (data.status === 'failed') {
            setStatus('error');
            const errorMsg = data.error || (data.logs && data.logs.length > 0 ? data.logs[data.logs.length - 1] : "Process failed");
            setLogs(prev => [...prev, "Error: " + errorMsg]);
            clearInterval(interval);
          } else if (data.status === 'paused') {
            setStatus('paused');
            const incomingLogs = Array.isArray(data.logs) ? data.logs : [];
            const safeLogs = incomingLogs.length > 0
              ? incomingLogs
              : [`Job dijeda pada stage ${data.stage || 'unknown'}.`];
            setLogs(safeLogs);
            setAdvancedProgress(parseAdvancedProgress(safeLogs));
            clearInterval(interval);
          } else {
            // Update logs if available
            const incomingLogs = Array.isArray(data.logs) ? data.logs : [];
            const fallbackLogs = incomingLogs.length > 0
              ? incomingLogs
              : [`Stage: ${data.stage || 'queued'} • Progress: ${Math.round(Number(data.progress_pct || 0))}%`];
            setLogs(fallbackLogs);
            setAdvancedProgress(parseAdvancedProgress(fallbackLogs));
          }
        } catch (e) {
          console.error("Polling error", e);
          setLogs((prev) => {
            const msg = `Polling status gagal: ${e.message || 'unknown error'}`;
            if (prev[prev.length - 1] === msg) return prev;
            return [...prev, msg];
          });
        }
      }, 2000);
    }
    return () => clearInterval(interval);
  }, [status, jobId]);


  const fetchUserProfiles = async () => {
    if (!uploadPostKey) return;
    try {
      const res = await fetch(getApiUrl('/api/social/user'), {
        headers: { 'X-Upload-Post-Key': uploadPostKey }
      });
      if (!res.ok) throw new Error("Gagal mengambil data");
      const data = await res.json();
      if (data.profiles && data.profiles.length > 0) {
        setUserProfiles(data.profiles);
        // Auto select first if none selected
        if (!uploadUserId) {
          setUploadUserId(data.profiles[0].username);
        }
      } else {
        alert("Tidak ada profil ditemukan untuk API key ini.");
      }
    } catch (e) {
      alert("Gagal mengambil profil pengguna. Silakan cek key.");
      console.error(e);
    }
  };

  const handleProcess = async (data) => {
    const providerKey = aiProvider === 'gemini' ? apiKey : aiProvider === 'openai' ? openaiKey : qwenKey;
    const serverHasProviderKey = aiProvider === 'gemini'
      ? serverKeys.gemini
      : aiProvider === 'openai'
        ? serverKeys.openai
        : serverKeys.qwen;
    if (!providerKey && !serverHasProviderKey) {
      setShowKeyModal(true);
      return;
    }
    setStatus('processing');
    setLogs(["Memulai proses..."]);
    setResults(null);
    setProcessingMedia(data);

    try {
      let body;
      const headers = { 'X-AI-Provider': aiProvider };
      if (aiProvider === 'gemini' && providerKey) headers['X-Gemini-Key'] = providerKey;
      if (aiProvider === 'openai' && providerKey) headers['X-OpenAI-Key'] = providerKey;
      if (aiProvider === 'qwen' && providerKey) headers['X-Qwen-Key'] = providerKey;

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
        body
      });

      if (!res.ok) throw new Error(await res.text());
      const resData = await res.json();
      setJobId(resData.job_id);

    } catch (e) {
      setStatus('error');
      setLogs(l => [...l, `Error starting job: ${e.message}`]);
    }
  };

  const handleReset = () => {
    setStatus('idle');
    setJobId(null);
    setResults(null);
    setLogs([]);
    setProcessingMedia(null);
    setJobMeta({ progress_pct: 0, stage: 'queued', rendered_clips: 0, total_clips: null, eta_seconds: null, provider: null, provider_model: null });
    setAdvancedProgress({
      latest: '',
      taskLabel: 'Menunggu log proses',
      downloadPct: null,
      transcribePct: null,
      renderCurrent: null,
      renderTotal: null,
    });
    localStorage.removeItem(SESSION_KEY);
  };

  const handlePauseJob = async () => {
    if (!jobId) return;
    try {
      const res = await fetch(getApiUrl(`/api/job/${jobId}/stop`), { method: 'POST' });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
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
      setStatus('processing');
      setLogs((prev) => [...prev, 'Job dilanjutkan kembali.']);
    } catch (e) {
      setLogs((prev) => [...prev, `Gagal resume: ${e.message}`]);
    }
  };

  const handleDeleteJob = async () => {
    if (!jobId) return;
    try {
      const res = await fetch(getApiUrl(`/api/job/${jobId}`), { method: 'DELETE' });
      if (!res.ok) throw new Error(await res.text());
      handleReset();
    } catch (e) {
      setLogs((prev) => [...prev, `Gagal hapus job: ${e.message}`]);
    }
  };

  const fetchDrafts = async () => {
    setDraftsLoading(true);
    setDraftsError('');
    try {
      const res = await fetch(getApiUrl('/api/drafts?limit=20&offset=0'));
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      setDrafts(Array.isArray(data.drafts) ? data.drafts : []);
    } catch (e) {
      setDraftsError(`Gagal memuat draft: ${e.message}`);
    } finally {
      setDraftsLoading(false);
    }
  };

  const handleOpenDrafts = () => {
    setShowDraftsPanel(true);
    fetchDrafts();
  };

  const loadDraft = async (draftId) => {
    try {
      setDraftsError('');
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

      if (finalData?.source_url) {
        setProcessingMedia({ type: 'url', payload: finalData.source_url });
      }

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

  // --- UI Components ---

  const Sidebar = () => (
    <div className="w-20 lg:w-64 bg-surface border-r border-white/5 flex flex-col h-full shrink-0 transition-all duration-300">
      <div className="p-6 flex items-center gap-3">
        <div className="w-8 h-8 bg-white/5 rounded-lg flex items-center justify-center shrink-0 overflow-hidden border border-white/5">
          <img src="/logo-hpb.png" alt="Logo" className="w-full h-full object-cover" />
        </div>
        <span className="font-bold text-lg text-white hidden lg:block tracking-tight">Hits Pemuda Batak</span>
      </div>

      <nav className="flex-1 px-4 py-4 space-y-2">
        <button
          onClick={() => setActiveTab('dashboard')}
          className={`w-full flex items-center gap-3 px-3 py-3 rounded-xl transition-colors ${activeTab === 'dashboard' ? 'bg-primary/10 text-primary' : 'text-zinc-400 hover:text-white hover:bg-white/5'}`}
        >
          <LayoutDashboard size={20} />
          <span className="font-medium hidden lg:block">Generator Klip</span>
        </button>

        <button
          onClick={() => setActiveTab('saasshorts')}
          className={`w-full flex items-center gap-3 px-3 py-3 rounded-xl transition-colors ${activeTab === 'saasshorts' ? 'bg-violet-500/10 text-violet-400' : 'text-zinc-400 hover:text-white hover:bg-white/5'}`}
        >
          <Sparkles size={20} />
          <span className="font-medium hidden lg:block">AI Shorts</span>
        </button>

        <button
          onClick={() => setActiveTab('ai-video')}
          className={`w-full flex items-center gap-3 px-3 py-3 rounded-xl transition-colors ${activeTab === 'ai-video' ? 'bg-primary/10 text-primary' : 'text-zinc-400 hover:text-white hover:bg-white/5'}`}
        >
          <FileVideo size={20} />
          <span className="font-medium hidden lg:block">AI Video</span>
        </button>

        <button
          onClick={() => setActiveTab('ai-agent')}
          className={`w-full flex items-center gap-3 px-3 py-3 rounded-xl transition-colors ${activeTab === 'ai-agent' ? 'bg-emerald-500/10 text-emerald-400' : 'text-zinc-400 hover:text-white hover:bg-white/5'}`}
        >
          <Bot size={20} />
          <span className="font-medium hidden lg:block">Agen AI</span>
        </button>

        <button
          onClick={() => setActiveTab('ugc-gallery')}
          className={`w-full flex items-center gap-3 px-3 py-3 rounded-xl transition-colors ${activeTab === 'ugc-gallery' ? 'bg-violet-500/10 text-violet-400' : 'text-zinc-400 hover:text-white hover:bg-white/5'}`}
        >
          <LayoutGrid size={20} />
          <span className="font-medium hidden lg:block">Galeri UGC</span>
        </button>

        <button
          onClick={() => setActiveTab('thumbnails')}
          className={`w-full flex items-center gap-3 px-3 py-3 rounded-xl transition-colors ${activeTab === 'thumbnails' ? 'bg-primary/10 text-primary' : 'text-zinc-400 hover:text-white hover:bg-white/5'}`}
        >
          <Image size={20} />
          <span className="font-medium hidden lg:block">YouTube Studio</span>
        </button>

        <button
          onClick={() => setActiveTab('gallery')}
          className={`w-full flex items-center gap-3 px-3 py-3 rounded-xl transition-colors ${activeTab === 'gallery' ? 'bg-primary/10 text-primary' : 'text-zinc-400 hover:text-white hover:bg-white/5'}`}
        >
          <LayoutGrid size={20} />
          <span className="font-medium hidden lg:block">Galeri Klip</span>
        </button>

        <button
          onClick={() => setActiveTab('observability')}
          className={`w-full flex items-center gap-3 px-3 py-3 rounded-xl transition-colors ${activeTab === 'observability' ? 'bg-blue-500/10 text-blue-400' : 'text-zinc-400 hover:text-white hover:bg-white/5'}`}
        >
          <TrendingUp size={20} />
          <span className="font-medium hidden lg:block">Monitoring</span>
        </button>

        <button
          onClick={() => setActiveTab('settings')}
          className={`w-full flex items-center gap-3 px-3 py-3 rounded-xl transition-colors ${activeTab === 'settings' ? 'bg-primary/10 text-primary' : 'text-zinc-400 hover:text-white hover:bg-white/5'}`}
        >
          <Settings size={20} />
          <span className="font-medium hidden lg:block">Pengaturan</span>
        </button>
      </nav>

      <div className="p-4 border-t border-white/5 space-y-2">
        <a
          href="#"
          onClick={(e) => { e.preventDefault(); localStorage.removeItem('openshorts_skip_landing'); window.location.hash = ''; window.location.reload(); }}
          className="flex items-center gap-2 p-3 bg-white/5 hover:bg-white/10 rounded-xl transition-colors group"
        >
          <div className="w-8 h-8 rounded-full bg-primary/20 text-primary flex items-center justify-center shrink-0">
            <Globe size={16} />
          </div>
          <div className="hidden lg:block overflow-hidden">
            <p className="text-sm font-bold text-white leading-none mb-0.5">Landing Page</p>
            <p className="text-[10px] text-zinc-400 group-hover:text-zinc-300 transition-colors truncate">Lihat situs</p>
          </div>
        </a>
        <a
          href="https://github.com/mutonby/openshorts"
          target="_blank"
          rel="noopener noreferrer"
          className="flex items-center gap-2 p-3 bg-white/5 hover:bg-white/10 rounded-xl transition-colors group"
        >
          <div className="w-8 h-8 rounded-full bg-white text-black flex items-center justify-center shrink-0">
            <svg height="20" viewBox="0 0 16 16" version="1.1" width="20" aria-hidden="true"><path fillRule="evenodd" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"></path></svg>
          </div>
          <div className="hidden lg:block overflow-hidden">
            <p className="text-sm font-bold text-white leading-none mb-0.5">Open Source</p>
            <p className="text-[10px] text-zinc-400 group-hover:text-zinc-300 transition-colors truncate">Free & Community Driven</p>
          </div>
        </a>
      </div>
    </div>
  );

  return (
    <div className="flex h-screen bg-background overflow-hidden selection:bg-primary/30">
      <Sidebar />

      <main className="flex-1 flex flex-col h-full overflow-hidden relative">
        {/* Background Gradients */}
        <div className="absolute inset-0 overflow-hidden -z-10 pointer-events-none">
          <div className="absolute -top-[10%] -right-[10%] w-[50%] h-[50%] bg-primary/5 rounded-full blur-[120px]" />
        </div>

        {/* Top Header */}
        <header className="h-16 border-b border-white/5 bg-background/50 backdrop-blur-md flex items-center justify-between px-6 shrink-0 z-10">
          <div className="flex items-center gap-4">
            {activeTab === 'dashboard' && (
              <button
                onClick={handleOpenDrafts}
                className="flex items-center gap-2 text-sm text-zinc-400 hover:text-white transition-colors"
              >
                <History size={16} />
                <span className="hidden sm:inline">Draft</span>
              </button>
            )}
            {status !== 'idle' && (
              <button
                onClick={handleReset}
                className="flex items-center gap-2 text-sm text-zinc-400 hover:text-white transition-colors"
              >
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
              <UserProfileSelector
                profiles={userProfiles}
                selectedUserId={uploadUserId}
                onSelect={setUploadUserId}
              />
            )}

            {!((aiProvider === 'gemini' ? apiKey : aiProvider === 'openai' ? openaiKey : qwenKey) || (aiProvider === 'gemini' ? serverKeys.gemini : aiProvider === 'openai' ? serverKeys.openai : serverKeys.qwen)) && (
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

        {/* Persistent Missing Keys Banner — visible on every screen */}
        {!((aiProvider === 'gemini' ? apiKey : aiProvider === 'openai' ? openaiKey : qwenKey) || (aiProvider === 'gemini' ? serverKeys.gemini : aiProvider === 'openai' ? serverKeys.openai : serverKeys.qwen)) && activeTab !== 'settings' && (
          <div className="mx-6 mt-3 p-3 bg-amber-500/10 border border-amber-500/30 rounded-xl flex items-center justify-between gap-4 shrink-0 animate-[fadeIn_0.3s_ease-out]">
            <div className="flex items-center gap-3 text-sm text-amber-200">
              <KeyRound size={16} className="shrink-0 text-amber-400" />
              <div>
                <span className="font-semibold">API key wajib belum lengkap.</span>{' '}
                <span className="text-amber-200/80">
                  {`Atur API key ${aiProvider.toUpperCase()} untuk memakai Hits Pemuda Batak.`}
                </span>
              </div>
            </div>
            <button
              onClick={() => setActiveTab('settings')}
              className="shrink-0 text-xs font-medium px-3 py-1.5 rounded-lg bg-amber-500 hover:bg-amber-400 text-black transition-colors"
            >
              Buka Pengaturan
            </button>
          </div>
        )}

        {/* Session Recovery Banner */}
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

        {/* Main Workspace */}
        <div className="flex-1 overflow-hidden relative">

          {/* View: Settings */}
          {activeTab === 'settings' && (
            <div className="h-full overflow-y-auto p-8 max-w-2xl mx-auto animate-[fadeIn_0.3s_ease-out]">
              <div className="flex items-center justify-between mb-8">
                <h1 className="text-2xl font-bold">Pengaturan</h1>
                <div className="px-3 py-1 bg-green-500/10 border border-green-500/20 rounded-full text-[10px] text-green-400 font-medium flex items-center gap-2">
                  <Shield size={12} /> Privasi: key hanya tersimpan di browser Anda (dikirim ke backend hanya untuk proses)
                </div>
              </div>
              <div className="glass-panel p-6 mb-8">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-lg font-semibold">AI Provider (Clip Generator)</h2>
                  <span className="text-[10px] bg-violet-500/10 border border-violet-500/20 px-2 py-0.5 rounded text-violet-400 uppercase tracking-wider">New</span>
                </div>
                <p className="text-xs text-zinc-500 mb-4 leading-relaxed">
                  Pilih provider AI untuk analisis Clip Generator. Fitur lain tetap memakai konfigurasi masing-masing.
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 mb-4">
                  {[
                    { id: 'gemini', label: 'Gemini', desc: 'Stabil untuk semua fitur AI saat ini.' },
                    { id: 'openai', label: 'OpenAI', desc: 'Dipakai untuk analisis Clip Generator.' },
                    { id: 'qwen', label: 'Qwen', desc: 'Alternatif cepat untuk analisis Clip Generator.' },
                  ].map((p) => (
                    <button
                      key={p.id}
                      onClick={() => setAiProvider(p.id)}
                      className={`text-left p-3 rounded-xl border transition-colors ${aiProvider === p.id ? 'bg-primary/10 border-primary/30 text-white' : 'bg-white/5 border-white/10 text-zinc-300 hover:bg-white/10'}`}
                    >
                      <div className="font-semibold">{p.label}</div>
                      <div className="text-xs text-zinc-500 mt-1">{p.desc}</div>
                    </button>
                  ))}
                </div>

                {aiProvider === 'gemini' && <KeyInput onKeySet={setApiKey} savedKey={apiKey} />}

                {aiProvider === 'openai' && (
                  <div className="space-y-2">
                    <label className="block text-sm text-zinc-400">API Key OpenAI</label>
                    <div className="flex gap-2">
                      <input
                        type="password"
                        value={openaiKeyDraft}
                        onChange={(e) => setOpenaiKeyDraft(e.target.value)}
                        className="input-field"
                        placeholder="sk-..."
                      />
                      <button
                        onClick={saveOpenaiKey}
                        disabled={openaiKeyDraft.trim() === (openaiKey || '').trim()}
                        className={`px-6 rounded-xl font-medium transition-all flex items-center gap-2 ${openaiKeyDraft.trim() === (openaiKey || '').trim() ? 'bg-green-500/20 text-green-400 cursor-default' : 'bg-primary hover:bg-blue-600 text-white shadow-lg shadow-primary/20'}`}
                      >
                        {openaiKeyDraft.trim() === (openaiKey || '').trim() ? <><Check size={18} />Siap</> : 'Simpan Key'}
                      </button>
                    </div>
                  </div>
                )}

                {aiProvider === 'qwen' && (
                  <div className="space-y-2">
                    <label className="block text-sm text-zinc-400">API Key Qwen</label>
                    <div className="flex gap-2">
                      <input
                        type="password"
                        value={qwenKeyDraft}
                        onChange={(e) => setQwenKeyDraft(e.target.value)}
                        className="input-field"
                        placeholder="sk-..."
                      />
                      <button
                        onClick={saveQwenKey}
                        disabled={qwenKeyDraft.trim() === (qwenKey || '').trim()}
                        className={`px-6 rounded-xl font-medium transition-all flex items-center gap-2 ${qwenKeyDraft.trim() === (qwenKey || '').trim() ? 'bg-green-500/20 text-green-400 cursor-default' : 'bg-primary hover:bg-blue-600 text-white shadow-lg shadow-primary/20'}`}
                      >
                        {qwenKeyDraft.trim() === (qwenKey || '').trim() ? <><Check size={18} />Siap</> : 'Simpan Key'}
                      </button>
                    </div>
                  </div>
                )}
              </div>

              <div className="glass-panel p-6 mt-8">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-lg font-semibold">Integrasi Media Sosial</h2>
                  <span className="text-[10px] bg-white/5 border border-white/10 px-2 py-0.5 rounded text-zinc-400 uppercase tracking-wider">Opsional</span>
                </div>
                <p className="text-xs text-zinc-500 mb-6 leading-relaxed">
                  Opsional untuk mempublikasikan klip ke TikTok, Instagram Reels, dan YouTube Shorts via <strong>Upload-Post</strong>.
                  Termasuk <strong>paket gratis</strong> (tanpa kartu kredit).
                </p>
                <div className="space-y-4">
                  <label className="block text-sm text-zinc-400">API Key Upload-Post</label>
                  <div className="flex gap-2">
                    <input
                      type="password"
                      value={uploadPostKey}
                      onChange={(e) => setUploadPostKey(e.target.value)}
                      className="input-field"
                      placeholder="ey..."
                    />
                    <button onClick={fetchUserProfiles} className="btn-primary py-2 px-4 text-sm">
                      Hubungkan
                    </button>
                  </div>
                  <p className="text-xs text-zinc-500 leading-relaxed">
                    Hubungkan akun Upload-Post untuk publikasi sekali klik.
                    <div className="mt-3 grid grid-cols-1 sm:grid-cols-3 gap-2">
                      <a href="https://app.upload-post.com/login" target="_blank" rel="noopener noreferrer" className="p-2 border border-white/5 rounded-lg hover:bg-white/5 transition-colors flex flex-col gap-1">
                        <span className="text-zinc-400 font-medium">1. Login</span>
                        <span className="text-[10px] text-zinc-600">Daftar akun</span>
                      </a>
                      <a href="https://app.upload-post.com/manage-users" target="_blank" rel="noopener noreferrer" className="p-2 border border-white/5 rounded-lg hover:bg-white/5 transition-colors flex flex-col gap-1">
                        <span className="text-zinc-400 font-medium">2. Profil</span>
                        <span className="text-[10px] text-zinc-600">Buat & hubungkan</span>
                      </a>
                      <a href="https://app.upload-post.com/api-keys" target="_blank" rel="noopener noreferrer" className="p-2 border border-white/5 rounded-lg hover:bg-white/5 transition-colors flex flex-col gap-1">
                        <span className="text-zinc-400 font-medium">3. API Key</span>
                        <span className="text-[10px] text-zinc-600">Buat key</span>
                      </a>
                    </div>
                    <br />
                    <span className="text-zinc-600 italic">
                      Key hanya disimpan di browser Anda. Key dikirim ke backend hanya untuk memproses permintaan, tidak pernah disimpan di server.
                    </span>
                  </p>
                </div>
              </div>

              <div className="glass-panel p-6 mt-8">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-lg font-semibold">Terjemahan Video</h2>
                  <span className="text-[10px] bg-white/5 border border-white/5 px-2 py-0.5 rounded text-zinc-500 uppercase tracking-wider">Opsional</span>
                </div>
                <p className="text-xs text-zinc-500 mb-6 leading-relaxed">
                  Terjemahkan klip ke berbagai bahasa menggunakan sulih suara AI <strong>ElevenLabs</strong>.
                  Menerjemahkan suara otomatis sambil mempertahankan karakter suara asli.
                </p>
                <div className="space-y-4">
                  <label className="block text-sm text-zinc-400">API Key ElevenLabs</label>
                  <div className="flex gap-2">
                    <input
                      type="password"
                      value={elevenLabsKey}
                      onChange={(e) => setElevenLabsKey(e.target.value)}
                      className="input-field"
                      placeholder="sk_..."
                    />
                    <button
                      onClick={() => {
                        if (elevenLabsKey) {
                          localStorage.setItem('elevenLabsKey_v1', encrypt(elevenLabsKey));
                          alert('API Key ElevenLabs tersimpan!');
                        }
                      }}
                      className="btn-primary py-2 px-4 text-sm"
                    >
                      Simpan
                    </button>
                  </div>
                  <p className="text-xs text-zinc-500 leading-relaxed">
                    Ambil API key dari ElevenLabs untuk mengaktifkan terjemahan video.
                    <div className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-2">
                      <a href="https://elevenlabs.io/sign-up" target="_blank" rel="noopener noreferrer" className="p-2 border border-white/5 rounded-lg hover:bg-white/5 transition-colors flex flex-col gap-1">
                        <span className="text-zinc-400 font-medium">1. Daftar</span>
                        <span className="text-[10px] text-zinc-600">Buat akun</span>
                      </a>
                      <a href="https://elevenlabs.io/app/settings/api-keys" target="_blank" rel="noopener noreferrer" className="p-2 border border-white/5 rounded-lg hover:bg-white/5 transition-colors flex flex-col gap-1">
                        <span className="text-zinc-400 font-medium">2. API Key</span>
                        <span className="text-[10px] text-zinc-600">Buat key</span>
                      </a>
                    </div>
                    <br />
                    <span className="text-zinc-600 italic">
                      Key hanya disimpan di browser Anda. Key dikirim ke backend hanya untuk memproses permintaan, tidak pernah disimpan di server.
                    </span>
                  </p>
                </div>
              </div>

              <div className="glass-panel p-6 mt-8">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-lg font-semibold">AI Shorts (UGC Videos)</h2>
                  <span className="text-[10px] bg-violet-500/10 border border-violet-500/20 px-2 py-0.5 rounded text-violet-400 uppercase tracking-wider">Baru</span>
                </div>
                <p className="text-xs text-zinc-500 mb-6 leading-relaxed">
                  Buat video gaya UGC dengan aktor AI untuk produk atau bisnis apa pun menggunakan <strong>fal.ai</strong>.
                  Cukup jelaskan produk Anda atau tempel URL. Membutuhkan API key fal.ai + ElevenLabs.
                </p>
                <div className="space-y-4">
                  <label className="block text-sm text-zinc-400">API Key fal.ai</label>
                  <div className="flex gap-2">
                    <input
                      type="password"
                      value={falKey}
                      onChange={(e) => setFalKey(e.target.value)}
                      className="input-field"
                      placeholder="fal_..."
                    />
                    <button
                      onClick={() => {
                        if (falKey) {
                          localStorage.setItem('falKey_v1', encrypt(falKey));
                          alert('API Key fal.ai tersimpan!');
                        }
                      }}
                      className="btn-primary py-2 px-4 text-sm"
                    >
                      Simpan
                    </button>
                  </div>
                  <p className="text-xs text-zinc-500 leading-relaxed">
                    Ambil API key dari fal.ai untuk mengaktifkan pembuatan video aktor AI.
                    <div className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-2">
                      <a href="https://fal.ai/dashboard/keys" target="_blank" rel="noopener noreferrer" className="p-2 border border-white/5 rounded-lg hover:bg-white/5 transition-colors flex flex-col gap-1">
                        <span className="text-zinc-400 font-medium">1. Daftar</span>
                        <span className="text-[10px] text-zinc-600">Buat akun fal.ai</span>
                      </a>
                      <a href="https://fal.ai/dashboard/keys" target="_blank" rel="noopener noreferrer" className="p-2 border border-white/5 rounded-lg hover:bg-white/5 transition-colors flex flex-col gap-1">
                        <span className="text-zinc-400 font-medium">2. API Key</span>
                        <span className="text-[10px] text-zinc-600">Buat key</span>
                      </a>
                    </div>
                    <br />
                    <span className="text-zinc-600 italic">
                      Key hanya disimpan di browser Anda. Dikirim ke backend hanya untuk memproses permintaan.
                    </span>
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* View: SaaS Shorts */}
          {activeTab === 'saasshorts' && (
            <SaaShortsTab geminiApiKey={apiKey} elevenLabsKey={elevenLabsKey} falKey={falKey} uploadPostKey={uploadPostKey} uploadUserId={uploadUserId} />
          )}

          {/* View: AI Agent */}
          {activeTab === 'ai-agent' && (
            <div className="h-full overflow-y-auto custom-scrollbar p-6 md:p-10 animate-[fadeIn_0.3s_ease-out]">
              <div className="max-w-4xl mx-auto space-y-8">

                {/* Header */}
                <div className="space-y-3">
                  <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-[11px] uppercase tracking-wider text-emerald-400 font-semibold">
                    <Bot size={12} /> Autonomous Skill
                  </div>
                  <h1 className="text-3xl md:text-4xl font-black bg-gradient-to-b from-white to-white/60 bg-clip-text text-transparent">
                    Tim Kliping Pribadi Anda
                  </h1>
                  <p className="text-zinc-400 text-base md:text-lg leading-relaxed max-w-2xl">
                    Taruh video di folder, lalu tim kliper AI akan memilih momen viral, mengedit, dan mengantrikan untuk persetujuan Anda — seperti punya tim editor short-form 24/7 di autopilot.
                  </p>
                </div>

                {/* Mobile-format warning */}
                <div className="p-4 rounded-xl border border-amber-500/30 bg-amber-500/10 flex items-start gap-3">
                  <Smartphone size={20} className="text-amber-400 shrink-0 mt-0.5" />
                  <div className="text-sm text-amber-100">
                    <p className="font-semibold text-amber-300 mb-1">Unggah video yang sudah vertikal (9:16) format mobile.</p>
                    <p className="text-amber-100/80 leading-relaxed">
                      Agen tidak melakukan reframing video horizontal. Pastikan semua video sumber direkam atau dipotong ke format mobile/portrait sebelum dimasukkan ke folder input.
                    </p>
                  </div>
                </div>

                {/* Workflow */}
                <div className="grid md:grid-cols-3 gap-4">
                  <div className="glass-panel p-5 space-y-2">
                    <div className="w-10 h-10 rounded-lg bg-emerald-500/10 text-emerald-400 flex items-center justify-center">
                      <Upload size={18} />
                    </div>
                    <h3 className="font-semibold text-white">1. Taruh video Anda</h3>
                    <p className="text-xs text-zinc-400 leading-relaxed">
                      Letakkan footage vertikal long-form di folder yang dipantau. Skill akan mengambil satu video per proses.
                    </p>
                  </div>

                  <div className="glass-panel p-5 space-y-2">
                    <div className="w-10 h-10 rounded-lg bg-emerald-500/10 text-emerald-400 flex items-center justify-center">
                      <Users size={18} />
                    </div>
                    <h3 className="font-semibold text-white">2. Kliper AI bekerja</h3>
                    <p className="text-xs text-zinc-400 leading-relaxed">
                      Whisper mentranskrip, Gemini 3 Flash mendeteksi momen viral, FFmpeg memotong tiap klip dan menambahkan overlay hook.
                    </p>
                  </div>

                  <div className="glass-panel p-5 space-y-2">
                    <div className="w-10 h-10 rounded-lg bg-emerald-500/10 text-emerald-400 flex items-center justify-center">
                      <CheckCircle2 size={18} />
                    </div>
                    <h3 className="font-semibold text-white">3. Anda validasi, lalu terbit</h3>
                    <p className="text-xs text-zinc-400 leading-relaxed">
                      Setujui kandidat yang Anda suka, lalu skill otomatis mempublikasikannya ke TikTok, Reels, dan YouTube Shorts via Upload-Post.
                    </p>
                  </div>
                </div>

                {/* Repo CTA */}
                <div className="glass-panel p-6 md:p-8 space-y-5">
                  <div className="flex items-start justify-between gap-4 flex-wrap">
                    <div>
                      <h2 className="text-xl font-bold text-white mb-1">skill-autoshorts</h2>
                      <p className="text-sm text-zinc-400">
                        Skill Claude Code yang menjalankan alur ini. Pasang sekali dan jalankan kapan pun saat ingin batch klip baru.
                      </p>
                    </div>
                    <a
                      href="https://github.com/mutonby/skill-autoshorts"
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn-primary py-2 px-4 text-sm flex items-center gap-2 shrink-0"
                    >
                      Lihat di GitHub <ExternalLink size={14} />
                    </a>
                  </div>

                  <div className="bg-[#0c0c0e] border border-white/10 rounded-lg p-4 font-mono text-xs text-zinc-300 flex items-center justify-between gap-3">
                    <span className="truncate">git clone https://github.com/mutonby/skill-autoshorts</span>
                    <button
                      onClick={() => navigator.clipboard.writeText('git clone https://github.com/mutonby/skill-autoshorts')}
                      className="text-zinc-500 hover:text-white transition-colors shrink-0"
                      title="Salin"
                    >
                      <Copy size={14} />
                    </button>
                  </div>

                  <div className="grid sm:grid-cols-2 gap-3 text-sm">
                    <div className="flex items-start gap-2 text-zinc-300">
                      <Check size={16} className="text-emerald-400 shrink-0 mt-0.5" />
                      <span>Batch harian — mengambil satu video panjang per proses</span>
                    </div>
                    <div className="flex items-start gap-2 text-zinc-300">
                      <Check size={16} className="text-emerald-400 shrink-0 mt-0.5" />
                      <span>Transkripsi Whisper dengan timing per kata</span>
                    </div>
                    <div className="flex items-start gap-2 text-zinc-300">
                      <Check size={16} className="text-emerald-400 shrink-0 mt-0.5" />
                      <span>Deteksi momen multimodal Gemini 3 Flash</span>
                    </div>
                    <div className="flex items-start gap-2 text-zinc-300">
                      <Check size={16} className="text-emerald-400 shrink-0 mt-0.5" />
                      <span>Publikasi otomatis ke TikTok, Reels & YouTube Shorts</span>
                    </div>
                  </div>

                  <div className="rounded-xl border border-white/10 bg-black/20 p-4 space-y-3">
                    <p className="text-xs text-zinc-400">
                      Skill ini mengasumsikan video sudah vertical 9:16 dan tidak membakar subtitle.
                    </p>
                    <p className="text-xs text-amber-300">
                      Analyze may call Gemini if configured. Publish is still disabled.
                    </p>
                    <div className="flex flex-wrap gap-2">
                      <button onClick={fetchAutoshortsStatus} className="px-3 py-1.5 text-xs rounded border border-white/15 text-zinc-200 hover:bg-white/5">
                        Check Skill Status
                      </button>
                      <button onClick={runAutoshortsPreflight} className="px-3 py-1.5 text-xs rounded border border-white/15 text-zinc-200 hover:bg-white/5">
                        Run Preflight
                      </button>
                      <button onClick={() => navigator.clipboard.writeText('external/skill-autoshorts')} className="px-3 py-1.5 text-xs rounded border border-white/15 text-zinc-200 hover:bg-white/5">
                        Copy Local Path
                      </button>
                      <button onClick={() => runAutoshortsSafeCommand({ command: 'pick', dryRun: true })} className="px-3 py-1.5 text-xs rounded border border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/10">
                        Run Pick
                      </button>
                      <button onClick={() => runAutoshortsSafeCommand({ command: 'list-processed', dryRun: true })} className="px-3 py-1.5 text-xs rounded border border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/10">
                        Run List Processed
                      </button>
                      <button onClick={() => runAutoshortsSafeCommand({ command: 'transcribe', dryRun: false, requireVideo: true })} className="px-3 py-1.5 text-xs rounded border border-blue-500/30 text-blue-300 hover:bg-blue-500/10">
                        Transcribe Selected
                      </button>
                      <button onClick={() => runAutoshortsSafeCommand({ command: 'analyze', dryRun: false, requireVideo: true })} className="px-3 py-1.5 text-xs rounded border border-purple-500/30 text-purple-300 hover:bg-purple-500/10">
                        Analyze Selected
                      </button>
                      <button onClick={fetchAutoshortsInputVideos} className="px-3 py-1.5 text-xs rounded border border-white/15 text-zinc-200 hover:bg-white/5">
                        Refresh Input Videos
                      </button>
                      <button onClick={() => fetchAutoshortsArtifacts('artifacts')} className="px-3 py-1.5 text-xs rounded border border-cyan-500/30 text-cyan-300 hover:bg-cyan-500/10">
                        Load Artifacts
                      </button>
                      <button onClick={() => fetchAutoshortsArtifacts('transcript')} className="px-3 py-1.5 text-xs rounded border border-cyan-500/30 text-cyan-300 hover:bg-cyan-500/10">
                        View Transcript
                      </button>
                      <button onClick={() => fetchAutoshortsArtifacts('clips')} className="px-3 py-1.5 text-xs rounded border border-cyan-500/30 text-cyan-300 hover:bg-cyan-500/10">
                        View Clip Candidates
                      </button>
                    </div>

                    <div className="rounded-lg border border-white/10 p-3 space-y-2">
                      <p className="text-xs text-zinc-400">Import video lokal ke folder input AutoShorts (copy only, source tidak dipindah).</p>
                      <input
                        type="text"
                        value={autoshortsLocalPath}
                        onChange={(e) => setAutoshortsLocalPath(e.target.value)}
                        placeholder="/path/ke/video.mp4"
                        className="w-full bg-black/40 border border-white/10 rounded px-2 py-1.5 text-xs text-white"
                      />
                      <label className="flex items-center gap-2 text-xs text-zinc-400">
                        <input type="checkbox" checked={autoshortsOverwrite} onChange={(e) => setAutoshortsOverwrite(e.target.checked)} />
                        Overwrite jika file nama sama sudah ada
                      </label>
                      <button onClick={importAutoshortsVideo} className="px-3 py-1.5 text-xs rounded border border-blue-500/30 text-blue-300 hover:bg-blue-500/10">
                        Import Video
                      </button>
                    </div>

                    {autoshortsLoading && <p className="text-xs text-zinc-500">Memeriksa skill...</p>}
                    {autoshortsError && <p className="text-xs text-red-400">{autoshortsError}</p>}
                    {autoshortsStatus && (
                      <div className="grid sm:grid-cols-2 gap-2 text-xs">
                        <div className="p-2 rounded border border-white/10">Installed: <b>{autoshortsStatus.installed ? 'Yes' : 'No'}</b></div>
                        <div className="p-2 rounded border border-white/10">Configured: <b>{autoshortsStatus.missing_env?.length ? 'Missing env' : 'Ready'}</b></div>
                        <div className="p-2 rounded border border-white/10">FFmpeg: <b>{autoshortsStatus.ffmpeg_available ? 'Available' : 'Missing'}</b></div>
                        <div className="p-2 rounded border border-white/10">Venv: <b>{autoshortsStatus.venv_available ? 'Available' : 'Missing'}</b></div>
                        <div className="p-2 rounded border border-white/10">Safe to run: <b>{autoshortsStatus.safe_to_run ? 'Yes' : 'No'}</b></div>
                        <div className="p-2 rounded border border-white/10 truncate" title={autoshortsStatus.skill_path}>Path: <b>{autoshortsStatus.skill_path}</b></div>
                      </div>
                    )}
                    {autoshortsStatus?.missing_env?.length > 0 && (
                      <p className="text-xs text-amber-300">Missing env: {autoshortsStatus.missing_env.join(', ')}</p>
                    )}
                    {autoshortsPreflight && (
                      <pre className="text-[11px] text-zinc-400 bg-black/30 border border-white/10 rounded p-2 overflow-x-auto">{JSON.stringify(autoshortsPreflight, null, 2)}</pre>
                    )}
                    {autoshortsInputVideos.length > 0 && (
                      <div className="rounded-lg border border-white/10 p-2">
                        <p className="text-xs text-zinc-400 mb-2">Input videos ({autoshortsInputVideos.length})</p>
                        <select
                          value={autoshortsSelectedVideo}
                          onChange={(e) => setAutoshortsSelectedVideo(e.target.value)}
                          className="w-full mb-2 bg-black/40 border border-white/10 rounded px-2 py-1.5 text-xs text-white"
                        >
                          <option value="">Pilih 1 video untuk transcribe/analyze</option>
                          {autoshortsInputVideos.map((v) => (
                            <option key={v.path} value={v.path}>{v.name}</option>
                          ))}
                        </select>
                        <div className="space-y-1 max-h-40 overflow-y-auto custom-scrollbar">
                          {autoshortsInputVideos.slice(0, 20).map((v) => (
                            <div key={v.path} className="text-[11px] text-zinc-400 border border-white/5 rounded px-2 py-1">
                              <div className="truncate">{v.name}</div>
                              <div className="text-zinc-600">
                                {v.width && v.height ? `${v.width}x${v.height}` : 'no-resolution'} • {v.duration_sec ?? '-'}s • {v.vertical_ok === false ? 'not-vertical' : v.vertical_ok === true ? 'vertical-ok' : 'unknown'}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                    {autoshortsRunResult && (
                      <div className="rounded-lg border border-white/10 p-2 space-y-2">
                        <p className="text-xs text-zinc-300">Command Result</p>
                        <pre className="text-[11px] text-zinc-400 bg-black/30 border border-white/10 rounded p-2 overflow-x-auto">{JSON.stringify({
                          ok: autoshortsRunResult?.ok,
                          command: autoshortsRunResult?.command,
                          artifacts: autoshortsRunResult?.artifacts || [],
                          stdout: autoshortsRunResult?.stdout || '',
                          stderr: autoshortsRunResult?.stderr || '',
                        }, null, 2)}</pre>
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
                        {!autoshortsTranscript?.ok && (
                          <p className="text-xs text-amber-300">Transcript belum tersedia: {autoshortsTranscript?.reason || 'unknown'}</p>
                        )}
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
                          <div className="flex items-center gap-2">
                            <select
                              value={autoshortsApprovalFilter}
                              onChange={(e) => setAutoshortsApprovalFilter(e.target.value)}
                              className="bg-black/40 border border-white/10 rounded px-2 py-1 text-[11px] text-white"
                            >
                              <option value="all">All</option>
                              <option value="approved">Approved</option>
                              <option value="rejected">Rejected</option>
                              <option value="pending">Pending</option>
                            </select>
                            <button onClick={saveAutoshortsApprovals} className="px-2 py-1 text-[11px] rounded border border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/10">
                              Save Approvals
                            </button>
                            <button onClick={exportAutoshortsApprovalReport} className="px-2 py-1 text-[11px] rounded border border-cyan-500/30 text-cyan-300 hover:bg-cyan-500/10">
                              Export Approval Report
                            </button>
                            <button onClick={buildAutoshortsPublishPlan} className="px-2 py-1 text-[11px] rounded border border-violet-500/30 text-violet-300 hover:bg-violet-500/10">
                              Build Draft Publish Plan
                            </button>
                            <button onClick={exportAutoshortsReviewBundle} className="px-2 py-1 text-[11px] rounded border border-amber-500/30 text-amber-300 hover:bg-amber-500/10">
                              Export Review Bundle
                            </button>
                            <button onClick={exportAutoshortsReviewBundleZip} className="px-2 py-1 text-[11px] rounded border border-orange-500/30 text-orange-300 hover:bg-orange-500/10">
                              Create ZIP Review Bundle
                            </button>
                            <button onClick={checkAutoshortsBridgeReadiness} className="px-2 py-1 text-[11px] rounded border border-sky-500/30 text-sky-300 hover:bg-sky-500/10">
                              Check Bridge Readiness
                            </button>
                          </div>
                        </div>
                        <p className="text-[11px] text-amber-300">Draft plan only. No publish/upload is performed.</p>
                        {autoshortsApprovalReportPath && (
                          <div className="text-[11px] text-zinc-400 border border-white/5 rounded px-2 py-1 flex items-center justify-between gap-2">
                            <span className="truncate">Report: {autoshortsApprovalReportPath}</span>
                            <button onClick={() => navigator.clipboard.writeText(autoshortsApprovalReportPath)} className="text-zinc-500 hover:text-white shrink-0" title="Copy path">
                              <Copy size={12} />
                            </button>
                          </div>
                        )}
                        {autoshortsPublishPlanPath && (
                          <div className="text-[11px] text-zinc-400 border border-white/5 rounded px-2 py-1 flex items-center justify-between gap-2">
                            <span className="truncate">Publish Plan: {autoshortsPublishPlanPath}</span>
                            <button onClick={() => navigator.clipboard.writeText(autoshortsPublishPlanPath)} className="text-zinc-500 hover:text-white shrink-0" title="Copy path">
                              <Copy size={12} />
                            </button>
                          </div>
                        )}
                        {autoshortsReviewBundlePath && (
                          <div className="text-[11px] text-zinc-400 border border-white/5 rounded px-2 py-1 flex items-center justify-between gap-2">
                            <span className="truncate">Review Bundle: {autoshortsReviewBundlePath}</span>
                            <div className="flex items-center gap-2 shrink-0">
                              <button onClick={loadAutoshortsReviewBundle} className="text-zinc-500 hover:text-white" title="Refresh bundle">
                                <RotateCcw size={12} />
                              </button>
                              <button onClick={() => navigator.clipboard.writeText(autoshortsReviewBundlePath)} className="text-zinc-500 hover:text-white" title="Copy path">
                                <Copy size={12} />
                              </button>
                            </div>
                          </div>
                        )}
                        {autoshortsReviewBundleZipPath && (
                          <div className="text-[11px] text-zinc-400 border border-white/5 rounded px-2 py-1 flex items-center justify-between gap-2">
                            <span className="truncate">Review Bundle ZIP: {autoshortsReviewBundleZipPath}</span>
                            <div className="flex items-center gap-2 shrink-0">
                              <a
                                href={getApiUrl(`/api/autoshorts/review-bundle/zip?video_path=${encodeURIComponent(autoshortsSelectedVideo || '')}`)}
                                className="text-zinc-500 hover:text-white"
                                title="Download ZIP"
                              >
                                Download
                              </a>
                              <button onClick={() => navigator.clipboard.writeText(autoshortsReviewBundleZipPath)} className="text-zinc-500 hover:text-white" title="Copy path">
                                <Copy size={12} />
                              </button>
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
                            {(autoshortsBridgeReadiness?.warnings || []).length > 0 && (
                              <p className="text-[11px] text-amber-300">Warnings: {(autoshortsBridgeReadiness.warnings || []).join(', ')}</p>
                            )}
                          </div>
                        )}
                        {autoshortsReviewBundle && (
                          <div className="rounded border border-amber-500/20 bg-amber-500/5 p-2 space-y-2">
                            <p className="text-xs text-amber-300">Review Bundle Manifest</p>
                            {(autoshortsReviewBundle?.warnings || []).length > 0 && (
                              <p className="text-[11px] text-amber-200">Warnings: {(autoshortsReviewBundle.warnings || []).join(', ')}</p>
                            )}
                            <div className="space-y-1 max-h-40 overflow-y-auto custom-scrollbar">
                              {(autoshortsReviewBundle?.files || []).map((f, idx) => (
                                <div key={`bundle-file-${idx}`} className="text-[11px] text-zinc-300 border border-white/10 rounded px-2 py-1 flex items-center justify-between gap-2">
                                  <span className="truncate">{f.type}{f.clip_id ? `#${f.clip_id}` : ''}: {f.exists ? 'exists' : 'missing'} • {f.path}</span>
                                  {f.path && (
                                    <button onClick={() => navigator.clipboard.writeText(f.path)} className="text-zinc-500 hover:text-white shrink-0" title="Copy path">
                                      <Copy size={12} />
                                    </button>
                                  )}
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                        {!autoshortsClipCandidates?.ok && (
                          <p className="text-xs text-amber-300">Clip candidates belum tersedia: {autoshortsClipCandidates?.reason || 'unknown'}</p>
                        )}
                        {autoshortsClipCandidates?.ok && (
                          <div className="space-y-1 max-h-56 overflow-y-auto custom-scrollbar">
                            {(autoshortsClipCandidates?.clips || [])
                              .filter((clip) => {
                                const status = getCandidateApprovalStatus(clip.id);
                                return autoshortsApprovalFilter === 'all' ? true : status === autoshortsApprovalFilter;
                              })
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
                                  <button
                                    onClick={() => setCandidateApproval(clip.id, true)}
                                    className="px-2 py-1 text-[10px] rounded border border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/10"
                                  >
                                    Approve
                                  </button>
                                  <button
                                    onClick={() => setCandidateApproval(clip.id, false)}
                                    className="px-2 py-1 text-[10px] rounded border border-red-500/30 text-red-300 hover:bg-red-500/10"
                                  >
                                    Reject
                                  </button>
                                </div>
                                <input
                                  type="text"
                                  value={autoshortsApprovals[String(clip.id)]?.note || ''}
                                  onChange={(e) => setCandidateApprovalNote(clip.id, e.target.value)}
                                  placeholder="Note opsional (maks 500)"
                                  className="mt-1 w-full bg-black/40 border border-white/10 rounded px-2 py-1 text-[10px] text-white"
                                  maxLength={500}
                                />
                                <button
                                  onClick={() => {
                                    setAutoshortsSelectedCandidate(clip);
                                    setAutoshortsCandidateArtifacts(null);
                                  }}
                                  className="mt-1 px-2 py-1 text-[10px] rounded border border-cyan-500/30 text-cyan-300 hover:bg-cyan-500/10"
                                >
                                  Select Candidate
                                </button>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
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
                          <button onClick={refreshCandidateArtifacts} className="px-3 py-1.5 text-xs rounded border border-cyan-500/30 text-cyan-300 hover:bg-cyan-500/10">
                            Refresh Candidate Artifacts
                          </button>
                          <button onClick={() => runAutoshortsCandidateAction('extract')} className="px-3 py-1.5 text-xs rounded border border-blue-500/30 text-blue-300 hover:bg-blue-500/10">
                            Extract Candidate
                          </button>
                          <button onClick={() => runAutoshortsCandidateAction('hook')} className="px-3 py-1.5 text-xs rounded border border-purple-500/30 text-purple-300 hover:bg-purple-500/10">
                            Add Hook Overlay
                          </button>
                          <button onClick={() => runAutoshortsCandidateAction('preview')} className="px-3 py-1.5 text-xs rounded border border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/10">
                            Generate Preview Frame
                          </button>
                        </div>
                      </div>
                    )}
                    {autoshortsPublishPlan?.items?.length > 0 && (
                      <div className="rounded-lg border border-violet-500/30 p-2 space-y-2">
                        <p className="text-xs text-violet-300">Draft Publish Plan Items</p>
                        <div className="space-y-2 max-h-80 overflow-y-auto custom-scrollbar">
                          {(autoshortsPublishPlan.items || []).map((item) => (
                            <div key={`plan-${item.clip_id}`} className="text-[11px] text-zinc-300 border border-white/5 rounded px-2 py-2 space-y-1">
                              <div className="text-zinc-400">Clip {item.clip_id} • {item.status}</div>
                              <div className="text-zinc-400">Platforms: {(item.platforms || []).join(', ')}</div>
                              <div className="text-zinc-400">Schedule: {item.schedule_at || '-'}</div>
                              <div className="text-zinc-400">Final clip: {item.source_final_clip || '-'} </div>
                              <div className="text-zinc-400">Preview: {item.preview_image || '-'} </div>
                              <input
                                type="text"
                                defaultValue={item.title || ''}
                                placeholder="Title"
                                className="w-full bg-black/40 border border-white/10 rounded px-2 py-1 text-[11px] text-white"
                                onBlur={(e) => {
                                  if ((e.target.value || '') !== (item.title || '')) {
                                    updateAutoshortsPublishPlanItem(item.clip_id, { title: e.target.value });
                                  }
                                }}
                              />
                              <textarea
                                defaultValue={item.description || ''}
                                placeholder="Description"
                                className="w-full bg-black/40 border border-white/10 rounded px-2 py-1 text-[11px] text-white min-h-[60px]"
                                onBlur={(e) => {
                                  if ((e.target.value || '') !== (item.description || '')) {
                                    updateAutoshortsPublishPlanItem(item.clip_id, { description: e.target.value });
                                  }
                                }}
                              />
                              <div className="flex flex-wrap gap-2">
                                <input
                                  type="datetime-local"
                                  defaultValue={item.schedule_at ? item.schedule_at.slice(0, 16) : ''}
                                  className="bg-black/40 border border-white/10 rounded px-2 py-1 text-[11px] text-white"
                                  onBlur={(e) => {
                                    const val = e.target.value ? new Date(e.target.value).toISOString() : null;
                                    if (val) updateAutoshortsPublishPlanItem(item.clip_id, { schedule_at: val });
                                  }}
                                />
                                <select
                                  defaultValue={(item.platforms || ['tiktok', 'instagram', 'youtube']).join(',')}
                                  className="bg-black/40 border border-white/10 rounded px-2 py-1 text-[11px] text-white"
                                  onChange={(e) => {
                                    updateAutoshortsPublishPlanItem(item.clip_id, { platforms: e.target.value.split(',') });
                                  }}
                                >
                                  <option value="tiktok">TikTok</option>
                                  <option value="instagram">Instagram</option>
                                  <option value="youtube">YouTube</option>
                                  <option value="tiktok,instagram,youtube">All</option>
                                </select>
                                <button
                                  onClick={() => updateAutoshortsPublishPlanItem(item.clip_id, {})}
                                  className="px-2 py-1 text-[10px] rounded border border-violet-500/30 text-violet-300 hover:bg-violet-500/10"
                                >
                                  Save Plan Item
                                </button>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                    {autoshortsCandidateArtifacts && (
                      <div className="rounded-lg border border-white/10 p-2 space-y-2">
                        <p className="text-xs text-zinc-300">Candidate Artifact Status</p>
                        {(autoshortsCandidateArtifacts?.warnings || []).length > 0 && (
                          <p className="text-xs text-amber-300">Warnings: {(autoshortsCandidateArtifacts.warnings || []).join(', ')}</p>
                        )}
                        <div className="space-y-1">
                          {['raw_clip', 'final_clip', 'preview_image'].map((key) => {
                            const item = autoshortsCandidateArtifacts?.artifacts?.[key] || {};
                            return (
                              <div key={key} className="text-[11px] text-zinc-400 border border-white/5 rounded px-2 py-1 flex items-center justify-between gap-2">
                                <span className="truncate">
                                  {key}: {item.exists ? 'exists' : 'missing'} • {item.size_mb ?? 0} MB • {item.path || '-'}
                                </span>
                                {item.path && (
                                  <button onClick={() => navigator.clipboard.writeText(item.path)} className="text-zinc-500 hover:text-white shrink-0" title="Copy path">
                                    <Copy size={12} />
                                  </button>
                                )}
                              </div>
                            );
                          })}
                        </div>
                        {autoshortsCandidateArtifacts?.artifacts?.preview_image?.url && autoshortsCandidateArtifacts?.artifacts?.preview_image?.exists && (
                          <div className="space-y-1">
                            <p className="text-xs text-zinc-400">Inline Preview</p>
                            <img
                              src={getApiUrl(autoshortsCandidateArtifacts.artifacts.preview_image.url)}
                              alt="AutoShorts preview"
                              className="max-h-56 rounded border border-white/10"
                            />
                          </div>
                        )}
                      </div>
                    )}
                    {autoshortsCandidateActionResult && (
                      <div className="rounded-lg border border-white/10 p-2 space-y-2">
                        <p className="text-xs text-zinc-300">Candidate Action Result</p>
                        <pre className="text-[11px] text-zinc-400 bg-black/30 border border-white/10 rounded p-2 overflow-x-auto">{JSON.stringify(autoshortsCandidateActionResult, null, 2)}</pre>
                        {(autoshortsCandidateActionResult?.artifacts || []).length > 0 && (
                          <div className="space-y-1">
                            {(autoshortsCandidateActionResult.artifacts || []).map((a, idx) => (
                              <div key={`${a.type}-${idx}`} className="text-[11px] text-zinc-400 border border-white/5 rounded px-2 py-1 flex items-center justify-between gap-2">
                                <span className="truncate">{a.type}: {a.path}</span>
                                <button onClick={() => navigator.clipboard.writeText(a.path)} className="text-zinc-500 hover:text-white shrink-0" title="Copy path">
                                  <Copy size={12} />
                                </button>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>

              </div>
            </div>
          )}

          {/* View: UGC Gallery */}
          {activeTab === 'ugc-gallery' && (
            <UGCGallery />
          )}

          {/* View: AI Video */}
          {activeTab === 'ai-video' && (
            <AiVideoGeneratorScreen />
          )}

          {/* View: Observability Dashboard */}
          {activeTab === 'observability' && (
            <div className="h-full flex-1 overflow-y-auto bg-background">
              <ObservabilityDashboard />
            </div>
          )}

          {/* View: Thumbnails */}
          {activeTab === 'thumbnails' && (
            <ThumbnailStudio geminiApiKey={apiKey} uploadPostKey={uploadPostKey} uploadUserId={uploadUserId} />
          )}

          {/* View: Gallery */}
          {activeTab === 'gallery' && (
            <Gallery uploadPostKey={uploadPostKey} uploadUserId={uploadUserId} />
          )}

          {/* View: Dashboard (Idle) */}
          {activeTab === 'dashboard' && status === 'idle' && (
            <div className="h-full flex flex-col items-center justify-center p-6 animate-[fadeIn_0.3s_ease-out]">
              <div className="max-w-xl w-full text-center space-y-8">
                {showDraftsPanel && (
                  <div className="glass-panel p-4 text-left space-y-2">
                    <div className="flex items-center justify-between">
                      <p className="text-sm font-semibold text-white flex items-center gap-2">
                        <History size={15} /> Draft Terakhir
                      </p>
                      <button
                        onClick={fetchDrafts}
                        className="text-xs text-zinc-400 hover:text-white"
                      >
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
          )}

          {/* View: Processing / Results (Split View) */}
          {activeTab === 'dashboard' && (status === 'processing' || status === 'paused' || status === 'complete' || status === 'error') && (
            <div className="h-full flex flex-col md:flex-row animate-[fadeIn_0.3s_ease-out]">

              {/* Left Panel: Preview & Status */}
              <div className={`${status === 'complete' ? 'w-full md:w-[30%] lg:w-[25%]' : 'w-full md:w-[55%] lg:w-[60%]'} h-full flex flex-col border-r border-white/5 bg-black/20 p-6 overflow-y-auto custom-scrollbar transition-all duration-700 ease-in-out`}>
                <div className="mb-6 flex items-center justify-between">
                  <h2 className="text-lg font-semibold flex items-center gap-2">
                    <Activity className={`text-primary ${status === 'processing' ? 'animate-pulse' : ''}`} size={20} />
                    Analisis Langsung
                  </h2>
                  <span className={`text-xs px-2 py-1 rounded-full border ${status === 'processing' ? 'bg-primary/10 border-primary/20 text-primary' :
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

                {/* Video Preview */}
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

                {/* Logs Terminal */}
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
                      {status === 'processing' && (
                        <div className="animate-pulse text-primary/70">_</div>
                      )}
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
                      {results.clips.length} Clips
                    </span>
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
                </h2>

                <div className="flex-1 overflow-y-auto custom-scrollbar p-1">
                  {results && results.clips && results.clips.length > 0 ? (
                    <>
                      {Object.values(selectedResultClips).some(Boolean) && (
                        <div className="mb-4 rounded-xl border border-white/10 bg-white/5 p-3 flex flex-wrap items-center gap-2">
                          <span className="text-xs text-zinc-300">{Object.values(selectedResultClips).filter(Boolean).length} clip terpilih</span>
                          <button onClick={() => runResultBatchAction('approve')} disabled={batchActionLoading} className="px-2.5 py-1 text-xs rounded bg-emerald-500/20 text-emerald-200 border border-emerald-500/40">Approve selected</button>
                          <button onClick={() => runResultBatchAction('subtitle')} disabled={batchActionLoading} className="px-2.5 py-1 text-xs rounded bg-yellow-500/20 text-yellow-200 border border-yellow-500/40">Apply subtitle</button>
                          <button onClick={() => runResultBatchAction('hook')} disabled={batchActionLoading} className="px-2.5 py-1 text-xs rounded bg-orange-500/20 text-orange-200 border border-orange-500/40">Apply hook</button>
                          <button onClick={() => runResultBatchAction('publish')} disabled={batchActionLoading || !uploadPostKey || !uploadUserId} className="px-2.5 py-1 text-xs rounded bg-blue-500/20 text-blue-200 border border-blue-500/40">Publish selected</button>
                          <button onClick={() => runResultBatchAction('schedule')} disabled={batchActionLoading || !uploadPostKey || !uploadUserId} className="px-2.5 py-1 text-xs rounded bg-purple-500/20 text-purple-200 border border-purple-500/40">Schedule selected</button>
                          {batchActionMessage && <span className="text-xs text-zinc-400">{batchActionMessage}</span>}
                        </div>
                      )}
                    <div className={`grid gap-4 pb-10 ${status === 'complete' ? 'grid-cols-1 xl:grid-cols-2' : 'grid-cols-1'}`}>
                      {results.clips.map((clip, i) => (
                        <ResultCard
                          key={i}
                          clip={clip}
                          index={i}
                          jobId={jobId}
                          uploadPostKey={uploadPostKey}
                          uploadUserId={uploadUserId}
                          geminiApiKey={apiKey}
                          elevenLabsKey={elevenLabsKey}
                          onPlay={(time) => handleClipPlay(time)}
                          onPause={handleClipPause}
                          selected={!!selectedResultClips[`clip_${i + 1}`]}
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
                    ) : null
                  )}
                </div>
              </div>

            </div>
          )}

        </div>

      </main>

      {/* Missing API Key Modal */}
      {showKeyModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={() => setShowKeyModal(false)}>
          <div className="bg-[#18181b] border border-white/10 rounded-2xl p-6 max-w-md w-full mx-4 space-y-4 shadow-2xl" onClick={(e) => e.stopPropagation()}>
            <h2 className="text-lg font-bold text-white">
              {`API Key ${aiProvider.toUpperCase()} Wajib`}
            </h2>
            <p className="text-sm text-zinc-400">
              Hits Pemuda Batak membutuhkan API key provider terpilih (<strong className="text-zinc-200">{aiProvider.toUpperCase()}</strong>).
            </p>

            {/* Gemini block */}
            <div className={`rounded-lg p-4 space-y-2 border ${!(aiProvider === 'gemini' ? apiKey : aiProvider === 'openai' ? openaiKey : qwenKey) ? 'bg-blue-500/5 border-blue-500/30' : 'bg-white/5 border-white/10 opacity-70'}`}>
              <p className="text-xs font-semibold text-zinc-200 flex items-center gap-2">
                {(aiProvider === 'gemini' ? apiKey : aiProvider === 'openai' ? openaiKey : qwenKey) ? <Check size={12} className="text-green-400" /> : <AlertTriangle size={12} className="text-amber-400" />}
                API Key {aiProvider.toUpperCase()} {(aiProvider === 'gemini' ? apiKey : aiProvider === 'openai' ? openaiKey : qwenKey) && <span className="text-green-400">— sudah diatur</span>}
              </p>
              {!(aiProvider === 'gemini' ? apiKey : aiProvider === 'openai' ? openaiKey : qwenKey) && (
                <>
                  {aiProvider === 'gemini' && (
                    <ol className="text-xs text-zinc-400 space-y-1 list-decimal list-inside">
                      <li>Buka <a href="https://aistudio.google.com/app/apikey" target="_blank" rel="noopener noreferrer" className="text-blue-400 underline">aistudio.google.com/app/apikey</a></li>
                      <li>Masuk dengan akun Google Anda</li>
                      <li>Klik "Create API Key"</li>
                      <li>Salin key lalu tempel di bawah</li>
                    </ol>
                  )}
                  <input
                    type="text"
                    placeholder={`Tempel API key ${aiProvider.toUpperCase()} Anda di sini...`}
                    className="w-full bg-black/50 border border-white/20 rounded-lg px-4 py-2.5 text-sm text-white placeholder-zinc-600 focus:outline-none focus:border-blue-500"
                    onKeyDown={(e) => {
                        if (e.key === 'Enter' && e.target.value.trim()) {
                          if (aiProvider === 'gemini') setApiKey(e.target.value.trim());
                        if (aiProvider === 'openai') {
                          setOpenaiKeyDraft(e.target.value.trim());
                          setOpenaiKey(e.target.value.trim());
                          localStorage.setItem('openaiKey_v1', encrypt(e.target.value.trim()));
                        }
                        if (aiProvider === 'qwen') {
                          setQwenKeyDraft(e.target.value.trim());
                          setQwenKey(e.target.value.trim());
                          localStorage.setItem('qwenKey_v1', encrypt(e.target.value.trim()));
                        }
                      }
                    }}
                  />
                </>
              )}
            </div>

            <div className="flex gap-3">
              <button
                onClick={() => setShowKeyModal(false)}
                className="flex-1 text-sm text-zinc-400 py-2 rounded-lg border border-white/10 hover:bg-white/5 transition-colors"
              >
                Batal
              </button>
              <button
                onClick={() => { setShowKeyModal(false); setActiveTab('settings'); }}
                className="flex-1 text-sm text-white py-2 rounded-lg bg-blue-600 hover:bg-blue-500 transition-colors font-medium"
              >
                Buka Pengaturan
              </button>
            </div>
          </div>
        </div>
      )}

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
