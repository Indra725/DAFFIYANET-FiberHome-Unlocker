# Riset CLI Telnet FiberHome — Telnet Command Inspector

Koreksi pendekatan: penelitian diarahkan ke CLI Telnet langsung ke ONT
dengan akun sah, bukan edit config offline. Inspector hanya mengirim
`help` lalu `?`, membaca output apa adanya, dan menganalisisnya.
Tidak ada command yang dikarang, tidak ada perubahan yang dijalankan.

## Struktur CLI yang diketahui dari bukti

- Belum ada output `help` dari unit fisik yang diterima sampai laporan
  ini dibuat, jadi struktur CLI per model/firmware **belum terbukti**.
- Yang sudah terbukti dari pekerjaan sebelumnya: port 23 bisa tertutup
  oleh ACL/firmware pada sebagian unit, dan banner login tidak selalu
  memuat model/firmware.
- Inspector mengekstrak hanya yang benar-benar tercantum: daftar
  command dari baris daftar bantuan, kata kunci
  preconfig/operator/profile/version/firmware/idn_xl, serta model
  HG6145… dan versi RPxxxx bila muncul di output.

## Yang belum diketahui

- Daftar command CLI HG6145D2 (RP4742), HG6145F1 (RP4307/RP4423),
  dan HG6145X6.
- Apakah ada command membaca preconfig yang tercantum di CLI.
  Bila tidak tercantum, kesimpulan Inspector adalah
  "TIDAK DITEMUKAN DI CLI" — tidak ditebak command lain.
- Prosedur resmi perubahan preconfig lewat CLI: belum terdokumentasi
  (lihat RISET_PRECONFIG_RESMI.md). Status IDN_XL tetap
  NEEDS_VALIDATION untuk semua profil.

## Data yang dibutuhkan dari unit fisik

Untuk tiap target — HG6145D2, HG6145F1, HG6145X6 — kirim:

1. Screenshot Device Information (model, hardware, firmware).
2. Output mentah `help` dan `?` sesudah login Telnet dengan akun sah
   (tombol TELNET COMMAND INSPECTOR mencatatnya di log), atau file
   teksnya untuk tombol ANALISIS HELP OFFLINE.
3. Catatan apakah Telnet harus diaktifkan dulu di ACL Settings.

Dari bukti itu profil kompatibilitas diperbarui apa adanya. Tombol
unlock hanya diaktifkan bila prosedur resmi terdokumentasi dan
terverifikasi di unit cadangan dengan backup + rollback.
