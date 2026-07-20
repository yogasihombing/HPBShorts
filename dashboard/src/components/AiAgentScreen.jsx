import React from 'react';
import { Bot, Smartphone, Upload, Users, CheckCircle2, Check, ExternalLink, Copy } from 'lucide-react';
import AiAgentSkillPanel from './AiAgentSkillPanel';

export default function AiAgentScreen(props) {
  return (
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

          <AiAgentSkillPanel {...props} />
        </div>

      </div>
    </div>
  );
}
