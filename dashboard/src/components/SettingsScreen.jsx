import React from 'react';
import { Check, Shield } from 'lucide-react';
import KeyInput from './KeyInput';
import { encrypt } from '../hooks/useApiKeys';

export default function SettingsScreen({
  aiProvider, setAiProvider,
  apiKey, setApiKey,
  openaiKey, openaiKeyDraft, setOpenaiKeyDraft, saveOpenaiKey,
  qwenKey, qwenKeyDraft, setQwenKeyDraft, saveQwenKey,
  uploadPostKey, setUploadPostKey, fetchUserProfiles,
  elevenLabsKey, setElevenLabsKey,
  falKey, setFalKey,
}) {
  return (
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

        {!import.meta.env.VITE_ENCRYPTION_KEY && (
          <p className="text-xs text-amber-400/70 mt-2">
            Peringatan: <code>VITE_ENCRYPTION_KEY</code> belum diset. API key disimpan dengan enkripsi sesi acak — akan hilang saat halaman di-refresh.
          </p>
        )}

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
  );
}
