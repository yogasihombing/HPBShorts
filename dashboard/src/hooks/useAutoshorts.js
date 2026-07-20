import { useState, useEffect, useRef } from 'react';
import { getApiUrl } from '../config';

const parseErrorDetail = async (res, fallback = 'Permintaan gagal') => {
  try {
    const raw = await res.text();
    if (!raw) return fallback;
    try {
      const parsed = JSON.parse(raw);
      return String(parsed?.detail || raw);
    } catch (_) {
      return raw;
    }
  } catch (_) {
    return fallback;
  }
};

export default function useAutoshorts() {
  const [autoshortsStatus, setAutoshortsStatus] = useState(null);
  const [autoshortsLoading, setAutoshortsLoading] = useState(false);
  const [autoshortsError, setAutoshortsError] = useState('');
  const [autoshortsPreflight, setAutoshortsPreflight] = useState(null);
  const [autoshortsLocalPath, setAutoshortsLocalPath] = useState('');
  const [autoshortsLocalFile, setAutoshortsLocalFile] = useState(null);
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
  const autoshortsFileInputRef = useRef(null);

  // Reset all per-video derived state when selected video changes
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
    setAutoshortsRunResult(null);
    setAutoshortsArtifacts(null);
    setAutoshortsTranscript(null);
    setAutoshortsClipCandidates(null);
    setAutoshortsSelectedCandidate(null);
    setAutoshortsCandidateActionResult(null);
    setAutoshortsCandidateArtifacts(null);
  }, [autoshortsSelectedVideo]);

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
        const detail = await parseErrorDetail(res, 'gagal menjalankan command');
        throw new Error(detail);
      }
      const data = await res.json();
      setAutoshortsRunResult(data);
    } catch (e) {
      setAutoshortsError(e.message || 'gagal menjalankan command');
    } finally {
      setAutoshortsLoading(false);
    }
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
        mapped[id] = { clip_id: id, approved: !!row?.approved, note: String(row?.note || ''), updated_at: row?.updated_at };
      });
      setAutoshortsApprovals(mapped);
    } catch (_) { /* non-blocking */ }
  };

  const loadAutoshortsApprovalSummary = async () => {
    if (!autoshortsSelectedVideo) return;
    try {
      const res = await fetch(getApiUrl(`/api/autoshorts/approval-summary?video_path=${encodeURIComponent(autoshortsSelectedVideo)}`));
      if (!res.ok) return;
      const data = await res.json();
      setAutoshortsApprovalSummary(data?.summary || null);
    } catch (_) { /* non-blocking */ }
  };

  const fetchAutoshortsArtifacts = async (kind = 'artifacts') => {
    if (!autoshortsSelectedVideo) { setAutoshortsError('Pilih video input terlebih dahulu.'); return; }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      let path = '/api/autoshorts/artifacts';
      if (kind === 'transcript') path = '/api/autoshorts/transcript?limit=20';
      if (kind === 'clips') path = '/api/autoshorts/clips?limit=20';
      const sep = path.includes('?') ? '&' : '?';
      const res = await fetch(getApiUrl(`${path}${sep}video_path=${encodeURIComponent(autoshortsSelectedVideo)}`));
      if (!res.ok) throw new Error(await parseErrorDetail(res, 'gagal membaca artifact'));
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
    if (!autoshortsSelectedVideo) { setAutoshortsError('Pilih video input terlebih dahulu.'); return; }
    const selectedId = autoshortsSelectedCandidate?.id;
    if (!selectedId) { setAutoshortsError('Pilih candidate clip terlebih dahulu.'); return; }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    setAutoshortsCandidateActionResult(null);
    try {
      const res = await fetch(getApiUrl(`/api/autoshorts/${action}`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ video_path: autoshortsSelectedVideo, clip_id: selectedId }),
      });
      if (!res.ok) throw new Error(await parseErrorDetail(res, `gagal ${action} candidate`));
      const data = await res.json();
      setAutoshortsCandidateActionResult(data);
    } catch (e) {
      setAutoshortsError(e.message || `gagal ${action} candidate`);
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const refreshCandidateArtifacts = async () => {
    if (!autoshortsSelectedVideo) { setAutoshortsError('Pilih video input terlebih dahulu.'); return; }
    const selectedId = autoshortsSelectedCandidate?.id;
    if (!selectedId) { setAutoshortsError('Pilih candidate clip terlebih dahulu.'); return; }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl(`/api/autoshorts/candidate-artifacts?video_path=${encodeURIComponent(autoshortsSelectedVideo)}&clip_id=${encodeURIComponent(selectedId)}`));
      if (!res.ok) throw new Error(await parseErrorDetail(res, 'gagal membaca candidate artifacts'));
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
      [String(clipId)]: { ...(prev[String(clipId)] || {}), clip_id: String(clipId), approved: !!approved },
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

  const saveAutoshortsApprovals = async () => {
    if (!autoshortsSelectedVideo) { setAutoshortsError('Pilih video input terlebih dahulu.'); return; }
    const approvals = Object.values(autoshortsApprovals).map((row) => ({
      clip_id: row.clip_id, approved: !!row.approved, note: String(row.note || ''),
    }));
    if (approvals.length === 0) { setAutoshortsError('Belum ada approval yang diubah.'); return; }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/approvals/bulk'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ video_path: autoshortsSelectedVideo, approvals }),
      });
      if (!res.ok) throw new Error(await parseErrorDetail(res, 'gagal simpan approvals'));
      await loadAutoshortsApprovals();
      await loadAutoshortsApprovalSummary();
    } catch (e) {
      setAutoshortsError(e.message || 'gagal simpan approvals');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const exportAutoshortsApprovalReport = async () => {
    if (!autoshortsSelectedVideo) { setAutoshortsError('Pilih video input terlebih dahulu.'); return; }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/approval-report'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ video_path: autoshortsSelectedVideo, format: 'json' }),
      });
      if (!res.ok) throw new Error(await parseErrorDetail(res, 'gagal export approval report'));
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
    } catch (_) { /* non-blocking */ }
  };

  const buildAutoshortsPublishPlan = async () => {
    if (!autoshortsSelectedVideo) { setAutoshortsError('Pilih video input terlebih dahulu.'); return; }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/publish-plan'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ video_path: autoshortsSelectedVideo, platforms: ['tiktok', 'instagram', 'youtube'], timezone: 'Asia/Jakarta', start_at: null }),
      });
      if (!res.ok) throw new Error(await parseErrorDetail(res, 'gagal build draft publish plan'));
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
      if (!res.ok) throw new Error(await parseErrorDetail(res, 'gagal simpan plan item'));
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
    } catch (_) { /* non-blocking */ }
  };

  const exportAutoshortsReviewBundle = async () => {
    if (!autoshortsSelectedVideo) { setAutoshortsError('Pilih video input terlebih dahulu.'); return; }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/review-bundle'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ video_path: autoshortsSelectedVideo, include_previews: true }),
      });
      if (!res.ok) throw new Error(await parseErrorDetail(res, 'gagal export review bundle'));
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
    if (!autoshortsSelectedVideo) { setAutoshortsError('Pilih video input terlebih dahulu.'); return; }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl('/api/autoshorts/review-bundle/zip'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ video_path: autoshortsSelectedVideo }),
      });
      if (!res.ok) throw new Error(await parseErrorDetail(res, 'gagal create zip review bundle'));
      const data = await res.json();
      setAutoshortsReviewBundleZipPath(data?.zip_path || '');
    } catch (e) {
      setAutoshortsError(e.message || 'gagal create zip review bundle');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  const checkAutoshortsBridgeReadiness = async () => {
    if (!autoshortsSelectedVideo) { setAutoshortsError('Pilih video input terlebih dahulu.'); return; }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      const res = await fetch(getApiUrl(`/api/autoshorts/bridge-ready?video_path=${encodeURIComponent(autoshortsSelectedVideo)}`));
      if (!res.ok) throw new Error(await parseErrorDetail(res, 'gagal cek readiness'));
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
    const sourcePath = autoshortsLocalPath.trim();
    if (!sourcePath && !autoshortsLocalFile) {
      setAutoshortsError('Pilih file video atau isi path video lokal.');
      return;
    }
    setAutoshortsLoading(true);
    setAutoshortsError('');
    try {
      let res;
      if (autoshortsLocalFile) {
        const form = new FormData();
        form.append('file', autoshortsLocalFile);
        form.append('overwrite', autoshortsOverwrite ? 'true' : 'false');
        res = await fetch(getApiUrl('/api/autoshorts/import-video-file'), { method: 'POST', body: form });
      } else {
        res = await fetch(getApiUrl('/api/autoshorts/import-video'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ source_path: sourcePath, overwrite: autoshortsOverwrite }),
        });
      }
      if (!res.ok) {
        const detail = String(await parseErrorDetail(res, 'Gagal import video ke AutoShorts.')).trim();
        if (res.status === 422 && detail.toLowerCase().includes('source_path'))
          throw new Error('Path video lokal wajib diisi.');
        if (res.status === 404)
          throw new Error('File tidak ditemukan. Cek path absolut video Anda.');
        if (res.status === 400 && detail.toLowerCase().includes('unsupported'))
          throw new Error('Format file tidak didukung. Gunakan: .mp4, .mov, .mkv, .m4v, .webm');
        if (res.status === 409)
          throw new Error('File dengan nama sama sudah ada di input. Aktifkan overwrite atau ganti nama file.');
        throw new Error(detail || 'Gagal import video ke AutoShorts.');
      }
      const data = await res.json();
      setAutoshortsLocalFile(null);
      setAutoshortsLocalPath('');
      if (autoshortsFileInputRef.current) autoshortsFileInputRef.current.value = '';
      setAutoshortsPreflight({
        ok: true,
        checks: { import: true },
        missing_env: [],
        safe_to_run: autoshortsStatus?.safe_to_run || false,
        import_result: data,
      });
      await fetchAutoshortsInputVideos();
    } catch (e) {
      setAutoshortsError(e.message || 'Gagal import video.');
    } finally {
      setAutoshortsLoading(false);
    }
  };

  return {
    autoshortsStatus, setAutoshortsStatus,
    autoshortsLoading,
    autoshortsError, setAutoshortsError,
    autoshortsPreflight, setAutoshortsPreflight,
    autoshortsLocalPath, setAutoshortsLocalPath,
    autoshortsLocalFile, setAutoshortsLocalFile,
    autoshortsOverwrite, setAutoshortsOverwrite,
    autoshortsInputVideos,
    autoshortsSelectedVideo, setAutoshortsSelectedVideo,
    autoshortsRunResult,
    autoshortsArtifacts,
    autoshortsTranscript,
    autoshortsClipCandidates,
    autoshortsSelectedCandidate, setAutoshortsSelectedCandidate,
    autoshortsCandidateActionResult,
    autoshortsCandidateArtifacts, setAutoshortsCandidateArtifacts,
    autoshortsApprovals,
    autoshortsApprovalFilter, setAutoshortsApprovalFilter,
    autoshortsApprovalSummary,
    autoshortsApprovalReportPath,
    autoshortsPublishPlan,
    autoshortsPublishPlanPath,
    autoshortsReviewBundle,
    autoshortsReviewBundlePath,
    autoshortsReviewBundleZipPath,
    autoshortsBridgeReadiness,
    autoshortsFileInputRef,
    fetchAutoshortsStatus,
    runAutoshortsPreflight,
    runAutoshortsSafeCommand,
    fetchAutoshortsArtifacts,
    runAutoshortsCandidateAction,
    refreshCandidateArtifacts,
    getCandidateApprovalStatus,
    setCandidateApproval,
    setCandidateApprovalNote,
    loadAutoshortsApprovals,
    saveAutoshortsApprovals,
    loadAutoshortsApprovalSummary,
    exportAutoshortsApprovalReport,
    loadAutoshortsPublishPlan,
    buildAutoshortsPublishPlan,
    updateAutoshortsPublishPlanItem,
    loadAutoshortsReviewBundle,
    exportAutoshortsReviewBundle,
    exportAutoshortsReviewBundleZip,
    checkAutoshortsBridgeReadiness,
    fetchAutoshortsInputVideos,
    importAutoshortsVideo,
  };
}
