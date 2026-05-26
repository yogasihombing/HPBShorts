import React, { useMemo, useState } from 'react';
import { Film, Loader2, AlertTriangle, Download, Share2, RotateCcw, Wand2, CheckCircle2, Clock3, Sparkles, Video, Volume2, Image as ImageIcon } from 'lucide-react';
import { getApiUrl } from '../config';
import { VIDEO_STYLES, ASPECT_RATIOS, DURATIONS, RESOLUTIONS, PROMPT_EXAMPLES } from '../features/ai-video/constants/aiVideoOptions';
import { validatePrompt } from '../features/ai-video/utils/aiVideoValidation';
import { useAiVideoHistory } from '../features/ai-video/hooks/useAiVideoHistory';
import { useAiVideoGeneration } from '../features/ai-video/hooks/useAiVideoGeneration';

const parseDate = (value) => {
  if (!value) return '-';
  try {
    return new Date(value).toLocaleString('id-ID', { dateStyle: 'medium', timeStyle: 'short' });
  } catch {
    return '-';
  }
};

const statusLabel = (s) => {
  if (s === 'queued') return 'Menganalisis prompt...';
  if (s === 'processing') return 'Mengirim ke provider AI...';
  if (s === 'completed') return 'Video berhasil dibuat';
  if (s === 'failed') return 'Gagal membuat video';
  return 'Video sedang dibuat...';
};

export default function AiVideoGeneratorScreen() {
  const [prompt, setPrompt] = useState('');
  const [style, setStyle] = useState('cinematic');
  const [aspectRatio, setAspectRatio] = useState('9:16');
  const [duration, setDuration] = useState(5);
  const [resolution, setResolution] = useState('720p');
  const [withAudio, setWithAudio] = useState(true);
  const { history, usage, loadHistory, loadUsage } = useAiVideoHistory();
  const {
    job,
    setJob,
    status,
    error,
    errorCode,
    handleGenerate: runGenerate,
    handleRetryJob: runRetry,
    handleDownload,
    handleShare: runShare,
  } = useAiVideoGeneration({ loadHistory, loadUsage });

  const promptError = useMemo(() => validatePrompt(prompt), [prompt]);
  const isGenerating = status === 'queued' || status === 'processing';
  const estimatedCredit = useMemo(() => {
    let base = duration === 10 ? 3 : duration === 8 ? 2 : 1;
    if (resolution === '1080p') base *= 2;
    if (withAudio) base += 1;
    return base;
  }, [duration, resolution, withAudio]);

  const blockedByDailyLimit = !!usage && usage.remainingToday <= 0;
  const blockedByCredit = !!usage?.requireCredit && Number(usage.creditBalance || 0) < estimatedCredit;

  const handleGenerate = async () => {
    if (promptError || isGenerating || blockedByDailyLimit || blockedByCredit) return;
    await runGenerate({ prompt, style, aspectRatio, duration, resolution, withAudio });
  };
  const handleRetryJob = (jobId) => runRetry(jobId);
  const handleShare = () => runShare(prompt);

  const applyExample = (value) => setPrompt(value);

  return (
    <div className="h-full overflow-y-auto custom-scrollbar p-4 md:p-8">
      <div className="max-w-7xl mx-auto space-y-6">
        <div>
          <h1 className="text-3xl font-black text-white flex items-center gap-3"><Film size={28} className="text-primary" />Buat Video AI</h1>
          <p className="text-zinc-400 mt-2">Ubah teks menjadi video dengan AI</p>
        </div>

        <div className="grid grid-cols-1 xl:grid-cols-5 gap-5">
          <section className="xl:col-span-3 space-y-5">
            <div className="glass-panel p-5 space-y-4">
              <div>
                <label htmlFor="prompt-video" className="block text-sm font-semibold text-zinc-100 mb-2">Tulis prompt video</label>
                <textarea
                  id="prompt-video"
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  rows={5}
                  maxLength={1000}
                  className="input-field resize-y min-h-[120px]"
                  placeholder="Contoh: Seorang pensiunan tersenyum sambil menggunakan aplikasi di ruang tamu, suasana hangat dan natural"
                />
                <p className="text-xs text-zinc-500 mt-2">Jelaskan adegan, suasana, gaya kamera, dan mood video yang diinginkan.</p>
                <div className="mt-2 flex items-center justify-between text-xs gap-3">
                  <span className="text-zinc-500">{prompt.length}/1000</span>
                  {promptError ? <span className="text-red-400">{promptError}</span> : <span className="text-zinc-500">Prompt valid.</span>}
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                {PROMPT_EXAMPLES.map((e) => (
                  <button key={e.label} onClick={() => applyExample(e.value)} className="px-3 py-2 rounded-lg border border-white/15 bg-white/5 hover:bg-white/10 text-xs text-zinc-200 focus:outline-none focus:ring-2 focus:ring-primary/60">
                    {e.label}
                  </button>
                ))}
              </div>

              <div className="rounded-xl border border-white/10 bg-black/20 p-4 text-xs text-zinc-300 space-y-2">
                <p className="font-semibold text-zinc-100 inline-flex items-center gap-2"><Sparkles size={14} />Tips prompt bagus</p>
                <p>Siapa/apa objek utama?</p>
                <p>Di mana lokasinya?</p>
                <p>Apa aktivitasnya?</p>
                <p>Bagaimana suasananya?</p>
                <p>Gaya kamera seperti apa?</p>
                <p className="text-zinc-400">Contoh: Seorang pensiunan Indonesia tersenyum sambil menggunakan aplikasi di ruang tamu, suasana pagi yang hangat, kamera bergerak pelan, gaya realistis cinematic.</p>
              </div>
            </div>

            <div className="glass-panel p-5 space-y-4">
              <p className="text-sm font-semibold text-zinc-100">Pengaturan Video</p>
              <div className="grid md:grid-cols-2 gap-4">
                <Selector title="Gaya Video" options={VIDEO_STYLES} value={style} onChange={setStyle} />
                <Selector title="Rasio Video" options={ASPECT_RATIOS} value={aspectRatio} onChange={setAspectRatio} withBadge />
                <Selector title="Durasi" options={DURATIONS.map((d) => ({ id: String(d), label: `${d} detik` }))} value={String(duration)} onChange={(v) => setDuration(Number(v))} />
                <Selector title="Resolusi" options={RESOLUTIONS.map((r) => ({ id: r, label: r }))} value={resolution} onChange={setResolution} />
              </div>

              <label className="inline-flex items-center gap-2 text-sm text-zinc-200" aria-label="Gunakan audio">
                <input type="checkbox" className="rounded border-white/20 bg-white/5" checked={withAudio} onChange={(e) => setWithAudio(e.target.checked)} />
                <span className="inline-flex items-center gap-2"><Volume2 size={14} />Gunakan Audio</span>
              </label>

              <div className="rounded-xl border border-white/10 bg-black/20 p-4 text-xs text-zinc-300 space-y-1">
                <p>Estimasi credit: <b className="text-zinc-100">{estimatedCredit}</b></p>
                <p>Sisa generate hari ini: <b className="text-zinc-100">{usage ? usage.remainingToday : '-'}</b></p>
                {usage?.requireCredit && <p>Credit tersedia: <b className="text-zinc-100">{usage.creditBalance}</b></p>}
                <p className="text-zinc-500">Pembuatan video AI menggunakan kredit karena prosesnya membutuhkan komputasi tinggi.</p>
              </div>

              {blockedByDailyLimit && <AlertBox text="Batas generate video hari ini sudah tercapai." />}
              {blockedByCredit && <AlertBox text="Credit tidak cukup untuk membuat video dengan konfigurasi ini." />}

              <div className="flex flex-wrap gap-3">
                <button
                  onClick={handleGenerate}
                  disabled={!!promptError || isGenerating || blockedByDailyLimit || blockedByCredit}
                  className="btn-primary inline-flex items-center gap-2 focus:outline-none focus:ring-2 focus:ring-primary/60"
                  aria-label="Buat Video"
                >
                  {isGenerating ? <Loader2 size={16} className="animate-spin" /> : <Wand2 size={16} />}
                  Buat Video
                </button>
                {status === 'failed' && errorCode !== 'safety_rejected' && (
                  <button onClick={handleGenerate} className="px-4 py-3 rounded-xl border border-white/15 bg-white/5 hover:bg-white/10 text-sm text-zinc-200 inline-flex items-center gap-2 focus:outline-none focus:ring-2 focus:ring-white/40" aria-label="Coba Lagi">
                    <RotateCcw size={16} /> Coba Lagi
                  </button>
                )}
              </div>
            </div>
          </section>

          <section className="xl:col-span-2 space-y-5">
            {(isGenerating || status === 'queued' || status === 'processing') && (
              <div className="glass-panel p-5 space-y-3">
                <p className="text-white font-semibold inline-flex items-center gap-2"><Clock3 size={16} className="text-primary" />Video sedang dibuat...</p>
                <p className="text-sm text-zinc-400">{statusLabel(status)}</p>
                <div className="w-full bg-white/10 rounded-full h-2 overflow-hidden" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(Number(job?.progress || 0))}>
                  <div className="h-full bg-gradient-to-r from-primary to-primary-light transition-all" style={{ width: `${Math.max(8, Number(job?.progress || 0))}%` }} />
                </div>
                <p className="text-xs text-zinc-500">Proses ini dapat memakan waktu beberapa menit.</p>
                <p className="text-xs text-zinc-500">Tahap: Menganalisis prompt... • Mengirim ke provider AI... • Memproses video... • Menyiapkan hasil...</p>
              </div>
            )}

            {status === 'failed' && error && (
              <div className="glass-panel p-4 border border-red-500/30 bg-red-500/10 text-red-100 text-sm space-y-3">
                <div className="inline-flex items-start gap-2">
                  <AlertTriangle size={16} className="mt-0.5" />
                  <div>
                    <p className="font-semibold">Gagal membuat video</p>
                    <p className="text-red-200/90">{error}</p>
                  </div>
                </div>
                <div className="flex gap-2">
                  {errorCode !== 'safety_rejected' && <button onClick={handleGenerate} className="px-3 py-2 rounded-lg border border-white/20 bg-white/10 hover:bg-white/20 text-xs">Coba Lagi</button>}
                  <button onClick={() => document.getElementById('prompt-video')?.focus()} className="px-3 py-2 rounded-lg border border-white/20 bg-white/10 hover:bg-white/20 text-xs">Edit Prompt</button>
                </div>
              </div>
            )}

            {job?.status === 'completed' && job?.videoUrl && (
              <div className="glass-panel p-5 space-y-4">
                <p className="text-green-300 font-semibold inline-flex items-center gap-2"><CheckCircle2 size={16} />Video berhasil dibuat</p>
                <video controls poster={job.thumbnailUrl ? getApiUrl(job.thumbnailUrl) : undefined} className="w-full rounded-xl bg-black max-h-[420px]" src={getApiUrl(job.videoUrl)} />
                <div className="grid grid-cols-2 gap-2 text-xs text-zinc-400">
                  <Meta label="Rasio" value={aspectRatio} />
                  <Meta label="Durasi" value={`${duration} detik`} />
                  <Meta label="Resolusi" value={resolution} />
                  <Meta label="Audio" value={withAudio ? 'On' : 'Off'} />
                  <Meta label="Dibuat" value={parseDate(job.createdAt)} />
                </div>
                <div className="flex flex-wrap gap-2">
                  <button onClick={() => handleDownload()} className="btn-primary inline-flex items-center gap-2" aria-label="Unduh"><Download size={15} />Unduh</button>
                  <button onClick={handleShare} className="px-3 py-2 rounded-lg border border-white/20 bg-white/5 hover:bg-white/10 text-xs inline-flex items-center gap-2" aria-label="Bagikan"><Share2 size={14} />Bagikan</button>
                  <button onClick={handleGenerate} className="px-3 py-2 rounded-lg border border-white/20 bg-white/5 hover:bg-white/10 text-xs inline-flex items-center gap-2" aria-label="Buat Lagi"><RotateCcw size={14} />Buat Lagi</button>
                  <button onClick={() => setPrompt(prompt)} className="px-3 py-2 rounded-lg border border-white/20 bg-white/5 hover:bg-white/10 text-xs inline-flex items-center gap-2" aria-label="Gunakan Prompt Lagi"><Wand2 size={14} />Gunakan Prompt Ini Lagi</button>
                </div>
              </div>
            )}
          </section>
        </div>

        <div className="glass-panel p-5 space-y-3">
          <h2 className="text-lg font-semibold text-white">Riwayat Pembuatan</h2>
          {history.length === 0 && (
            <div className="rounded-xl border border-white/10 bg-black/20 p-6 text-center text-zinc-400 text-sm">
              Belum ada video yang dibuat. Mulai dari prompt pertama kamu.
            </div>
          )}
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {history.map((item) => {
              const canRetry = item.status === 'failed' && item.errorCode !== 'safety_rejected';
              return (
                <div key={item.jobId} className="p-3 rounded-xl border border-white/10 bg-white/5 space-y-2">
                  <div className="aspect-video rounded-lg bg-black/40 border border-white/10 overflow-hidden flex items-center justify-center">
                    {item.thumbnailUrl ? (
                      <img src={getApiUrl(item.thumbnailUrl)} alt="thumbnail" className="w-full h-full object-cover" />
                    ) : (
                      <ImageIcon size={18} className="text-zinc-600" />
                    )}
                  </div>
                  <p className="text-sm text-zinc-100 line-clamp-2 min-h-[40px]">{item.prompt}</p>
                  <p className="text-xs text-zinc-500">{parseDate(item.createdAt)}</p>
                  <p className="text-xs text-zinc-300">Status: <span className="font-semibold">{item.status}</span></p>
                  <div className="flex flex-wrap gap-2 pt-1">
                    {item.status === 'completed' && (
                      <>
                        <button onClick={() => setJob(item)} className="px-2.5 py-1.5 rounded-md border border-white/15 bg-white/5 hover:bg-white/10 text-xs">Lihat Hasil</button>
                        {item.videoUrl && <button onClick={() => handleDownload(item)} className="px-2.5 py-1.5 rounded-md border border-white/15 bg-white/5 hover:bg-white/10 text-xs">Unduh</button>}
                      </>
                    )}
                    {canRetry && <button onClick={() => handleRetryJob(item.jobId)} className="px-2.5 py-1.5 rounded-md border border-white/15 bg-white/5 hover:bg-white/10 text-xs">Coba Lagi</button>}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}

function Selector({ title, options, value, onChange, withBadge = false }) {
  return (
    <div>
      <p className="text-sm font-medium text-zinc-200 mb-2">{title}</p>
      <div className="flex flex-wrap gap-2">
        {options.map((item) => (
          <button
            key={item.id}
            onClick={() => onChange(item.id)}
            className={`px-3 py-2 rounded-lg text-xs border transition-colors focus:outline-none focus:ring-2 focus:ring-primary/60 ${value === item.id ? 'bg-primary/20 border-primary/40 text-white' : 'bg-white/5 border-white/10 text-zinc-300 hover:bg-white/10'}`}
            aria-label={`${title} ${item.label}`}
          >
            <span className="font-medium">{item.label}</span>
            {withBadge && item.badge && <span className="ml-2 text-[10px] text-zinc-400">{item.badge}</span>}
          </button>
        ))}
      </div>
    </div>
  );
}

function AlertBox({ text }) {
  return (
    <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-amber-100 text-xs" role="alert">
      {text}
    </div>
  );
}

function Meta({ label, value }) {
  return (
    <p><span className="text-zinc-500">{label}:</span> <span className="text-zinc-200">{value || '-'}</span></p>
  );
}
