import React from 'react';
import { ArrowLeft } from 'lucide-react';

const LAST_UPDATED = '2026-05-06';
const ISSUES_URL = 'https://github.com/mutonby/openshorts/issues';

function Section({ title, children }) {
    return (
        <section className="mb-7">
            <h2 className="text-lg font-bold text-white mb-2">{title}</h2>
            <div className="text-zinc-300 leading-relaxed space-y-2 text-sm">{children}</div>
        </section>
    );
}

export default function Legal() {
    const handleKembali = () => {
        window.location.hash = '';
    };

    return (
        <div className="min-h-screen bg-bg text-white">
            <header className="border-b border-white/5 sticky top-0 bg-bg/95 backdrop-blur z-10">
                <div className="max-w-3xl mx-auto px-6 py-4 flex items-center">
                    <button
                        onClick={handleKembali}
                        className="text-zinc-400 hover:text-white flex items-center gap-2 text-sm"
                    >
                        <ArrowLeft size={16} /> Kembali
                    </button>
                </div>
            </header>

            <main className="max-w-3xl mx-auto px-6 py-12">
                <h1 className="text-3xl md:text-4xl font-bold mb-2">Syarat & Privasi</h1>
                <p className="text-zinc-500 text-sm mb-10">Pembaruan terakhir: {LAST_UPDATED}</p>

                <Section title="Versi singkat">
                    <p>
                        Hits Pemuda Batak adalah generator klip AI gratis dan open-source. Tidak ada akun, tidak ada pembayaran,
                        dan kami tidak menyimpan permanen video yang Anda unggah atau klip yang kami hasilkan. Dengan
                        menggunakan Layanan ini, Anda menyetujui poin-poin di bawah.
                    </p>
                </Section>

                <Section title="Layanan disediakan apa adanya">
                    <p>
                        Layanan ini disediakan gratis, berbasis best-effort, tanpa jaminan apa pun termasuk ketersediaan,
                        akurasi, atau kesesuaian untuk tujuan tertentu. Sejauh diizinkan hukum, kami tidak bertanggung
                        jawab atas kerugian apa pun yang timbul dari penggunaan Layanan.
                    </p>
                </Section>

                <Section title="Anda bertanggung jawab atas konten yang diunggah">
                    <p>
                        Sebelum memproses video, Anda wajib mengonfirmasi secara aktif — melalui checkbox pada antarmuka
                        unggah — bahwa Anda memiliki konten tersebut atau memiliki hak untuk memprosesnya. Dengan
                        konfirmasi tersebut, Anda menyatakan dan menjamin bahwa:
                    </p>
                    <ul className="list-disc pl-6 space-y-1">
                        <li>Anda memiliki seluruh hak atas konten, atau memiliki lisensi/izin sah untuk memprosesnya;</li>
                        <li>Konten tidak melanggar hak cipta, merek dagang, privasi, atau hak pihak ketiga lainnya;</li>
                        <li>Konten tidak melanggar hukum, tidak mencemarkan nama baik, dan tidak dilarang.</li>
                    </ul>
                    <p>
                        Jika Anda mengirim konten tanpa hak yang sah, itu menjadi tanggung jawab Anda, bukan kami. Anda
                        setuju membebaskan Hits Pemuda Batak dan para kontributornya dari klaim pihak ketiga yang timbul dari
                        konten yang Anda kirim.
                    </p>
                </Section>

                <Section title="Data yang kami simpan dan durasinya">
                    <ul className="list-disc pl-6 space-y-1">
                        <li>
                            <strong className="text-white">Video unggahan dan klip hasil generate:</strong> dihapus
                            bersama job-nya, biasanya dalam 1 jam. Tidak dibackup ke luar server pada deployment hosted kami.
                        </li>
                        <li>
                            <strong className="text-white">Catatan atestasi (IP, user-agent, timestamp, sumber):</strong>{' '}
                            disimpan di memori bersama job dan dibuang saat job dipurge (≈1 jam). Hanya digunakan untuk
                            bukti konfirmasi kepemilikan saat ada takedown atau sengketa.
                        </li>
                        <li>
                            <strong className="text-white">Log akses server standar:</strong> disimpan hingga 30 hari
                            untuk debugging dan pencegahan penyalahgunaan.
                        </li>
                        <li>
                            <strong className="text-white">API key (Gemini, ElevenLabs, Upload-Post):</strong> disimpan
                            terenkripsi di <code className="text-zinc-200">localStorage</code> browser Anda. Key hanya
                            dikirim sebagai header request saat fitur membutuhkannya, dipakai untuk memanggil pihak ketiga
                            terkait, dan tidak pernah ditulis ke database atau disk kami.
                        </li>
                    </ul>
                    <p>Kami tidak menjual, menyewakan, atau membagikan data Anda ke pihak ketiga untuk iklan atau tujuan lain yang tidak relevan.</p>
                </Section>

                <Section title="API pihak ketiga">
                    <p>
                        Saat Anda memakai fitur yang membutuhkannya, Hits Pemuda Batak meneruskan data relevan ke API pihak ketiga
                        sesuai key yang Anda berikan — Google Gemini (analisis AI), ElevenLabs (sulih suara opsional),
                        Upload-Post (posting media sosial opsional). Layanan tersebut punya syarat dan kebijakan privasi
                        masing-masing yang berlaku selain pemberitahuan ini.
                    </p>
                </Section>

                <Section title="Your rights (EU / EEA / UK)">
                    <p>
                        Berdasarkan GDPR / UK GDPR, Anda berhak mengakses, memperbaiki, menghapus, membatasi, menolak,
                        atau memindahkan data pribadi Anda. Karena kami tidak menyimpan akun dan data job dipurge dalam
                        satu jam, sebagian besar permintaan otomatis terpenuhi oleh jadwal retensi. Untuk hal lain, ajukan
                        permintaan melalui
                        via{' '}
                        <a className="text-primary underline" href={ISSUES_URL} target="_blank" rel="noopener noreferrer">
                            Isu GitHub
                        </a>
                        . Anda juga dapat mengajukan keluhan ke otoritas pengawas setempat (di Spanyol: AEPD,{' '}
                        <a className="text-primary underline" href="https://www.aepd.es" target="_blank" rel="noopener noreferrer">
                            aepd.es
                        </a>
                        ).
                    </p>
                </Section>

                <Section title="Penghapusan hak cipta">
                    <p>
                        Jika Anda meyakini konten yang diproses melalui Layanan melanggar hak cipta Anda, buat issue di{' '}
                        <a className="text-primary underline" href={ISSUES_URL} target="_blank" rel="noopener noreferrer">
                            {ISSUES_URL}
                        </a>{' '}
                        dengan: identitas karya, identitas materi yang diduga melanggar (job ID, URL, atau detail
                        yang cukup untuk ditemukan), info kontak Anda, dan pernyataan bahwa Anda berwenang bertindak
                        atas nama pemegang hak. Perlu diketahui konten unggahan biasanya dihapus dalam 1 jam, sehingga
                        sebagian besar takedown terselesaikan otomatis oleh retensi.
                    </p>
                </Section>

                <Section title="Instans self-hosted">
                    <p>
                        Hits Pemuda Batak bersifat open-source dan dapat di-self-host. Pemberitahuan ini hanya berlaku untuk
                        versi hosted yang kami operasikan. Instans self-hosted dioperasikan oleh administrator masing-masing,
                        dan pengelolaan data, retensi, serta kebijakannya menjadi tanggung jawab mereka, bukan kami.
                    </p>
                </Section>

                <Section title="Perubahan & kontak">
                    <p>
                        Kami dapat memperbarui pemberitahuan ini dari waktu ke waktu; tanggal "Pembaruan terakhir" di atas
                        menunjukkan revisi terbaru. Penggunaan berlanjut setelah perubahan berarti Anda menyetujui.
                        Untuk pertanyaan lain, silakan gunakan{' '}
                        <a className="text-primary underline" href={ISSUES_URL} target="_blank" rel="noopener noreferrer">
                            Isu GitHub
                        </a>
                        .
                    </p>
                    <p>Pemberitahuan ini tunduk pada hukum Spanyol.</p>
                </Section>
            </main>
        </div>
    );
}
