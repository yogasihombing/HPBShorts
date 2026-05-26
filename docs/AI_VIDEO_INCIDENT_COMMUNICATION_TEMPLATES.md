# AI Video Incident Communication Templates

Template berikut untuk komunikasi internal WhatsApp/Slack.

## 1) Info maintenance
**[INFO MAINTENANCE AI VIDEO]**
Tim, kami akan melakukan maintenance fitur AI Video pada:
- Waktu: <hari/tanggal, jam>
- Dampak: <downtime/degradasi ringan>
- Estimasi selesai: <jam>

Mohon tidak menjalankan generate massal selama maintenance.
Update berikutnya akan disampaikan setelah selesai.

## 2) Provider AI sedang bermasalah
**[INCIDENT PROVIDER AI]**
Saat ini provider AI Video terdeteksi bermasalah (timeout/quota/network).
Dampak: sebagian/semua generate video dapat gagal atau lebih lambat.
Tim sedang investigasi dan akan update berkala setiap <x> menit.

## 3) Generate video dialihkan ke fallback
**[SWITCH MODE: FALLBACK AKTIF]**
Untuk menjaga layanan tetap berjalan, mode generate AI Video sementara dialihkan ke fallback.
Dampak: kualitas/variasi output dapat berbeda dari mode provider real.
Status ini bersifat sementara sampai provider normal kembali.

## 4) Biaya/quota provider dibatasi
**[COST CONTROL AKTIF]**
Karena kontrol biaya/quota, batas generate AI Video saat ini diperketat.
Dampak:
- Daily limit diturunkan sementara
- Beberapa konfigurasi (durasi/resolusi/audio) mungkin dibatasi

Akan dievaluasi ulang setelah monitoring biaya stabil.

## 5) Fitur AI Video normal kembali
**[RESOLVED] AI VIDEO NORMAL**
Insiden AI Video telah selesai.
- Root cause: <singkat>
- Tindakan: <singkat>
- Status saat ini: normal

Monitoring diperketat selama <x> jam ke depan.

## 6) Go-live sukses
**[GO-LIVE SUCCESS] AI VIDEO GENERATOR**
Go-live AI Video Generator berhasil.
Validasi utama:
- Health endpoint: PASS
- Public smoke: PASS
- Backup check: PASS
- Monitoring: aktif

Mohon tim operasional mengikuti SOP harian dan melaporkan anomaly melalui channel ini.
