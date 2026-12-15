# Laporan Audit V2 — DAFFIYANET FiberHome Unlocker

Tanggal audit: 2026-12-16. Metode: baca semua file Python, grep
TODO/FIXME/placeholder/disabled, jalankan seluruh test otomatis.
Belum ada uji ONT fisik untuk aplikasi ini.

## Sudah berfungsi (teruji otomatis, mock/lokal)
- `gui.py` — GUI dark DAFFIYANET, CustomTkinter/fallback Tkinter,
  threading, log real-time, dashboard V2 (status Telnet, model,
  firmware, preconfig, target IDN_XL, kompatibilitas, backup,
  progres, riwayat operasi di log).
- `telnet_client.py` — CONNECT + login manual kredensial pengguna,
  timeout, pesan error ramah (timeout/ditolak/terputus), deteksi
  koneksi putus, password tidak disimpan.
- `fiberhome.py` — cek TCP 23/80, parse banner apa adanya
  (model/firmware hanya bila teksnya benar-benar muncul).
- `backup.py` — backup file config lokal nama model+tanggal,
  tidak menimpa lama; restore hanya menyiapkan file.
- `logger.py` — redaksi password di log.
- `compat.py` + `compat_db.json` (baru V2) — database profil
  HG6145D2 RP4742, HG6145F1 RP4307, HG6145F1 RP4423, HG6145X6.
- `engine.py` (baru V2) — mesin dry-run: deteksi model/firmware/
  preconfig dari banner, cek kompatibilitas, validasi, backup
  otomatis, konfirmasi, eksekusi simulasi berhenti sebelum
  perintah apa pun, verifikasi, pemulihan, riwayat operasi.

## Belum berfungsi / sengaja nonaktif
- `preconfig.py` — `unlock_idn_xl()` melempar NotImplementedError,
  tombol UNLOCK IDN_XL `disabled` di GUI. Penyebab: tidak ada
  dokumentasi perintah resmi terverifikasi untuk mengganti
  preconfig operator ke IDN_XL. Mengarang perintah, mengambil
  kredensial dari config, atau membypass kunci firmware tidak
  dilakukan. Status semua profil: NEEDS_VALIDATION.
- Deteksi model/firmware/preconfig bergantung banner Telnet;
  bila banner kosong, hasil jujur "tidak terbukti".
- Restore tidak upload otomatis ke ONT (sengaja, jalur resmi).
- EXE Windows: NOT BUILT. VM Linux ini tanpa PyInstaller,
  CustomTkinter, Wine, mingw; folder `dist/` tidak ada.
  `build.bat` dan `.github/workflows/build-windows.yml` sudah
  diperiksa: install requirements, jalankan pytest, PyInstaller
  --onefile --windowed, upload artifact. Build harus dijalankan
  di Windows/GitHub Actions.

## Hasil test otomatis
15/15 PASS (6 test V1 + 9 test V2), dijalankan dengan runner
manual karena pytest tidak terpasang di VM; test yang sama
dijalankan workflow CI dengan pytest.
