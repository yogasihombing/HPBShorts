import React, { useState, useEffect } from 'react';
import { Download, Share2, Instagram, Youtube, Video, CheckCircle, AlertCircle, X, Loader2, Copy, Wand2, Type, Calendar, Clock, Languages } from 'lucide-react';
import { getApiUrl } from '../config';
import SubtitleModal from './SubtitleModal';
import HookModal from './HookModal';
import TranslateModal from './TranslateModal';
import { getClipTotalScore, getLowestScoreComponent, getScoreRecommendation, getTopScoreComponents, getSelectionReason } from '../lib/clipScore';
import { getClipPackage, normalizeHashtagInput, packageSourceLabel } from '../lib/platformPackages';
import { getQaStatus, qaBadgeLabel } from '../lib/qualityGate';

export default function ResultCard({
    clip,
    index,
    jobId,
    uploadPostKey,
    uploadUserId,
    geminiApiKey,
    serverGeminiKeyAvailable = false,
    elevenLabsKey,
    onPlay,
    onPause,
    selected = false,
    onToggleSelect,
}) {
    const [showModal, setShowModal] = useState(false);
    const [showSubtitleModal, setShowSubtitleModal] = useState(false);
    const videoRef = React.useRef(null);
    const originalVideoUrl = getApiUrl(clip.video_url); // Never changes — used for Remotion previews
    const [currentVideoUrl, setCurrentVideoUrl] = useState(originalVideoUrl);

    const [platforms, setPlatforms] = useState({
        tiktok: true,
        instagram: true,
        youtube: true
    });
    const [postTitle, setPostTitle] = useState("");
    const [postDescription, setPostDescription] = useState("");
    const [isScheduling, setIsScheduling] = useState(false);
    const [scheduleDate, setScheduleDate] = useState("");

    const [posting, setPosting] = useState(false);
    const [postResult, setPostResult] = useState(null);

    const [isEditing, setIsEditing] = useState(false);
    const [isSubtitling, setIsSubtitling] = useState(false);
    const [isHooking, setIsHooking] = useState(false);
    const [isTranslating, setIsTranslating] = useState(false);
    const [showHookModal, setShowHookModal] = useState(false);
    const [showTranslateModal, setShowTranslateModal] = useState(false);
    const [editError, setEditError] = useState(null);
    const [localQaResult, setLocalQaResult] = useState(null);
    const [isRunningQa, setIsRunningQa] = useState(false);

    const [clipDuration, setClipDuration] = useState(clip.end && clip.start ? clip.end - clip.start : 30);
    const [packagePlatform, setPackagePlatform] = useState('tiktok');
    const [packageDraft, setPackageDraft] = useState({ title: '', caption: '', hashtags: '' });
    const [packageSource, setPackageSource] = useState('');
    const [packageLoading, setPackageLoading] = useState(false);
    const [localPackages, setLocalPackages] = useState(() => (
        clip?.platform_packages && typeof clip.platform_packages === 'object' ? clip.platform_packages : {}
    ));

    // Accumulate Remotion layers across operations
    const [activeLayers, setActiveLayers] = useState({ subtitles: null, hook: null, effects: null });
    const totalScore = getClipTotalScore(clip);
    const topComponents = getTopScoreComponents(clip?.score_breakdown, 2);
    const selectionReason = getSelectionReason(clip);
    const lowestScoreComponent = getLowestScoreComponent(clip?.score_breakdown);
    const scoreRecommendation = getScoreRecommendation(clip?.score_breakdown);
    // Merge local QA result so UI updates immediately after running QA
    const mergedClip = localQaResult ? { ...clip, qa_last: localQaResult } : clip;
    const qaStatus = getQaStatus(mergedClip);
    const qaBlocked = qaStatus === 'blocked';
    const qaReason = (() => {
        const byPlatform = mergedClip?.quality_gate_v2_by_platform;
        if (byPlatform && typeof byPlatform === 'object') {
            const first = Object.values(byPlatform)[0];
            const checks = Array.isArray(first?.checks) ? first.checks : [];
            const failed = checks.find((c) => String(c?.status || '') === 'fail');
            const reason = String(failed?.reason || first?.status || '').trim();
            if (reason) return reason;
        }
        const errors = Array.isArray(mergedClip?.qa_last?.errors) ? mergedClip.qa_last.errors : [];
        return String(errors[0] || '').trim();
    })();
    const [selectedHookId, setSelectedHookId] = useState(() => String(clip?.selected_hook_id || ''));
    const hookVariants = Array.isArray(clip?.hook_variants) ? clip.hook_variants : [];
    const currentPackage = getClipPackage({ ...clip, platform_packages: localPackages }, packagePlatform);

    const parseApiError = async (res, fallback = 'Permintaan gagal') => {
        const text = await res.text().catch(() => '');
        if (!text) return fallback;
        try {
            const parsed = JSON.parse(text);
            const detail = parsed?.detail;
            if (typeof detail === 'string') return detail;
            if (detail) return JSON.stringify(detail);
        } catch (_) {
            return text;
        }
        return text;
    };

    const getActionInputFilename = () => {
        if (!currentVideoUrl || currentVideoUrl.startsWith('blob:')) return undefined;
        const normalized = currentVideoUrl.split('?')[0];
        return normalized.split('/').pop() || undefined;
    };

    const applyPackageToLocalState = (platform, pkg) => {
        if (!pkg || typeof pkg !== 'object') return;
        setLocalPackages((prev) => ({ ...prev, [platform]: pkg }));
        setPackageDraft({
            title: String(pkg.title || ''),
            caption: String(pkg.caption || ''),
            hashtags: Array.isArray(pkg.hashtags) ? pkg.hashtags.join(' ') : '',
        });
        setPackageSource(String(pkg.source || ''));
    };

    // Fetch clip duration from transcript endpoint
    useEffect(() => {
        if (!jobId || index === undefined) return;
        fetch(getApiUrl(`/api/clip/${jobId}/${index}/transcript`))
            .then(res => res.ok ? res.json() : null)
            .then(data => {
                if (data && data.durationSec) setClipDuration(data.durationSec);
            })
            .catch(() => {});
    }, [jobId, index]);

    useEffect(() => {
        setCurrentVideoUrl(originalVideoUrl);
        setActiveLayers({ subtitles: null, hook: null, effects: null });
        setLocalPackages(clip?.platform_packages && typeof clip.platform_packages === 'object' ? clip.platform_packages : {});
    }, [originalVideoUrl, clip?.platform_packages]);

    // Initialize/Reset form when modal opens
    useEffect(() => {
        if (showModal) {
            setPostTitle(clip.video_title_for_youtube_short || "Short Viral");
            setPostDescription(clip.video_description_for_instagram || clip.video_description_for_tiktok || "");
            setIsScheduling(false);
            setScheduleDate("");
            setPostResult(null);
        }
    }, [showModal, clip]);

    useEffect(() => {
        if (!currentPackage) {
            setPackageDraft({ title: '', caption: '', hashtags: '' });
            setPackageSource('');
            return;
        }
        setPackageDraft({
            title: String(currentPackage.title || ''),
            caption: String(currentPackage.caption || ''),
            hashtags: Array.isArray(currentPackage.hashtags) ? currentPackage.hashtags.join(' ') : '',
        });
        setPackageSource(String(currentPackage.source || ''));
    }, [currentPackage, packagePlatform]);

    useEffect(() => {
        setSelectedHookId(String(clip?.selected_hook_id || ''));
    }, [clip?.selected_hook_id]);

    const handleGeneratePackage = async () => {
        setPackageLoading(true);
        try {
            const res = await fetch(getApiUrl('/api/platform-packages/generate'), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    job_id: jobId,
                    clip_ids: [`clip_${index + 1}`],
                    platforms: [packagePlatform],
                    force_regenerate: true,
                }),
            });
            if (!res.ok) throw new Error(await parseApiError(res, 'Generate package gagal'));
            const data = await res.json();
            const result0 = data?.results?.[0];
            if (result0?.status === 'failed') throw new Error(`Generate package gagal: ${result0?.reason || 'clip tidak ditemukan di metadata'}`);
            const pkg = result0?.platforms?.[packagePlatform];
            if (!pkg || typeof pkg !== 'object') throw new Error('Package tidak dihasilkan — pastikan metadata job tersedia di server.');
            applyPackageToLocalState(packagePlatform, pkg);
        } catch (e) {
            setEditError(e.message);
        } finally {
            setPackageLoading(false);
        }
    };

    const handleSavePackage = async () => {
        setPackageLoading(true);
        try {
            const res = await fetch(getApiUrl('/api/platform-packages/update'), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    job_id: jobId,
                    clip_id: `clip_${index + 1}`,
                    platform: packagePlatform,
                    package: {
                        title: packageDraft.title,
                        caption: packageDraft.caption,
                        hashtags: normalizeHashtagInput(packageDraft.hashtags),
                    },
                }),
            });
            if (!res.ok) throw new Error(await parseApiError(res, 'Save edit gagal'));
            const data = await res.json();
            const pkg = data?.package;
            if (!pkg || typeof pkg !== 'object') throw new Error('Package tidak tersimpan — respons server tidak valid.');
            applyPackageToLocalState(packagePlatform, { ...pkg, source: pkg.source || 'manual' });
        } catch (e) {
            setEditError(e.message);
        } finally {
            setPackageLoading(false);
        }
    };

    const handleRunQa = async () => {
        if (!jobId) return;
        setIsRunningQa(true);
        setEditError(null);
        try {
            const res = await fetch(getApiUrl(`/api/qa/${jobId}/${index}`));
            if (!res.ok) throw new Error(await parseApiError(res, 'QA gagal'));
            const data = await res.json();
            setLocalQaResult(data);
        } catch (e) {
            setEditError(`QA gagal: ${e.message}`);
        } finally {
            setIsRunningQa(false);
        }
    };

    const handleAutoEdit = async () => {
        setIsEditing(true);
        setEditError(null);
        try {
            const apiKey = geminiApiKey || localStorage.getItem('gemini_key') || '';

            if (!apiKey && !serverGeminiKeyAvailable) {
                throw new Error("API Key Gemini belum diatur. Silakan atur di Pengaturan.");
            }

            const headers = { 'Content-Type': 'application/json' };
            if (apiKey) headers['X-Gemini-Key'] = apiKey;

            // Try Remotion effects endpoint first
            const effectsRes = await fetch(getApiUrl('/api/effects/generate'), {
                method: 'POST',
                headers,
                body: JSON.stringify({
                    job_id: jobId,
                    clip_index: index,
                    input_filename: getActionInputFilename()
                })
            });

            if (effectsRes.ok) {
                const data = await effectsRes.json();
                if (data.effects && data.effects.segments) {
                    const newLayers = { ...activeLayers, effects: data.effects };
                    setActiveLayers(newLayers);
                    const { renderInBrowser: render } = await import('../lib/renderInBrowser');
                    const blobUrl = await render({
                        videoUrl: originalVideoUrl,
                        durationInSeconds: clipDuration,
                        subtitles: newLayers.subtitles,
                        hook: newLayers.hook,
                        effects: newLayers.effects,
                    });
                    setCurrentVideoUrl(blobUrl);
                    if (videoRef.current) videoRef.current.load();
                    return;
                }
            }

            // Fallback: legacy FFmpeg edit endpoint
            const res = await fetch(getApiUrl('/api/edit'), {
                method: 'POST',
                headers,
                body: JSON.stringify({
                    job_id: jobId,
                    clip_index: index,
                    input_filename: getActionInputFilename()
                })
            });

            if (!res.ok) {
                throw new Error(await parseApiError(res, 'Edit otomatis gagal'));
            }

            const data = await res.json();
            if (data.new_video_url) {
                setCurrentVideoUrl(getApiUrl(data.new_video_url));
                if (videoRef.current) {
                    videoRef.current.load();
                }
            }

        } catch (e) {
            setEditError(e.message);
            setTimeout(() => setEditError(null), 5000);
        } finally {
            setIsEditing(false);
        }
    };

    const handleSubtitle = async (options) => {
        setIsSubtitling(true);
        setEditError(null);
        try {
            if (options.remotion) {
                // Accumulate layer and render all layers together
                const newLayers = { ...activeLayers, subtitles: options.remotion };
                setActiveLayers(newLayers);
                const { renderInBrowser: render } = await import('../lib/renderInBrowser');
                const blobUrl = await render({
                    videoUrl: originalVideoUrl,
                    durationInSeconds: clipDuration,
                    subtitles: newLayers.subtitles,
                    hook: newLayers.hook,
                    effects: newLayers.effects,
                });
                setCurrentVideoUrl(blobUrl);
                if (videoRef.current) videoRef.current.load();
                setShowSubtitleModal(false);
                return;
            }

            // Fallback: legacy FFmpeg
            const res = await fetch(getApiUrl('/api/subtitle'), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    job_id: jobId,
                    clip_index: index,
                    position: options.position,
                    font_size: options.fontSize,
                    font_name: options.fontName,
                    font_color: options.fontColor,
                    border_color: options.borderColor,
                    border_width: options.borderWidth,
                    bg_color: options.bgColor,
                    bg_opacity: options.bgOpacity,
                    input_filename: getActionInputFilename()
                })
            });

            if (!res.ok) throw new Error(await res.text());
            const data = await res.json();
            if (data.new_video_url) {
                setCurrentVideoUrl(getApiUrl(data.new_video_url));
                if (videoRef.current) videoRef.current.load();
                setShowSubtitleModal(false);
            }
        } catch (e) {
            setEditError(e.message);
            setTimeout(() => setEditError(null), 5000);
        } finally {
            setIsSubtitling(false);
        }
    };

    const handleHook = async (hookData) => {
        setIsHooking(true);
        setEditError(null);
        try {
            if (hookData.remotion) {
                // Accumulate layer and render all layers together
                const newLayers = { ...activeLayers, hook: hookData.remotion };
                setActiveLayers(newLayers);
                const { renderInBrowser: render } = await import('../lib/renderInBrowser');
                const blobUrl = await render({
                    videoUrl: originalVideoUrl,
                    durationInSeconds: clipDuration,
                    subtitles: newLayers.subtitles,
                    hook: newLayers.hook,
                    effects: newLayers.effects,
                });
                setCurrentVideoUrl(blobUrl);
                if (videoRef.current) videoRef.current.load();
                setShowHookModal(false);
                return;
            }

            // Fallback: legacy FFmpeg
            const payload = typeof hookData === 'string'
                ? { text: hookData, position: 'top', size: 'M' }
                : hookData;

            const res = await fetch(getApiUrl('/api/hook'), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    job_id: jobId,
                    clip_index: index,
                    text: payload.text,
                    position: payload.position,
                    size: payload.size,
                    input_filename: getActionInputFilename()
                })
            });

            if (!res.ok) throw new Error(await res.text());
            const data = await res.json();
            if (data.new_video_url) {
                setCurrentVideoUrl(getApiUrl(data.new_video_url));
                if (videoRef.current) videoRef.current.load();
                setShowHookModal(false);
            }
        } catch (e) {
            setEditError(e.message);
            setTimeout(() => setEditError(null), 5000);
        } finally {
            setIsHooking(false);
        }
    };

    const handleSelectHookVariant = async (hookId) => {
        if (!hookId || !jobId) return;
        const previousHookId = selectedHookId;
        setSelectedHookId(hookId);
        try {
            const res = await fetch(getApiUrl('/api/clip/hook/select'), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    job_id: jobId,
                    clip_index: index,
                    hook_id: hookId,
                }),
            });
            if (!res.ok) throw new Error(await res.text());
        } catch (e) {
            setSelectedHookId(previousHookId);
            setEditError(e.message || 'Gagal memilih hook');
            setTimeout(() => setEditError(null), 4000);
        }
    };

    const handleTranslate = async (options) => {
        console.log('[Translate] Starting translation with options:', options);
        setIsTranslating(true);
        setEditError(null);
        try {
            const apiKey = elevenLabsKey;
            console.log('[Translate] API Key available:', !!apiKey);

            if (!apiKey) {
                throw new Error("API Key ElevenLabs belum diatur. Silakan atur di Pengaturan.");
            }

            const requestBody = {
                job_id: jobId,
                clip_index: index,
                target_language: options.targetLanguage,
                input_filename: getActionInputFilename()
            };
            console.log('[Translate] Request body:', requestBody);
            console.log('[Translate] Sending request to /api/translate');

            const res = await fetch(getApiUrl('/api/translate'), {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-ElevenLabs-Key': apiKey
                },
                body: JSON.stringify(requestBody)
            });

            console.log('[Translate] Response status:', res.status);

            if (!res.ok) {
                const errText = await res.text();
                console.error('[Translate] Error response:', errText);
                try {
                    const jsonErr = JSON.parse(errText);
                    throw new Error(jsonErr.detail || errText);
                } catch (e) {
                    if (e.message !== errText) throw e;
                    throw new Error(errText);
                }
            }

            const data = await res.json();
            console.log('[Translate] Success response:', data);
            if (data.new_video_url) {
                setCurrentVideoUrl(getApiUrl(data.new_video_url));
                if (videoRef.current) {
                    videoRef.current.load();
                }
                setShowTranslateModal(false);
            }

        } catch (e) {
            console.error('[Translate] Exception:', e);
            setEditError(e.message);
            setTimeout(() => setEditError(null), 5000);
        } finally {
            setIsTranslating(false);
        }
    };

    const handlePost = async () => {
        if (!uploadPostKey || !uploadUserId) {
            setPostResult({ success: false, msg: "API Key atau User ID belum diatur." });
            return;
        }

        const selectedPlatforms = Object.keys(platforms).filter(k => platforms[k]);
        if (selectedPlatforms.length === 0) {
            setPostResult({ success: false, msg: "Pilih minimal satu platform." });
            return;
        }

        if (isScheduling && !scheduleDate) {
            setPostResult({ success: false, msg: "Silakan pilih tanggal dan waktu." });
            return;
        }

        setPosting(true);
        setPostResult(null);

        try {
            const payload = {
                job_id: jobId,
                clip_index: index,
                api_key: uploadPostKey,
                user_id: uploadUserId,
                platforms: selectedPlatforms,
                title: postTitle,
                description: postDescription
            };

            if (isScheduling && scheduleDate) {
                // Convert to ISO-8601
                payload.scheduled_date = new Date(scheduleDate).toISOString();
                // Optional: pass timezone if needed, backend defaults to UTC or we can send user's timezone
                payload.timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
            }

            const res = await fetch(getApiUrl('/api/social/post'), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            if (!res.ok) {
                throw new Error(await parseApiError(res, 'Publish gagal'));
            }

            setPostResult({ success: true, msg: isScheduling ? "Berhasil dijadwalkan!" : "Berhasil dipublikasikan!" });
            setTimeout(() => {
                setShowModal(false);
                setPostResult(null);
            }, 3000);

        } catch (e) {
            setPostResult({ success: false, msg: `Gagal: ${e.message}` });
        } finally {
            setPosting(false);
        }
    };

    return (
        <div className="bg-surface border border-white/5 rounded-2xl overflow-hidden flex flex-col md:flex-row group hover:border-white/10 transition-all animate-[fadeIn_0.5s_ease-out] min-h-[300px] h-auto" style={{ animationDelay: `${index * 0.1}s` }}>
            {/* Left: Video Preview (Responsive Width) */}
            <div className="w-full md:w-[180px] lg:w-[200px] bg-black relative shrink-0 aspect-[9/16] md:aspect-auto group/video">
                <video
                    ref={videoRef}
                    src={currentVideoUrl}
                    controls
                    className="w-full h-full object-cover"
                    playsInline
                    onPlay={() => {
                        const currentTime = videoRef.current ? videoRef.current.currentTime : 0;
                        onPlay && onPlay(clip.start + currentTime);
                    }}
                    onPause={() => onPause && onPause()}
                    onEnded={() => {
                        if (videoRef.current) {
                            videoRef.current.currentTime = 0;
                            videoRef.current.play();
                        }
                    }}
                />
                <div className="absolute top-3 left-3 flex gap-2">
                    <span className="bg-black/60 backdrop-blur-md text-white text-[10px] font-bold px-2 py-1 rounded-md border border-white/10 uppercase tracking-wide">
                        Clip {index + 1}
                    </span>
                </div>
                <div className="absolute top-3 right-3">
                    <button
                        type="button"
                        onClick={() => onToggleSelect && onToggleSelect(index)}
                        className={`rounded-md border px-2 py-1 text-[10px] font-bold transition-colors ${
                            selected
                                ? 'bg-emerald-500/25 border-emerald-400/60 text-emerald-200'
                                : 'bg-black/60 border-white/20 text-zinc-200 hover:bg-black/80'
                        }`}
                    >
                        {selected ? 'Terpilih' : 'Pilih'}
                    </button>
                </div>

                {/* Auto Edit Overlay if Processing */}
                {isEditing && (
                    <div className="absolute inset-0 bg-black/60 backdrop-blur-sm flex flex-col items-center justify-center z-10 p-4 text-center">
                        <Loader2 size={32} className="text-primary animate-spin mb-3" />
                        <span className="text-xs font-bold text-white uppercase tracking-wider">Proses AI sedang berjalan...</span>
                        <span className="text-[10px] text-zinc-400 mt-1">Menerapkan edit viral & zoom</span>
                    </div>
                )}
            </div>

            {/* Right: Content & Details */}
            <div className="flex-1 p-4 md:p-5 flex flex-col bg-[#121214] overflow-hidden min-w-0">
                <div className="mb-4">
                    <h3 className="text-base font-bold text-white leading-tight line-clamp-2 mb-2 break-words" title={clip.video_title_for_youtube_short}>
                        {clip.video_title_for_youtube_short || "Klip Viral Berhasil Dibuat"}
                    </h3>
                    <div className="mb-2 rounded-lg border border-white/10 bg-black/20 px-2.5 py-2">
                        <div className="flex flex-wrap items-center gap-2 text-xs">
                            <span className="text-zinc-400">Score:</span>
                            <span className="font-bold text-white">{typeof totalScore === 'number' ? totalScore : 'Unscored'}</span>
                            {topComponents.length > 0 && (
                                <>
                                    <span className="text-zinc-600">•</span>
                                    <span className="text-zinc-400">Top:</span>
                                    <span className="text-zinc-300">
                                        {topComponents.map((c) => `${c.label} ${c.value}`).join(' • ')}
                                    </span>
                                </>
                            )}
                            <span className="text-zinc-600">•</span>
                            <span className="text-zinc-400">QA:</span>
                            <span className={`font-bold ${
                                qaStatus === 'blocked' ? 'text-red-300' : qaStatus === 'warning' ? 'text-yellow-300' : qaStatus === 'passed' ? 'text-emerald-300' : 'text-zinc-400'
                            }`}>
                                {qaBadgeLabel(qaStatus)}
                            </span>
                            <button
                                type="button"
                                onClick={handleRunQa}
                                disabled={isRunningQa}
                                className="px-1.5 py-0.5 text-[9px] rounded border border-blue-500/30 text-blue-300 hover:bg-blue-500/10 disabled:opacity-50 shrink-0"
                            >
                                {isRunningQa ? '...' : 'Run QA'}
                            </button>
                        </div>
                        <p className="mt-1 text-[11px] text-zinc-500 line-clamp-1" title={selectionReason}>
                            {selectionReason}
                        </p>
                        {qaBlocked && (
                            <p className="mt-1 text-[11px] text-red-300 line-clamp-2" title={qaReason || 'Publish diblokir oleh Quality Gate v2'}>
                                QA blocked: {qaReason || 'Periksa kualitas clip sebelum publish.'}
                            </p>
                        )}
                        <p className="mt-1 text-[11px] text-zinc-400 line-clamp-2" title={scoreRecommendation}>
                            Focus: {lowestScoreComponent ? `${lowestScoreComponent.label} ${lowestScoreComponent.value}` : 'n/a'} - {scoreRecommendation}
                        </p>
                    </div>
                    <div className="flex flex-wrap gap-2 text-[10px] text-zinc-500 font-mono">
                        <span className="bg-white/5 px-1.5 py-0.5 rounded border border-white/5 shrink-0">{Math.floor(clip.end - clip.start)}s</span>
                        <span className="bg-white/5 px-1.5 py-0.5 rounded border border-white/5 shrink-0">#shorts</span>
                        <span className="bg-white/5 px-1.5 py-0.5 rounded border border-white/5 shrink-0">#viral</span>
                    </div>
                </div>

                {/* Scrollable Descriptions Area */}
                <div className="flex-1 overflow-y-auto custom-scrollbar space-y-3 pr-2 mb-4">
                    {/* YouTube */}
                    <div className="bg-black/20 rounded-lg p-3 border border-white/5">
                        <div className="flex items-center gap-2 text-[10px] font-bold text-red-400 mb-1.5 uppercase tracking-wider">
                            <Youtube size={12} className="shrink-0" /> <span className="truncate">Judul YouTube</span>
                        </div>
                        <p className="text-xs text-zinc-300 select-all break-words">
                            {localPackages?.youtube?.title || clip.video_title_for_youtube_short || "Video Short Viral"}
                        </p>
                    </div>

                    {/* TikTok / IG */}
                    <div className="bg-black/20 rounded-lg p-3 border border-white/5">
                        <div className="flex items-center gap-2 text-[10px] font-bold text-zinc-400 mb-1.5 uppercase tracking-wider">
                            <Video size={12} className="text-cyan-400 shrink-0" />
                            <span className="text-zinc-500">/</span>
                            <Instagram size={12} className="text-pink-400 shrink-0" />
                            <span className="truncate">Keterangan</span>
                        </div>
                        <p className="text-xs text-zinc-300 line-clamp-3 hover:line-clamp-none transition-all cursor-pointer select-all break-words">
                            {localPackages?.[packagePlatform]?.caption || clip.video_description_for_tiktok || clip.video_description_for_instagram}
                        </p>
                    </div>

                    <div className="bg-black/20 rounded-lg p-3 border border-white/5">
                        <div className="flex items-center justify-between gap-2 mb-2">
                            <div className="flex items-center gap-1">
                                {['tiktok', 'instagram', 'youtube'].map((p) => (
                                    <button
                                        key={p}
                                        type="button"
                                        onClick={() => setPackagePlatform(p)}
                                        className={`px-2 py-1 text-[10px] rounded border ${
                                            packagePlatform === p ? 'border-primary/60 text-primary' : 'border-white/10 text-zinc-400'
                                        }`}
                                    >
                                        {p === 'tiktok' ? 'TikTok' : p === 'instagram' ? 'Reels' : 'Shorts'}
                                    </button>
                                ))}
                            </div>
                            <span className="text-[10px] text-zinc-500">
                                {packageSource ? packageSourceLabel(packageSource) : currentPackage ? packageSourceLabel(currentPackage?.source) : 'No package'}
                            </span>
                        </div>
                        <input
                            value={packageDraft.title}
                            onChange={(e) => setPackageDraft((prev) => ({ ...prev, title: e.target.value }))}
                            placeholder="Title"
                            className="w-full mb-2 bg-black/40 border border-white/10 rounded px-2 py-1 text-xs text-white"
                        />
                        <textarea
                            value={packageDraft.caption}
                            onChange={(e) => setPackageDraft((prev) => ({ ...prev, caption: e.target.value }))}
                            placeholder="Caption"
                            rows={2}
                            className="w-full mb-2 bg-black/40 border border-white/10 rounded px-2 py-1 text-xs text-white"
                        />
                        <input
                            value={packageDraft.hashtags}
                            onChange={(e) => setPackageDraft((prev) => ({ ...prev, hashtags: e.target.value }))}
                            placeholder="#viral #shorts"
                            className="w-full mb-2 bg-black/40 border border-white/10 rounded px-2 py-1 text-xs text-white"
                        />
                        <div className="flex gap-2">
                            <button type="button" onClick={handleGeneratePackage} disabled={packageLoading} className="px-2 py-1 text-[10px] rounded border border-blue-500/30 text-blue-300">
                                Generate Package
                            </button>
                            <button type="button" onClick={handleSavePackage} disabled={packageLoading} className="px-2 py-1 text-[10px] rounded border border-emerald-500/30 text-emerald-300">
                                Save Edit
                            </button>
                        </div>
                    </div>

                    {hookVariants.length > 0 && (
                        <div className="bg-black/20 rounded-lg p-3 border border-white/5">
                            <div className="text-[10px] font-bold text-amber-300 mb-2 uppercase tracking-wide">Hook Variants</div>
                            <div className="space-y-2">
                                {hookVariants.map((hook) => (
                                    <button
                                        key={String(hook?.id)}
                                        type="button"
                                        onClick={() => handleSelectHookVariant(String(hook?.id || ''))}
                                        className={`w-full text-left rounded border px-2 py-1 text-xs ${
                                            selectedHookId === String(hook?.id || '')
                                                ? 'border-amber-400/60 bg-amber-500/10 text-amber-100'
                                                : 'border-white/10 text-zinc-300'
                                        }`}
                                    >
                                        <div className="line-clamp-2 break-words">{String(hook?.text || '')}</div>
                                    </button>
                                ))}
                            </div>
                        </div>
                    )}
                </div>

                {/* Error Message */}
                {editError && (
                    <div className="mb-3 p-2 bg-red-500/10 border border-red-500/20 text-red-400 text-[10px] rounded-lg flex items-center gap-2">
                        <AlertCircle size={12} className="shrink-0" />
                        {editError}
                    </div>
                )}

                {/* Actions Footer */}
                <div className="grid grid-cols-2 gap-3 mt-auto pt-4 border-t border-white/5">
                    <button
                        onClick={handleAutoEdit}
                        disabled={isEditing}
                        className="col-span-1 py-2 bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white rounded-lg text-xs font-bold shadow-lg shadow-purple-500/20 transition-all active:scale-[0.98] flex items-center justify-center gap-2 mb-1 truncate px-1"
                    >
                        {isEditing ? <Loader2 size={14} className="animate-spin" /> : <Wand2 size={14} />}
                        {isEditing ? 'Mengedit...' : 'Edit Otomatis'}
                    </button>

                    <button
                        onClick={() => setShowSubtitleModal(true)}
                        disabled={isSubtitling}
                        className="col-span-1 py-2 bg-gradient-to-r from-yellow-600 to-orange-600 hover:from-yellow-500 hover:to-orange-500 text-white rounded-lg text-xs font-bold shadow-lg shadow-orange-500/20 transition-all active:scale-[0.98] flex items-center justify-center gap-2 mb-1 truncate px-1"
                    >
                        {isSubtitling ? <Loader2 size={14} className="animate-spin" /> : <Type size={14} />}
                        {isSubtitling ? 'Menambahkan...' : 'Subtitle'}
                    </button>

                    <button
                        onClick={() => setShowHookModal(true)}
                        disabled={isHooking}
                        className="col-span-1 py-2 bg-gradient-to-r from-amber-400 to-yellow-500 hover:from-amber-300 hover:to-yellow-400 text-black rounded-lg text-xs font-bold shadow-lg shadow-yellow-500/20 transition-all active:scale-[0.98] flex items-center justify-center gap-2 mb-1 truncate px-1"
                    >
                        {isHooking ? <Loader2 size={14} className="animate-spin" /> : <Wand2 size={14} />}
                        {isHooking ? 'Menambahkan...' : 'Hook Viral'}
                    </button>

                    <button
                        onClick={() => setShowTranslateModal(true)}
                        disabled={isTranslating}
                        className="col-span-1 py-2 bg-gradient-to-r from-green-500 to-teal-600 hover:from-green-400 hover:to-teal-500 text-white rounded-lg text-xs font-bold shadow-lg shadow-green-500/20 transition-all active:scale-[0.98] flex items-center justify-center gap-2 mb-1 truncate px-1"
                    >
                        {isTranslating ? <Loader2 size={14} className="animate-spin" /> : <Languages size={14} />}
                        {isTranslating ? 'Menerjemahkan...' : 'Sulih Suara'}
                    </button>

                    <button
                        onClick={() => setShowModal(true)}
                        disabled={qaBlocked}
                        className="col-span-1 py-2 bg-primary hover:bg-blue-600 text-white rounded-lg text-xs font-bold shadow-lg shadow-primary/20 transition-all active:scale-[0.98] flex items-center justify-center gap-2 truncate px-2"
                    >
                        <Share2 size={14} className="shrink-0" /> Publikasikan
                    </button>
                    <button
                        onClick={async (e) => {
                            e.preventDefault();
                            try {
                                const response = await fetch(currentVideoUrl);
                                if (!response.ok) throw new Error('Unduh gagal');
                                const blob = await response.blob();
                                const url = window.URL.createObjectURL(blob);
                                const a = document.createElement('a');
                                a.style.display = 'none';
                                a.href = url;
                                a.download = `clip-${index + 1}.mp4`;
                                document.body.appendChild(a);
                                a.click();
                                window.URL.revokeObjectURL(url);
                                document.body.removeChild(a);
                            } catch (err) {
                                console.error('Error unduh:', err);
                                window.open(currentVideoUrl, '_blank');
                            }
                        }}
                        className="col-span-1 py-2 bg-white/5 hover:bg-white/10 text-zinc-300 hover:text-white rounded-lg text-xs font-medium transition-colors flex items-center justify-center gap-2 border border-white/5 truncate px-2"
                    >
                        <Download size={14} className="shrink-0" /> Unduh
                    </button>
                </div>
            </div>

            {/* Post Modal */}
            {showModal && (
                <div className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-[fadeIn_0.2s_ease-out]">
                    <div className="bg-[#121214] border border-white/10 p-6 rounded-2xl w-full max-w-md shadow-2xl relative max-h-[90vh] overflow-y-auto custom-scrollbar">
                        <button
                            onClick={() => setShowModal(false)}
                            className="absolute top-4 right-4 text-zinc-500 hover:text-white"
                        >
                            <X size={20} />
                        </button>

                        <h3 className="text-lg font-bold text-white mb-4">Publikasi / Jadwalkan</h3>

                        {(!uploadPostKey || !uploadUserId) && (
                            <div className="mb-4 p-3 bg-yellow-500/10 border border-yellow-500/20 text-yellow-200 text-xs rounded-lg flex items-start gap-2">
                                <AlertCircle size={14} className="mt-0.5 shrink-0" />
                                <div>Atur API Key Upload-Post dan User ID di Pengaturan terlebih dahulu.</div>
                            </div>
                        )}

                        <div className="space-y-4 mb-6">
                            {/* Title & Description */}
                            <div>
                                <label className="block text-xs font-bold text-zinc-400 mb-1">Judul Video</label>
                                <input
                                    type="text"
                                    value={postTitle}
                                    onChange={(e) => setPostTitle(e.target.value)}
                                    className="w-full bg-black/40 border border-white/10 rounded-lg p-2 text-sm text-white focus:outline-none focus:border-primary/50 placeholder-zinc-600"
                                    placeholder="Masukkan judul yang menarik..."
                                />
                            </div>

                            <div>
                                <label className="block text-xs font-bold text-zinc-400 mb-1">Caption / Deskripsi</label>
                                <textarea
                                    value={postDescription}
                                    onChange={(e) => setPostDescription(e.target.value)}
                                    rows={4}
                                    className="w-full bg-black/40 border border-white/10 rounded-lg p-2 text-sm text-white focus:outline-none focus:border-primary/50 placeholder-zinc-600 resize-none"
                                    placeholder="Tulis caption untuk postingan Anda..."
                                />
                            </div>

                            {/* Scheduling */}
                            <div className="p-3 bg-white/5 rounded-lg border border-white/5">
                                <div className="flex items-center justify-between mb-2">
                                    <div className="flex items-center gap-2 text-sm text-white font-medium">
                                        <Calendar size={16} className="text-purple-400" /> Jadwalkan Postingan
                                    </div>
                                    <label className="relative inline-flex items-center cursor-pointer">
                                        <input type="checkbox" checked={isScheduling} onChange={(e) => setIsScheduling(e.target.checked)} className="sr-only peer" />
                                        <div className="w-9 h-5 bg-zinc-700 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-purple-600"></div>
                                    </label>
                                </div>

                                {isScheduling && (
                                    <div className="mt-3 animate-[fadeIn_0.2s_ease-out]">
                                        <label className="block text-xs text-zinc-400 mb-1">Pilih Tanggal & Waktu</label>
                                        <div className="relative">
                                            <input
                                                type="datetime-local"
                                                value={scheduleDate}
                                                onChange={(e) => setScheduleDate(e.target.value)}
                                                className="w-full bg-black/40 border border-white/10 rounded-lg p-2 pl-9 text-sm text-white focus:outline-none focus:border-purple-500/50 [color-scheme:dark]"
                                            />
                                            <Clock size={14} className="absolute left-3 top-2.5 text-zinc-500" />
                                        </div>
                                    </div>
                                )}
                            </div>

                            {/* Platforms */}
                            <div>
                                <label className="block text-xs font-bold text-zinc-400 mb-2">Pilih Platform</label>
                                <div className="grid grid-cols-1 gap-2">
                                    <label className="flex items-center gap-3 p-3 bg-white/5 rounded-lg cursor-pointer hover:bg-white/10 transition-colors border border-white/5">
                                        <input type="checkbox" checked={platforms.tiktok} onChange={e => setPlatforms({ ...platforms, tiktok: e.target.checked })} className="w-4 h-4 rounded border-zinc-600 bg-black/50 text-primary focus:ring-primary" />
                                        <div className="flex items-center gap-2 text-sm text-white"><Video size={16} className="text-cyan-400" /> TikTok</div>
                                    </label>
                                    <label className="flex items-center gap-3 p-3 bg-white/5 rounded-lg cursor-pointer hover:bg-white/10 transition-colors border border-white/5">
                                        <input type="checkbox" checked={platforms.instagram} onChange={e => setPlatforms({ ...platforms, instagram: e.target.checked })} className="w-4 h-4 rounded border-zinc-600 bg-black/50 text-primary focus:ring-primary" />
                                        <div className="flex items-center gap-2 text-sm text-white"><Instagram size={16} className="text-pink-400" /> Instagram</div>
                                    </label>
                                    <label className="flex items-center gap-3 p-3 bg-white/5 rounded-lg cursor-pointer hover:bg-white/10 transition-colors border border-white/5">
                                        <input type="checkbox" checked={platforms.youtube} onChange={e => setPlatforms({ ...platforms, youtube: e.target.checked })} className="w-4 h-4 rounded border-zinc-600 bg-black/50 text-primary focus:ring-primary" />
                                        <div className="flex items-center gap-2 text-sm text-white"><Youtube size={16} className="text-red-400" /> YouTube Shorts</div>
                                    </label>
                                </div>
                            </div>
                        </div>

                        {postResult && (
                            <div className={`mb-4 p-3 rounded-lg text-xs flex items-start gap-2 ${postResult.success ? 'bg-green-500/10 text-green-400' : 'bg-red-500/10 text-red-400'}`}>
                                {postResult.success ? <CheckCircle size={14} className="mt-0.5 shrink-0" /> : <AlertCircle size={14} className="mt-0.5 shrink-0" />}
                                <div>{postResult.msg}</div>
                            </div>
                        )}

                        <button
                            onClick={handlePost}
                            disabled={posting || !uploadPostKey || !uploadUserId}
                            className="w-full py-3 bg-primary hover:bg-primary/90 disabled:opacity-50 disabled:cursor-not-allowed rounded-xl text-white font-bold transition-all flex items-center justify-center gap-2"
                        >
                            {posting ? <><Loader2 size={16} className="animate-spin" /> {isScheduling ? 'Menjadwalkan...' : 'Mempublikasikan...'}</> : <><Share2 size={16} /> {isScheduling ? 'Jadwalkan Postingan' : 'Publikasikan Sekarang'}</>}
                        </button>
                    </div>
                </div>
            )}

            <SubtitleModal
                isOpen={showSubtitleModal}
                onClose={() => setShowSubtitleModal(false)}
                onGenerate={handleSubtitle}
                isProcessing={isSubtitling}
                videoUrl={originalVideoUrl}
                jobId={jobId}
                clipIndex={index}
                existingHook={activeLayers.hook}
            />

            <HookModal
                isOpen={showHookModal}
                onClose={() => setShowHookModal(false)}
                onGenerate={handleHook}
                isProcessing={isHooking}
                videoUrl={originalVideoUrl}
                initialText={clip.viral_hook_text}
                durationInSeconds={clip.end && clip.start ? clip.end - clip.start : 30}
                existingSubtitles={activeLayers.subtitles}
            />

            <TranslateModal
                isOpen={showTranslateModal}
                onClose={() => setShowTranslateModal(false)}
                onTranslate={handleTranslate}
                isProcessing={isTranslating}
                videoUrl={currentVideoUrl}
                hasApiKey={!!elevenLabsKey}
            />

        </div>
    );
}
