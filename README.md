# DAFFIYANET FiberHome Unlocker (versi aman)

Aplikasi Windows (Python + CustomTkinter, fallback Tkinter) untuk
mengelola ONT FiberHome milik sendiri secara sah.

## Fitur yang berfungsi
- CONNECT: uji TCP port 23 + login Telnet manual dengan kredensial
  yang dimasukkan pengguna. Password tidak disimpan, tidak dilog
  (redaksi otomatis), kolom dibersihkan sesudah login.
- DETECT DEVICE: cek port 23/80 dan baca banner Telnet apa adanya.
  Model/firmware hanya ditampilkan bila teksnya benar-benar muncul
  di respons perangkat.
- BACKUP CONFIG: salin file config hasil ekspor resmi ONT ke folder
  backup dengan nama model+tanggal, tidak menimpa backup lama.
- RESTORE CONFIG: menyiapkan file backup untuk di-upload manual
  lewat menu resmi ONT. Tidak upload otomatis.
- Terminal log real-time, threading, indikator status.

## UNLOCK IDN_XL: NONAKTIF
Tidak ada dokumentasi perintah resmi yang terverifikasi untuk
mengganti preconfig operator (mis. ke IDN_XL). Aplikasi ini tidak
mengarang perintah Telnet, tidak mengambil kredensial dari config,
dan tidak membypass kunci firmware. Tombol ditampilkan nonaktif
dengan alasan tertulis di aplikasi.

## Jalankan dari source
```
pip install -r requirements.txt
python main.py
```

## Build EXE (Windows)
Klik dua kali `build.bat`, atau push ke GitHub dan jalankan
workflow "Build Windows EXE" (Actions), unduh artifact-nya.
EXE hasil: `dist/DAFFIYANET_FiberHome_Unlocker.exe`

## Test
```
python -m pytest tests -q
```

## V2
- Database kompatibilitas: `compat_db.json` + `compat.py`
  (HG6145D2 RP4742, HG6145F1 RP4307/RP4423, HG6145X6;
  semua dukungan IDN_XL = NEEDS_VALIDATION, belum uji fisik).
- Mesin simulasi/dry-run: `engine.py` + tombol
  "SIMULASI UNLOCK (dry-run)" — berhenti sebelum perintah apa pun.
- Dashboard status + riwayat operasi di GUI.
- Laporan audit: `LAPORAN_AUDIT_V2.md`.

## V3 — Analisis defensif
- CONFIG ANALYZER / PRECONFIG DETECTOR: baca usrconfig FiberHome
  (XOR naik 0x27 atau XOR tetap -> gzip -> tar, atau UCI polos),
  ringkasan WAN/ACL/Telnet/uplink + parameter operator/preconfig.
  Kredensial selalu diredaksi.
- CONFIG COMPARATOR: diff dua config, nilai sensitif diredaksi.
- FIRMWARE INSPECTOR: ukuran, SHA-256, string model/versi saja.
- COMPATIBILITY DB / IDN_XL PROFILE: profil compat_db.json,
  semua NEEDS_VALIDATION.
- Laporan: LAPORAN_KOMPATIBILITAS_V3.md.

## Telnet Command Inspector
Tombol TELNET COMMAND INSPECTOR (sesudah CONNECT + login sah) hanya mengirim `help` lalu `?`, mencatat output apa adanya, dan menganalisis command/kata kunci yang benar-benar tercantum. ANALISIS HELP OFFLINE menganalisis file teks output help tanpa koneksi. Lihat TELNET_CLI_RESEARCH.md.

## Aksi UNLOCK IDN_XL (Windows, gated)
- `unlock_idn_xl.bat` menjalankan `telnet_runner.py`; tombol
  UNLOCK IDN_XL di GUI menjalankan runner yang sama.
- Input: IP + MAC dari hasil deteksi (MAC hanya identitas, TIDAK
  dipakai untuk menurunkan/menebak password), username/password
  Telnet sah yang dimasukkan pengguna (password diminta interaktif
  di CLI, tidak lewat argumen, tidak masuk log).
- Runner login Telnet, mengidentifikasi model/firmware/preconfig
  dari banner/respons apa adanya, memeriksa profil di
  `unlock_profiles.json`, dan membackup file config lokal bila dipilih.
- Eksekusi perubahan + simpan permanen HANYA bila profil berstatus
  SUPPORTED_VERIFIED dengan dokumentasi resmi dan daftar perintah
  terisi dari dokumentasi itu. Saat ini semua profil
  NEEDS_VALIDATION dengan perintah kosong, jadi runner berhenti
  dengan status NEEDS_VALIDATION dan tidak mengirim command apa pun.
- Bila eksekusi suatu saat jalan, runner putus + sambung ulang dan
  hanya menyatakan BERHASIL/permanen bila IDN_XL terbaca sesudahnya.

## Deteksi MAC ONT (ARP)
Tombol DETECT DEVICE membaca MAC ONT dari tabel ARP sistem
(Windows `arp -a`, Linux `ip neigh`/`arp -n`) untuk IP yang
dimasukkan, sebelum koneksi Telnet, lalu menampilkan MAC lengkap
dan 6 digit terakhirnya di dashboard sebagai informasi saja.
MAC tidak dijadikan password dan tidak ada login dengan password
turunan MAC. Batasan: ARP hanya terisi bila ONT satu LAN/subnet
dan pernah berkomunikasi dengan komputer ini (ping/buka web UI
dulu); bila belum terbaca, isi MAC manual.

## Metode koneksi LAN / WIRELESS (UNLOCK IDN_XL)
Di GUI ada pilihan **LAN (Ethernet)** atau **WIRELESS (Wi-Fi)** dan
tombol **DETEKSI INTERFACE**. Aplikasi membaca interface jaringan
aktif dari sistem (Windows `ipconfig`, Linux `ip addr`),
mengklasifikasikannya Ethernet vs Wi-Fi, menampilkan IP komputer
per interface dan IP ONT di dashboard/log, lalu memeriksa
konektivitas ke ONT (TCP 23/80 + ping sistem bila tersedia).
Pilihan diteruskan ke `unlock_idn_xl.bat`/`telnet_runner.py`
sebagai `--method lan|wireless`. Runner memprioritaskan interface
sesuai pilihan untuk deteksi MAC ARP dan binding source address
Telnet (IP komputer interface terpilih; bila binding gagal,
dilaporkan lalu dicoba tanpa binding). Bila interface sesuai
pilihan tidak aktif, dipakai fallback interface aktif lain dengan
catatan di log. **Konfigurasi jaringan komputer tidak pernah
diubah otomatis.** Sesudah terhubung, identifikasi model/firmware
dan gate profil NEEDS_VALIDATION berjalan seperti sebelumnya.
