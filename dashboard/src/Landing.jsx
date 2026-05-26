import React from 'react';
import { Sparkles, Zap, Globe, FileVideo, Subtitles, Youtube, Instagram, Shield, Github, ArrowRight, Play, Check, ChevronDown, Monitor, Cpu, Languages, Type, Upload, Scissors } from 'lucide-react';

const TikTokIcon = ({ size = 16, className = "" }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" className={className}>
    <path d="M19.589 6.686a4.793 4.793 0 0 1-3.77-4.245V2h-3.445v13.672a2.896 2.896 0 0 1-5.201 1.743l-.002-.001.002.001a2.895 2.895 0 0 1 3.183-4.51v-3.5a6.329 6.329 0 0 0-5.394 10.692 6.33 6.33 0 0 0 10.857-4.424V8.687a8.182 8.182 0 0 0 4.773 1.526V6.79a4.831 4.831 0 0 1-1.003-.104z" />
  </svg>
);

const FeatureCard = ({ icon: Icon, title, description }) => (
  <div className="group bg-surface/50 backdrop-blur-xl border border-white/10 rounded-2xl p-6 hover:border-primary/30 transition-all duration-300 hover:shadow-lg hover:shadow-primary/5">
    <div className="w-12 h-12 rounded-xl bg-primary/10 flex items-center justify-center mb-4 group-hover:bg-primary/20 transition-colors">
      <Icon size={24} className="text-primary" />
    </div>
    <h3 className="text-lg font-semibold text-white mb-2">{title}</h3>
    <p className="text-zinc-400 text-sm leading-relaxed">{description}</p>
  </div>
);

const StepCard = ({ number, title, description }) => (
  <div className="flex gap-4">
    <div className="flex-shrink-0 w-10 h-10 rounded-full bg-primary/20 border border-primary/30 flex items-center justify-center text-primary font-bold text-sm">
      {number}
    </div>
    <div>
      <h3 className="text-white font-semibold mb-1">{title}</h3>
      <p className="text-zinc-400 text-sm leading-relaxed">{description}</p>
    </div>
  </div>
);

const PerbandinganRow = ({ feature, openshorts, opusclip, kapwing }) => (
  <tr className="border-b border-white/5">
    <td className="py-3 px-4 text-sm text-zinc-300">{feature}</td>
    <td className="py-3 px-4 text-center">{openshorts}</td>
    <td className="py-3 px-4 text-center">{opusclip}</td>
    <td className="py-3 px-4 text-center">{kapwing}</td>
  </tr>
);

const FAQItem = ({ question, answer, isOpen, onClick }) => (
  <div className="border border-white/10 rounded-xl overflow-hidden">
    <button
      onClick={onClick}
      className="w-full flex items-center justify-between px-6 py-4 text-left hover:bg-white/5 transition-colors"
    >
      <span className="text-white font-medium pr-4">{question}</span>
      <ChevronDown size={18} className={`text-zinc-400 flex-shrink-0 transition-transform ${isOpen ? 'rotate-180' : ''}`} />
    </button>
    {isOpen && (
      <div className="px-6 pb-5">
        <p className="faq-answer text-zinc-400 text-sm leading-relaxed">{answer}</p>
      </div>
    )}
  </div>
);

export default function Landing({ onLaunchApp }) {
  const [openFaq, setOpenFaq] = React.useState(null);

  const features = [
    {
      icon: Sparkles,
      title: "Deteksi Momen Viral dengan AI",
      description: "Google Gemini 3.0 Flash menganalisis transkrip video dan batas adegan untuk mendeteksi 3-15 momen paling menarik. Setiap klip diberi skor potensi viral berdasarkan dampak emosi, kekuatan hook, dan peluang dibagikan."
    },
    {
      icon: Scissors,
      title: "Smart Cropping Vertikal 9:16",
      description: "Reframing AI dua mode: mode TRACK mengikuti subjek dengan deteksi wajah MediaPipe + fallback YOLOv8. Mode GENERAL membuat latar blur untuk shot grup dan lanskap."
    },
    {
      icon: Subtitles,
      title: "Buat Subtitle Otomatis",
      description: "Didukung faster-whisper dengan timestamp per kata. Subtitle dibuat otomatis, diberi gaya, dan langsung ditanam ke klip Anda."
    },
    {
      icon: Languages,
      title: "AI Voice Dubbing 30+ Bahasa",
      description: "Integrasi AI ElevenLabs menerjemahkan dan menyulih audio video sambil menjaga karakter suara pembicara asli."
    },
    {
      icon: Type,
      title: "Overlay Teks Hook",
      description: "Tambahkan overlay teks menarik dengan font bergaya. Judul hook dari AI membantu menangkap perhatian di 3 detik pertama."
    },
    {
      icon: Zap,
      title: "AI Video Effects",
      description: "Google Gemini menghasilkan filter FFmpeg dinamis untuk efek video profesional seperti color grading, transisi, dan peningkatan visual otomatis."
    },
    {
      icon: Upload,
      title: "Unggah Video Lokal",
      description: "Unggah video long-form Anda—podcast, webinar, livestream, vlog—dengan resolusi dan kualitas audio asli. Proses hanya konten yang Anda miliki haknya."
    },
    {
      icon: Shield,
      title: "100% Self-Hosted & Privat",
      description: "Deploy dengan Docker di mesin Anda sendiri. Video tidak keluar dari infrastruktur Anda. API key dienkripsi di sisi klien dan tidak disimpan di server."
    },
    {
      icon: Monitor,
      title: "YouTube Studio AI Gratis",
      description: "Generator thumbnail YouTube AI gratis, saran judul AI (10 opsi viral dengan chat refinement), dan deskripsi otomatis dengan timestamp chapter. Unggah foto wajah untuk thumbnail personal dan publikasikan langsung ke YouTube."
    },
    {
      icon: Globe,
      title: "Publikasi Langsung ke Media Sosial",
      description: "Posting langsung ke TikTok, Instagram Reels, dan YouTube Shorts dari dashboard. Unggah async dengan pelacakan progres dan backup cloud S3."
    },
    {
      icon: Sparkles,
      title: "Generator Video AI UGC",
      description: "Buat video pemasaran dengan aktor AI untuk produk atau bisnis apa pun. Tempel URL atau jelaskan produk Anda—AI menulis skrip, membuat avatar realistis dengan lip-sync, menambah b-roll, subtitle, dan overlay hook. Mulai $0.65/video."
    },
    {
      icon: FileVideo,
      title: "Aktor AI & Lip-Sync",
      description: "Pilih dari galeri aktor AI atau unggah foto sendiri. Pipeline akan membuat video talking head dengan gerak natural dan voice-over lip-sync dalam Bahasa Inggris atau Spanyol. Dua mode: Low Cost ($0.65) dan Premium ($2.00)."
    }
  ];

  const steps = [
    { title: "Unggah Video Long-Form", description: "Taruh file video yang Anda miliki—podcast, webinar, livestream, wawancara. Hits Pemuda Batak mendukung format dan resolusi umum." },
    { title: "AI Mendeteksi Momen Viral Terbaik", description: "Google Gemini 3.0 Flash mentranskrip, menganalisis batas adegan, dan mengidentifikasi 3-15 klip berpotensi tinggi berdurasi 15-60 detik." },
    { title: "Smart Cropping ke Vertikal 9:16", description: "AI melakukan reframing tiap klip ke format vertikal dengan face tracking. Subjek tetap di tengah dengan gerak kamera stabil tanpa atur manual." },
    { title: "Tambahkan Subtitle, Hook & Efek", description: "Buat subtitle bergaya secara otomatis, tambahkan overlay teks hook, dan terapkan efek video AI. Opsional dubbing ke 30+ bahasa." },
    { title: "Unduh atau Posting ke Media Sosial", description: "Ekspor klip siap viral Anda atau posting langsung ke TikTok, Instagram Reels, dan YouTube Shorts dari dashboard." }
  ];

  const faqs = [
    {
      question: "Apa itu Hits Pemuda Batak dan bagaimana cara kerjanya?",
      answer: "Hits Pemuda Batak is a free, open source AI clip generator that transforms your long-form videos — podcasts, webinars, livestreams, vlogs, interviews — into viral-ready short clips in 9:16 vertical format. It uses a multi-step AI pipeline: faster-whisper for transcription with word-level timestamps, PySceneDetect for scene boundary detection, and Google Gemini 3.0 Flash AI for identifying the most engaging viral moments. According to HubSpot's 2025 State of Marketing report, short-form video delivers the highest ROI of any content format, and repurposing long-form content into shorts increases total reach by up to 300%."
    },
    {
      question: "Apakah Hits Pemuda Batak benar-benar gratis? Apa syaratnya?",
      answer: "Hits Pemuda Batak 100% gratis dan open source. Anda bisa self-host dengan Docker di mesin atau server sendiri. Hits Pemuda Batak memakai API eksternal dengan paket gratis: Gemini (wajib) untuk analisis AI, ElevenLabs (opsional) untuk dubbing 30+ bahasa, dan Upload-Post (opsional) untuk publikasi media sosial."
    },
    {
      question: "Apa bedanya Hits Pemuda Batak dengan Opus Clip?",
      answer: "Hits Pemuda Batak adalah alternatif gratis dan self-hosted untuk Opus Clip. Keduanya menawarkan deteksi momen viral AI dan smart vertical cropping. Bedanya: Hits Pemuda Batak sepenuhnya gratis, berjalan di infrastruktur Anda sendiri (privasi penuh), dan menambahkan dubbing AI 30+ bahasa, efek video AI, serta overlay hook."
    },
    {
      question: "Bagaimana mengubah video long-form jadi klip TikTok atau Reels?",
      answer: "Unggah video long-form ke Hits Pemuda Batak, masukkan API key Gemini, lalu klik Process. AI akan mentranskrip, mendeteksi momen viral terbaik, dan memotong ke format vertikal 9:16 dengan face tracking MediaPipe."
    },
    {
      question: "AI apa yang dipakai Hits Pemuda Batak untuk deteksi momen viral?",
      answer: "Hits Pemuda Batak memakai Google Gemini 3.0 Flash untuk deteksi momen viral dan pembuatan judul. AI menerima transkrip lengkap dengan timestamp serta data batas adegan, lalu menganalisis pola engagement untuk memilih 3-15 momen paling layak dibagikan."
    },
    {
      question: "Bisakah Hits Pemuda Batak menerjemahkan dan menyulih video ke bahasa lain?",
      answer: "Ya. Hits Pemuda Batak terintegrasi dengan dubbing AI ElevenLabs untuk menerjemahkan audio video ke 30+ bahasa sambil mempertahankan karakter suara pembicara asli. Setelah dubbing, sistem otomatis mentranskrip ulang dan membuat subtitle pada bahasa target."
    },
    {
      question: "Bagaimana cara kerja smart vertical cropping?",
      answer: "Hits Pemuda Batak punya dua mode crop cerdas untuk mengubah video horizontal 16:9 jadi vertikal 9:16. Mode TRACK mengikuti satu subjek dengan deteksi wajah MediaPipe (fallback YOLOv8), sedangkan mode GENERAL menangani shot grup dan lanskap dengan latar blur."
    },
    {
      question: "Bisakah Hits Pemuda Batak membuat thumbnail dan judul YouTube gratis?",
      answer: "Bisa. Hits Pemuda Batak menyediakan generator thumbnail, judul, dan deskripsi YouTube berbasis AI secara gratis dengan Google Gemini 3.0 Flash. Anda bisa unggah video, pilih saran judul viral, dan menghasilkan beberapa desain thumbnail AI."
    },
    {
      question: "Apa syarat sistem untuk menjalankan Hits Pemuda Batak?",
      answer: "Hits Pemuda Batak bisa jalan di sistem apa pun yang terpasang Docker. Rekomendasi minimal 8GB RAM dan CPU multi-core modern. Akselerasi GPU (NVIDIA CUDA) opsional, tapi mempercepat proses video secara signifikan."
    },
    {
      question: "Apakah ada generator klip open source gratis?",
      answer: "Ya — Hits Pemuda Batak adalah generator klip open source 100% gratis. Berbeda dari tools berbayar, Anda bisa membuat klip tanpa watermark, tanpa batas pemakaian, dan tanpa biaya langganan."
    },
    {
      question: "Apa itu Generator Video AI UGC?",
      answer: "Hits Pemuda Batak memiliki pembuat video AI UGC (User Generated Content) untuk membuat video pemasaran dengan aktor AI untuk berbagai bisnis. Anda cukup jelaskan produk atau tempel URL, lalu AI menulis skrip, membuat aktor, menambahkan voice-over lip-sync, b-roll, subtitle, dan hook overlay."
    },
    {
      question: "Berapa biaya membuat video AI UGC?",
      answer: "Hits Pemuda Batak gratis, tetapi fitur AI Shorts memakai API eksternal (fal.ai untuk video, ElevenLabs untuk voice-over) yang berbiaya per pakai. Mode Low Cost sekitar $0.65/video, sedangkan mode Premium sekitar $2.00/video."
    },
    {
      question: "Apakah Generator Video AI UGC bisa dipakai untuk semua jenis bisnis?",
      answer: "Bisa. AI Shorts dapat dipakai untuk produk, layanan, atau bisnis apa pun—bukan hanya SaaS. Cukup jelaskan bisnis Anda atau tempel URL website, lalu AI akan membuat skrip pemasaran yang relevan."
    }
  ];

  const checkIcon = <Check size={16} className="text-green-400 mx-auto" />;
  const xIcon = <span className="text-zinc-500 text-sm">Berbayar</span>;

  return (
    <div className="min-h-screen bg-background text-white">
      {/* Navigation */}
      <nav className="fixed top-0 w-full z-50 bg-background/80 backdrop-blur-xl border-b border-white/5">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <img src="/logo-hpb.png" alt="Hits Pemuda Batak logo" className="w-8 h-8" />
            <span className="text-lg font-bold">Hits Pemuda Batak</span>
          </div>
          <div className="hidden md:flex items-center gap-8 text-sm text-zinc-400">
            <a href="#features" className="hover:text-white transition-colors">Fitur</a>
            <a href="#how-it-works" className="hover:text-white transition-colors">Cara Kerja</a>
            <a href="#comparison" className="hover:text-white transition-colors">Perbandingan</a>
            <a href="#faq" className="hover:text-white transition-colors">FAQ</a>
          </div>
          <div className="flex items-center gap-3">
            <a
              href="https://github.com/mutonby/openshorts"
              target="_blank"
              rel="noopener noreferrer"
              className="hidden sm:flex items-center gap-2 text-sm text-zinc-400 hover:text-white transition-colors"
            >
              <Github size={18} />
              <span>GitHub</span>
            </a>
            <button
              onClick={onLaunchApp}
              className="bg-primary hover:bg-blue-600 text-white px-5 py-2 rounded-xl text-sm font-medium transition-all active:scale-[0.98] shadow-lg shadow-primary/20"
            >
              Buka Aplikasi
            </button>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="pt-32 pb-20 px-6">
        <div className="max-w-5xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 bg-primary/10 border border-primary/20 rounded-full px-4 py-1.5 text-sm text-primary mb-8">
            <Sparkles size={14} />
            <span>Generator Klip AI + Pembuat Video UGC Gratis & Open Source</span>
          </div>

          <h1 className="text-4xl md:text-6xl lg:text-7xl font-bold leading-tight mb-6 tracking-tight">
            Gratis Open Source
            <span className="bg-gradient-to-r from-primary via-purple-400 to-pink-500 bg-clip-text text-transparent"> Generator Klip </span>
            & Pembuat Video AI UGC
          </h1>

          <p className="hero-description text-lg md:text-xl text-zinc-400 max-w-3xl mx-auto mb-10 leading-relaxed">
            Tiga alat dalam satu platform. <strong className="text-white">Generator Klip:</strong> ubah video long-form menjadi shorts viral dengan deteksi momen AI, crop cerdas 9:16, dan subtitle otomatis. <strong className="text-white">AI Shorts:</strong> buat video pemasaran UGC dengan aktor AI dan lip-sync untuk bisnis apa pun. <strong className="text-white">YouTube Studio:</strong> generator thumbnail AI gratis, 10 saran judul viral dengan chat refinement, dan deskripsi otomatis dengan chapter. Self-hosted, open source, tanpa batas.
          </p>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-4 mb-12">
            <button
              onClick={onLaunchApp}
              className="flex items-center gap-2 bg-primary hover:bg-blue-600 text-white px-8 py-3.5 rounded-xl font-medium transition-all active:scale-[0.98] shadow-lg shadow-primary/20 text-lg"
            >
              Mulai Gratis
              <ArrowRight size={20} />
            </button>
            <a
              href="https://github.com/mutonby/openshorts"
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-2 bg-white/5 border border-white/10 text-white px-8 py-3.5 rounded-xl font-medium transition-all hover:bg-white/10 text-lg"
            >
              <Github size={20} />
              Lihat di GitHub
            </a>
          </div>

          {/* Platform Icons */}
          <div className="flex items-center justify-center gap-6 text-zinc-500">
            <span className="text-sm">Ekspor ke:</span>
            <div className="flex items-center gap-4">
              <div className="flex items-center gap-1.5 text-zinc-400">
                <TikTokIcon size={18} />
                <span className="text-sm">TikTok</span>
              </div>
              <div className="flex items-center gap-1.5 text-zinc-400">
                <Instagram size={18} />
                <span className="text-sm">Reels</span>
              </div>
              <div className="flex items-center gap-1.5 text-zinc-400">
                <Youtube size={18} />
                <span className="text-sm">Shorts</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Stats Bar */}
      <section className="border-y border-white/5 bg-surface/30">
        <div className="max-w-5xl mx-auto px-6 py-10 grid grid-cols-2 md:grid-cols-4 gap-8 text-center">
          <div>
            <div className="text-3xl font-bold text-white">100%</div>
            <div className="text-sm text-zinc-400 mt-1">Gratis & Open Source</div>
          </div>
          <div>
            <div className="text-3xl font-bold text-white">3</div>
            <div className="text-sm text-zinc-400 mt-1">Alat dalam Satu</div>
          </div>
          <div>
            <div className="text-3xl font-bold text-white">30+</div>
            <div className="text-sm text-zinc-400 mt-1">Bahasa Sulih Suara</div>
          </div>
          <div>
            <div className="text-3xl font-bold text-white">$0</div>
            <div className="text-sm text-zinc-400 mt-1">Tanpa Watermark</div>
          </div>
        </div>
      </section>

      {/* 3 Tools in 1 Section */}
      <section className="py-20 px-6">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-3xl md:text-4xl font-bold mb-4">3 Alat Gratis dalam 1 Platform</h2>
            <p className="text-zinc-400 max-w-2xl mx-auto">Semua yang Anda butuhkan untuk membuat, mengoptimalkan, dan mempublikasikan konten video short-form — semuanya gratis dan open source.</p>
          </div>
          <div className="grid md:grid-cols-3 gap-6">
            <div className="bg-surface/50 border border-primary/20 rounded-2xl p-8 relative overflow-hidden">
              <div className="absolute top-0 right-0 w-32 h-32 bg-primary/5 rounded-full -translate-y-1/2 translate-x-1/2" />
              <Scissors size={28} className="text-primary mb-4" />
              <h3 className="text-xl font-bold text-white mb-2">Generator Klip</h3>
              <p className="text-zinc-400 text-sm leading-relaxed mb-4">Ubah video long-form menjadi shorts 9:16 siap viral. AI mendeteksi momen terbaik, crop vertikal dengan face tracking, dan menambahkan subtitle otomatis.</p>
              <ul className="space-y-1.5">
                {['Deteksi momen viral AI', 'Crop cerdas dengan face-tracking', 'Subtitle otomatis + overlay hook', 'Sulih suara AI 30+ bahasa'].map((f, i) => (
                  <li key={i} className="flex items-center gap-2 text-xs text-zinc-400"><Check size={12} className="text-green-400 shrink-0" />{f}</li>
                ))}
              </ul>
            </div>
            <div className="bg-surface/50 border border-violet-500/20 rounded-2xl p-8 relative overflow-hidden">
              <div className="absolute top-0 right-0 w-32 h-32 bg-violet-500/5 rounded-full -translate-y-1/2 translate-x-1/2" />
              <Sparkles size={28} className="text-violet-400 mb-4" />
              <h3 className="text-xl font-bold text-white mb-2">AI Shorts</h3>
              <p className="text-zinc-400 text-sm leading-relaxed mb-4">Buat video pemasaran UGC dengan aktor AI untuk produk atau bisnis apa pun. Tanpa kamera, tanpa studio. Cukup jelaskan produk Anda dan dapatkan video siap viral.</p>
              <ul className="space-y-1.5">
                {['Generasi aktor AI + lip-sync', 'Penulisan skrip dari URL atau deskripsi', 'B-roll + subtitle gaya TikTok', 'Mulai $0.65 per video'].map((f, i) => (
                  <li key={i} className="flex items-center gap-2 text-xs text-zinc-400"><Check size={12} className="text-green-400 shrink-0" />{f}</li>
                ))}
              </ul>
            </div>
            <div className="bg-surface/50 border border-pink-500/20 rounded-2xl p-8 relative overflow-hidden">
              <div className="absolute top-0 right-0 w-32 h-32 bg-pink-500/5 rounded-full -translate-y-1/2 translate-x-1/2" />
              <Monitor size={28} className="text-pink-400 mb-4" />
              <h3 className="text-xl font-bold text-white mb-2">YouTube Studio</h3>
              <p className="text-zinc-400 text-sm leading-relaxed mb-4">Toolkit AI YouTube gratis lengkap. Buat thumbnail dengan wajah Anda, dapatkan 10 saran judul viral dengan chat refinement, dan hasilkan deskripsi otomatis dengan timestamp.</p>
              <ul className="space-y-1.5">
                {['Generator thumbnail AI (dengan unggah wajah)', '10 saran judul viral + chat', 'Deskripsi otomatis dengan chapter', 'Publikasi langsung ke YouTube'].map((f, i) => (
                  <li key={i} className="flex items-center gap-2 text-xs text-zinc-400"><Check size={12} className="text-green-400 shrink-0" />{f}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* Fitur Section */}
      <section id="features" className="py-20 px-6">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-3xl md:text-4xl font-bold mb-4">Generator Klip AI Gratis + Pembuat Video UGC</h2>
            <p className="text-zinc-400 max-w-2xl mx-auto">Tiga alat dalam satu: potong video panjang jadi shorts viral, buat video pemasaran UGC dengan aktor AI, dan YouTube Studio lengkap untuk thumbnail, judul, dan deskripsi.</p>
          </div>
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
            {features.map((feature, i) => (
              <FeatureCard key={i} {...feature} />
            ))}
          </div>
        </div>
      </section>

      {/* API Keys Section */}
      <section className="py-20 px-6 bg-surface/20">
        <div className="max-w-5xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-3xl md:text-4xl font-bold mb-4">Semua API Punya Paket Gratis</h2>
            <p className="text-zinc-400 max-w-2xl mx-auto">Hits Pemuda Batak memakai beberapa API eksternal — semuanya punya paket gratis yang cukup besar. Hanya Gemini yang wajib. API key Anda dienkripsi di sisi klien dan tidak pernah disimpan di server.</p>
          </div>
          <div className="grid md:grid-cols-3 gap-5">
            <div className="bg-surface/50 border border-white/10 rounded-2xl p-6 relative">
              <div className="absolute top-4 right-4 bg-primary/20 text-primary text-[10px] font-bold px-2 py-0.5 rounded-full border border-primary/30">WAJIB</div>
              <div className="w-12 h-12 rounded-xl bg-blue-500/10 flex items-center justify-center mb-4">
                <Cpu size={24} className="text-blue-400" />
              </div>
              <h3 className="text-lg font-semibold text-white mb-1">Google Gemini API</h3>
              <span className="inline-block text-xs text-green-400 bg-green-500/10 border border-green-500/20 px-2 py-0.5 rounded-full mb-3">Paket gratis: 1.500 request/hari</span>
              <p className="text-zinc-400 text-sm leading-relaxed">Menjalankan semua fitur AI: deteksi momen viral, pembuatan judul, efek video, pembuatan thumbnail YouTube, dan penulisan deskripsi. Ini mesin utama Hits Pemuda Batak.</p>
            </div>
            <div className="bg-surface/50 border border-white/10 rounded-2xl p-6 relative">
              <div className="absolute top-4 right-4 bg-zinc-700/50 text-zinc-400 text-[10px] font-bold px-2 py-0.5 rounded-full border border-zinc-600/30">OPSIONAL</div>
              <div className="w-12 h-12 rounded-xl bg-purple-500/10 flex items-center justify-center mb-4">
                <Languages size={24} className="text-purple-400" />
              </div>
              <h3 className="text-lg font-semibold text-white mb-1">ElevenLabs API</h3>
              <span className="inline-block text-xs text-green-400 bg-green-500/10 border border-green-500/20 px-2 py-0.5 rounded-full mb-3">Paket gratis tersedia</span>
              <p className="text-zinc-400 text-sm leading-relaxed">Mengaktifkan sulih suara AI dan terjemahan dalam 30+ bahasa. Menjaga karakter suara pembicara asli saat menerjemahkan audio. Klip hasil dubbing otomatis diberi subtitle.</p>
            </div>
            <div className="bg-surface/50 border border-white/10 rounded-2xl p-6 relative">
              <div className="absolute top-4 right-4 bg-zinc-700/50 text-zinc-400 text-[10px] font-bold px-2 py-0.5 rounded-full border border-zinc-600/30">OPSIONAL</div>
              <div className="w-12 h-12 rounded-xl bg-pink-500/10 flex items-center justify-center mb-4">
                <Globe size={24} className="text-pink-400" />
              </div>
              <h3 className="text-lg font-semibold text-white mb-1">Upload-Post API</h3>
              <span className="inline-block text-xs text-green-400 bg-green-500/10 border border-green-500/20 px-2 py-0.5 rounded-full mb-3">Paket gratis tersedia</span>
              <p className="text-zinc-400 text-sm leading-relaxed">Mengaktifkan publikasi langsung ke YouTube, TikTok, dan Instagram Reels dari dashboard. <a href="https://www.upload-post.com" target="_blank" rel="noopener noreferrer" className="text-pink-400 hover:text-pink-300 underline">API media sosial</a> ini memungkinkan Anda memposting klip dan thumbnail tanpa keluar dari Hits Pemuda Batak.</p>
            </div>
          </div>
          <div className="grid md:grid-cols-2 gap-5 mt-5">
            <div className="bg-surface/50 border border-white/10 rounded-2xl p-6 relative">
              <div className="absolute top-4 right-4 bg-violet-700/50 text-violet-300 text-[10px] font-bold px-2 py-0.5 rounded-full border border-violet-500/30">AI SHORTS</div>
              <div className="w-12 h-12 rounded-xl bg-violet-500/10 flex items-center justify-center mb-4">
                <Zap size={24} className="text-violet-400" />
              </div>
              <h3 className="text-lg font-semibold text-white mb-1">fal.ai API</h3>
              <span className="inline-block text-xs text-green-400 bg-green-500/10 border border-green-500/20 px-2 py-0.5 rounded-full mb-3">Bayar per pakai mulai $0.04</span>
              <p className="text-zinc-400 text-sm leading-relaxed">Menjalankan AI Shorts: membuat gambar aktor AI (Flux), video talking head (Hailuo/Kling), dan lip-sync (VEED). Dibutuhkan hanya untuk generator video AI UGC.</p>
            </div>
            <div className="bg-surface/50 border border-white/10 rounded-2xl p-6 relative">
              <div className="absolute top-4 right-4 bg-violet-700/50 text-violet-300 text-[10px] font-bold px-2 py-0.5 rounded-full border border-violet-500/30">AI SHORTS</div>
              <div className="w-12 h-12 rounded-xl bg-violet-500/10 flex items-center justify-center mb-4">
                <Languages size={24} className="text-violet-400" />
              </div>
              <h3 className="text-lg font-semibold text-white mb-1">ElevenLabs TTS</h3>
              <span className="inline-block text-xs text-green-400 bg-green-500/10 border border-green-500/20 px-2 py-0.5 rounded-full mb-3">Paket gratis tersedia</span>
              <p className="text-zinc-400 text-sm leading-relaxed">Membuat voice-over natural untuk AI Shorts dari skrip. Tersedia banyak opsi suara pria dan wanita dalam Bahasa Inggris dan Spanyol.</p>
            </div>
          </div>
        </div>
      </section>

      {/* Cara Kerja Section */}
      <section id="how-it-works" className="py-20 px-6">
        <div className="max-w-4xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-3xl md:text-4xl font-bold mb-4">Cara Kerja</h2>
            <p className="text-zinc-400 max-w-2xl mx-auto">Dari video long-form menjadi klip siap viral dalam 5 langkah otomatis. Seluruh pipeline berjalan di mesin Anda dengan AI mengerjakan bagian berat.</p>
          </div>
          <div className="space-y-8">
            {steps.map((step, i) => (
              <StepCard key={i} number={i + 1} {...step} />
            ))}
          </div>
        </div>
      </section>

      {/* Tech Stack */}
      <section className="py-20 px-6">
        <div className="max-w-5xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-3xl md:text-4xl font-bold mb-4">Dibangun dengan Teknologi Teruji</h2>
            <p className="text-zinc-400 max-w-2xl mx-auto">Hits Pemuda Batak menggabungkan model AI terdepan dan tools open source menjadi pipeline pemrosesan video yang siap produksi.</p>
          </div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {[
              { name: "Google Gemini 3.0", desc: "AI Analysis" },
              { name: "faster-whisper", desc: "Transcription" },
              { name: "YOLOv8", desc: "Object Detection" },
              { name: "MediaPipe", desc: "Face Tracking" },
              { name: "FFmpeg", desc: "Video Processing" },
              { name: "ElevenLabs", desc: "Voice & TTS" },
              { name: "fal.ai", desc: "AI Video Gen" },
              { name: "React + Vite", desc: "Dasbor" },
              { name: "Docker", desc: "Deployment" }
            ].map((tech, i) => (
              <div key={i} className="bg-surface/50 border border-white/10 rounded-xl p-4 text-center">
                <div className="text-white font-medium text-sm">{tech.name}</div>
                <div className="text-zinc-500 text-xs mt-1">{tech.desc}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Perbandingan Table */}
      <section id="comparison" className="py-20 px-6 bg-surface/20">
        <div className="max-w-4xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-3xl md:text-4xl font-bold mb-4">Generator Klip Gratis vs Alternatif Berbayar</h2>
            <p className="text-zinc-400 max-w-2xl mx-auto">Kenapa bayar $15-228/bulan untuk generator klip AI jika Anda bisa self-host kemampuan serupa secara gratis? Hits Pemuda Batak sudah termasuk generator thumbnail YouTube gratis, saran judul AI, dan deskripsi otomatis — fitur yang biasanya berbayar.</p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="border-b border-white/10">
                  <th className="py-3 px-4 text-left text-sm text-zinc-400 font-medium">Fitur</th>
                  <th className="py-3 px-4 text-center text-sm font-medium">
                    <span className="text-primary">Hits Pemuda Batak</span>
                  </th>
                  <th className="py-3 px-4 text-center text-sm text-zinc-400 font-medium">Opus Clip</th>
                  <th className="py-3 px-4 text-center text-sm text-zinc-400 font-medium">Kapwing</th>
                </tr>
              </thead>
              <tbody>
                <PerbandinganRow feature="Harga" openshorts={<span className="text-green-400 font-semibold">$0 Gratis</span>} opusclip={xIcon} kapwing={xIcon} />
                <PerbandinganRow feature="Deteksi Momen Viral dengan AI" openshorts={checkIcon} opusclip={checkIcon} kapwing={checkIcon} />
                <PerbandinganRow feature="Crop Vertikal Cerdas" openshorts={checkIcon} opusclip={checkIcon} kapwing={checkIcon} />
                <PerbandinganRow feature="Subtitle Otomatis" openshorts={checkIcon} opusclip={checkIcon} kapwing={checkIcon} />
                <PerbandinganRow feature="Dubbing Suara AI (30+ bahasa)" openshorts={checkIcon} opusclip={<span className="text-zinc-500 text-sm">Terbatas</span>} kapwing={<span className="text-zinc-500 text-sm">Tidak</span>} />
                <PerbandinganRow feature="AI Video Effects" openshorts={checkIcon} opusclip={<span className="text-zinc-500 text-sm">No</span>} kapwing={checkIcon} />
                <PerbandinganRow feature="Overlay Teks Hook" openshorts={checkIcon} opusclip={checkIcon} kapwing={checkIcon} />
                <PerbandinganRow feature="Self-Hosted / Privasi" openshorts={checkIcon} opusclip={<span className="text-zinc-500 text-sm">Hanya cloud</span>} kapwing={<span className="text-zinc-500 text-sm">Hanya cloud</span>} />
                <PerbandinganRow feature="Tanpa Watermark" openshorts={checkIcon} opusclip={<span className="text-zinc-500 text-sm">Hanya paket gratis</span>} kapwing={<span className="text-zinc-500 text-sm">Berbayar</span>} />
                <PerbandinganRow feature="Open Source" openshorts={checkIcon} opusclip={<span className="text-zinc-500 text-sm">Tidak</span>} kapwing={<span className="text-zinc-500 text-sm">Tidak</span>} />
                <PerbandinganRow feature="Generator Thumbnail YouTube AI" openshorts={checkIcon} opusclip={<span className="text-zinc-500 text-sm">Tidak</span>} kapwing={<span className="text-zinc-500 text-sm">Berbayar</span>} />
                <PerbandinganRow feature="Generator Judul & Deskripsi AI" openshorts={checkIcon} opusclip={<span className="text-zinc-500 text-sm">Terbatas</span>} kapwing={<span className="text-zinc-500 text-sm">Berbayar</span>} />
                <PerbandinganRow feature="Generator Video AI UGC" openshorts={checkIcon} opusclip={<span className="text-zinc-500 text-sm">No</span>} kapwing={<span className="text-zinc-500 text-sm">No</span>} />
                <PerbandinganRow feature="AI Actors with Lip-Sync" openshorts={checkIcon} opusclip={<span className="text-zinc-500 text-sm">No</span>} kapwing={<span className="text-zinc-500 text-sm">No</span>} />
                <PerbandinganRow feature="Batas Pemakaian" openshorts={<span className="text-green-400 text-sm">Tidak terbatas</span>} opusclip={<span className="text-zinc-500 text-sm">Per paket</span>} kapwing={<span className="text-zinc-500 text-sm">Per paket</span>} />
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* Use Cases */}
      <section className="py-20 px-6">
        <div className="max-w-5xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-3xl md:text-4xl font-bold mb-4">Siapa yang Menggunakan Hits Pemuda Batak?</h2>
            <p className="text-zinc-400 max-w-2xl mx-auto">Kreator konten, marketer, dan agensi menggunakan Hits Pemuda Batak untuk menskalakan produksi video short-form mereka.</p>
          </div>
          <div className="grid md:grid-cols-3 gap-5">
            {[
              {
                title: "Kreator Konten",
                description: "Ubah video long-form Anda menjadi klip TikTok dan Reels secara otomatis untuk memperluas jangkauan konten.",
                icon: Youtube
              },
              {
                title: "Manajer Media Sosial",
                description: "Skalakan produksi konten short-form untuk banyak klien. Proses video secara batch dan publikasikan langsung dari satu dashboard.",
                icon: Instagram
              },
              {
                title: "Podcaster & Edukator",
                description: "Ambil momen paling menarik dari episode podcast dan konten edukasi untuk dijadikan klip short-form.",
                icon: FileVideo
              },
              {
                title: "Bisnis & Brand",
                description: "Buat video pemasaran gaya UGC dengan aktor AI untuk produk atau bisnis apa pun. Tanpa kamera, tanpa studio, tanpa biaya influencer.",
                icon: Sparkles
              }
            ].map((useCase, i) => (
              <div key={i} className="bg-surface/50 border border-white/10 rounded-2xl p-6">
                <useCase.icon size={24} className="text-primary mb-4" />
                <h3 className="text-lg font-semibold text-white mb-2">{useCase.title}</h3>
                <p className="text-zinc-400 text-sm leading-relaxed">{useCase.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* FAQ Section */}
      <section id="faq" className="py-20 px-6 bg-surface/20">
        <div className="max-w-3xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-3xl md:text-4xl font-bold mb-4">Pertanyaan yang Sering Diajukan</h2>
            <p className="text-zinc-400">Semua yang perlu Anda tahu tentang Hits Pemuda Batak, dari setup sampai fitur.</p>
          </div>
          <div className="space-y-3">
            {faqs.map((faq, i) => (
              <FAQItem
                key={i}
                question={faq.question}
                answer={faq.answer}
                isOpen={openFaq === i}
                onClick={() => setOpenFaq(openFaq === i ? null : i)}
              />
            ))}
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-20 px-6">
        <div className="max-w-3xl mx-auto text-center">
          <h2 className="text-3xl md:text-4xl font-bold mb-4">Mulai Buat Video Viral Gratis</h2>
          <p className="text-zinc-400 mb-8 max-w-xl mx-auto">Tanpa daftar, tanpa kartu kredit, tanpa watermark. Buat klip viral dari video panjang atau buat video pemasaran AI UGC dengan aktor AI untuk bisnis apa pun. Self-host dengan Docker.</p>
          <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
            <button
              onClick={onLaunchApp}
              className="flex items-center gap-2 bg-primary hover:bg-blue-600 text-white px-8 py-3.5 rounded-xl font-medium transition-all active:scale-[0.98] shadow-lg shadow-primary/20 text-lg"
            >
              Buka 
              <ArrowRight size={20} />
            </button>
            <a
              href="https://github.com/mutonby/openshorts"
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-2 text-zinc-400 hover:text-white transition-colors text-sm"
            >
              <Github size={18} />
              Beri Star di GitHub
            </a>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-white/5 py-10 px-6">
        <div className="max-w-5xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <img src="/logo-hpb.png" alt="Hits Pemuda Batak" className="w-6 h-6" />
            <span className="text-sm text-zinc-400">Hits Pemuda Batak — Generator Klip Open Source Gratis & Pembuat Video AI UGC</span>
          </div>
          <div className="flex items-center gap-6 text-sm text-zinc-500">
            <a href="https://github.com/mutonby/openshorts" target="_blank" rel="noopener noreferrer" className="hover:text-white transition-colors">GitHub</a>
            <a href="#features" className="hover:text-white transition-colors">Fitur</a>
            <a href="#faq" className="hover:text-white transition-colors">FAQ</a>
            <a href="#legal" className="hover:text-white transition-colors">Syarat & Privasi</a>
          </div>
        </div>
      </footer>
    </div>
  );
}
