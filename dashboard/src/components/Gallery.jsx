import React, { useState, useEffect, useRef, useCallback } from 'react';
import { LayoutGrid, AlertCircle, Loader2 } from 'lucide-react';
import { getApiUrl } from '../config';
import GalleryCard from './GalleryCard';
import UGCGallery from './UGCGallery';

const CLIPS_PER_PAGE = 20;

export default function Gallery({ uploadPostKey = '', uploadUserId = '' }) {
    const [activeSubTab, setActiveSubTab] = useState('clips');
    const [clips, setClips] = useState([]);
    const [loading, setLoading] = useState(true);
    const [loadingMore, setLoadingMore] = useState(false);
    const [error, setError] = useState(null);
    const [hasMore, setHasMore] = useState(true);
    const [offset, setOffset] = useState(0);
    const [selectedClipKeys, setSelectedClipKeys] = useState({});
    const [batchLoading, setBatchLoading] = useState(false);
    const [batchMessage, setBatchMessage] = useState('');

    const loaderRef = useRef(null);

    const fetchClips = useCallback(async (currentOffset = 0, append = false) => {
        try {
            if (currentOffset === 0) setLoading(true);
            else setLoadingMore(true);

            const res = await fetch(
                getApiUrl(`/api/gallery/clips?limit=${CLIPS_PER_PAGE}&offset=${currentOffset}`)
            );
            if (!res.ok) throw new Error('Gagal memuat klip');
            const data = await res.json();

            const newClips = data.clips || [];

            if (append) {
                setClips(prev => [...prev, ...newClips]);
            } else {
                setClips(newClips);
            }

            setHasMore(data.has_more ?? newClips.length === CLIPS_PER_PAGE);
            setOffset(currentOffset + newClips.length);
        } catch (err) {
            setError(err.message);
        } finally {
            setLoading(false);
            setLoadingMore(false);
        }
    }, []);

    // Initial load
    useEffect(() => {
        fetchClips(0, false);
    }, [fetchClips]);

    // Infinite scroll observer
    useEffect(() => {
        if (!hasMore || loadingMore || loading) return;

        const observer = new IntersectionObserver(
            (entries) => {
                if (entries[0].isIntersecting && hasMore && !loadingMore) {
                    fetchClips(offset, true);
                }
            },
            { rootMargin: '200px', threshold: 0.1 }
        );

        if (loaderRef.current) {
            observer.observe(loaderRef.current);
        }

        return () => {
            if (loaderRef.current) {
                observer.unobserve(loaderRef.current);
            }
        };
    }, [hasMore, loadingMore, loading, offset, fetchClips]);

    if (loading) {
        return (
            <div className="h-full flex flex-col items-center justify-center text-zinc-500 animate-[fadeIn_0.5s_ease-out]">
                <Loader2 size={32} className="animate-spin mb-4 text-primary" />
                <p>Memuat riwayat viral Anda...</p>
            </div>
        );
    }

    if (error) {
        return (
            <div className="h-full flex flex-col items-center justify-center text-red-400 p-6">
                <AlertCircle size={32} className="mb-4" />
                <p>Gagal memuat galeri: {error}</p>
                <button
                    onClick={() => {
                        setError(null);
                        setOffset(0);
                        fetchClips(0, false);
                    }}
                    className="mt-4 px-4 py-2 bg-white/5 hover:bg-white/10 rounded-lg text-sm text-white transition-colors"
                >
                    Coba Lagi
                </button>
            </div>
        );
    }

    const selectedEntries = Object.entries(selectedClipKeys)
        .filter(([, selected]) => selected)
        .map(([key]) => key);

    const groupedByJob = selectedEntries.reduce((acc, entry) => {
        const [jobId, clipNumber] = entry.split(':');
        if (!acc[jobId]) acc[jobId] = [];
        acc[jobId].push(`clip_${clipNumber}`);
        return acc;
    }, {});

    const toggleSelect = (clip) => {
        const key = `${clip.job_id}:${clip.index + 1}`;
        setSelectedClipKeys((prev) => ({ ...prev, [key]: !prev[key] }));
    };

    const runBatchAction = async (action) => {
        if (selectedEntries.length === 0) return;
        setBatchLoading(true);
        setBatchMessage('');
        let totalSuccess = 0;
        let totalFailed = 0;
        let totalSkipped = 0;
        try {
            const calls = Object.entries(groupedByJob).map(async ([jobId, clipIds]) => {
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
                const json = await res.json().catch(() => ({}));
                if (!res.ok) throw new Error(json?.detail || 'Batch action gagal');
                totalSuccess += Number(json?.summary?.success || 0);
                totalFailed += Number(json?.summary?.failed || 0);
                totalSkipped += Number(json?.summary?.skipped || 0);
            });
            await Promise.all(calls);
            setBatchMessage(`Sukses ${totalSuccess} • Gagal ${totalFailed} • Skip ${totalSkipped}`);
            setSelectedClipKeys({});
            await fetchClips(0, false);
        } catch (err) {
            setBatchMessage(`Gagal: ${err.message}`);
        } finally {
            setBatchLoading(false);
        }
    };

    if (activeSubTab === 'ugc') {
        return (
            <div className="h-full overflow-y-auto p-6 md:p-8 animate-[fadeIn_0.3s_ease-out]">
                <div className="flex items-center gap-2 mb-8">
                    <button
                        onClick={() => setActiveSubTab('clips')}
                        className="px-4 py-1.5 rounded-lg text-sm font-medium text-zinc-400 hover:text-white hover:bg-white/5 transition-colors"
                    >
                        Klip
                    </button>
                    <button
                        onClick={() => setActiveSubTab('ugc')}
                        className="px-4 py-1.5 rounded-lg text-sm font-medium bg-violet-500/10 text-violet-400 border border-violet-500/20 transition-colors"
                    >
                        UGC
                    </button>
                </div>
                <UGCGallery />
            </div>
        );
    }

    return (
        <div className="h-full overflow-y-auto p-6 md:p-8 animate-[fadeIn_0.3s_ease-out]">
            <div className="flex items-center justify-between mb-8">
                <div className="flex items-center gap-4">
                    <h1 className="text-2xl font-bold flex items-center gap-3">
                        <LayoutGrid className="text-primary" /> Galeri Klip
                    </h1>
                    <div className="flex items-center gap-1 bg-white/5 rounded-lg p-1 border border-white/10">
                        <button
                            onClick={() => setActiveSubTab('clips')}
                            className="px-3 py-1 rounded-md text-sm font-medium bg-primary/10 text-primary transition-colors"
                        >
                            Klip
                        </button>
                        <button
                            onClick={() => setActiveSubTab('ugc')}
                            className="px-3 py-1 rounded-md text-sm font-medium text-zinc-400 hover:text-white hover:bg-white/5 transition-colors"
                        >
                            UGC
                        </button>
                    </div>
                </div>
                <span className="text-xs bg-white/10 text-white px-3 py-1 rounded-full border border-white/5">
                    {clips.length} {clips.length === 1 ? 'Klip' : 'Klip'}{hasMore ? '+' : ''}
                </span>
            </div>
            {selectedEntries.length > 0 && (
                <div className="mb-6 rounded-xl border border-white/10 bg-white/5 p-3 flex flex-wrap items-center gap-2">
                    <span className="text-xs text-zinc-300">{selectedEntries.length} clip terpilih</span>
                    <button onClick={() => runBatchAction('approve')} disabled={batchLoading} className="px-2.5 py-1 text-xs rounded bg-emerald-500/20 text-emerald-200 border border-emerald-500/40">Approve selected</button>
                    <button onClick={() => runBatchAction('subtitle')} disabled={batchLoading} className="px-2.5 py-1 text-xs rounded bg-yellow-500/20 text-yellow-200 border border-yellow-500/40">Apply subtitle</button>
                    <button onClick={() => runBatchAction('hook')} disabled={batchLoading} className="px-2.5 py-1 text-xs rounded bg-orange-500/20 text-orange-200 border border-orange-500/40">Apply hook</button>
                    <button onClick={() => runBatchAction('publish')} disabled={batchLoading || !uploadPostKey || !uploadUserId} className="px-2.5 py-1 text-xs rounded bg-blue-500/20 text-blue-200 border border-blue-500/40">Publish selected</button>
                    <button onClick={() => runBatchAction('schedule')} disabled={batchLoading || !uploadPostKey || !uploadUserId} className="px-2.5 py-1 text-xs rounded bg-purple-500/20 text-purple-200 border border-purple-500/40">Schedule selected</button>
                    {batchLoading && <Loader2 size={14} className="animate-spin text-zinc-400" />}
                    {batchMessage && <span className="text-xs text-zinc-400">{batchMessage}</span>}
                </div>
            )}

            {clips.length === 0 ? (
                <div className="text-center py-20 text-zinc-500">
                    <p className="text-lg mb-2">Belum ada klip.</p>
                    <p className="text-sm">Proses beberapa video untuk mengisi galeri Anda.</p>
                </div>
            ) : (
                <>
                    <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4 gap-6 pb-10">
                        {clips.map((clip, i) => (
                            <GalleryCard
                                key={`${clip.job_id}-${clip.index}`}
                                clip={clip}
                                selected={!!selectedClipKeys[`${clip.job_id}:${clip.index + 1}`]}
                                onToggleSelect={toggleSelect}
                            />
                        ))}
                    </div>

                    {/* Infinite scroll loader trigger */}
                    {hasMore && (
                        <div
                            ref={loaderRef}
                            className="flex justify-center py-8"
                        >
                            {loadingMore && (
                                <div className="flex items-center gap-2 text-zinc-500">
                                    <Loader2 size={20} className="animate-spin" />
                                    <span className="text-sm">Memuat klip lainnya...</span>
                                </div>
                            )}
                        </div>
                    )}
                </>
            )}
        </div>
    );
}
