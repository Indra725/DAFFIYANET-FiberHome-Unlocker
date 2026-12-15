@echo off
REM ============================================================
REM DAFFIYANET FiberHome Unlocker - aksi UNLOCK IDN_XL (Windows)
REM
REM Eksekutor otomatis tombol UNLOCK IDN_XL di GUI: GUI menjalankan
REM file BAT ini sebagai subprocess, IP/MAC/username sebagai argumen,
REM password satu baris lewat stdin (--password-stdin), dan seluruh
REM output di-stream ke log GUI. DAFFIYANET_NO_PAUSE=1 mematikan pause
REM saat dijalankan dari GUI. Password TIDAK ditulis di file ini
REM dan tidak lewat argumen: runner memintanya secara interaktif.
REM
REM Contoh pakai:
REM   unlock_idn_xl.bat --ip 192.168.1.1 --mac AA:BB:CC:DD:EE:FF --username admin --method lan
REM   unlock_idn_xl.bat --ip 192.168.1.1 --username admin --method wireless
REM   unlock_idn_xl.bat --ip 192.168.1.1 --username admin --config usrconfig_conf.bin --backup-dir backups
REM
REM --method lan memprioritaskan interface Ethernet, --method
REM wireless memprioritaskan interface Wi-Fi (deteksi interface
REM aktif, IP komputer/IP ONT, cek konektivitas, ARP, dan binding
REM source Telnet). Konfigurasi jaringan komputer TIDAK diubah.
REM
REM Selama profil di unlock_profiles.json berstatus
REM NEEDS_VALIDATION, runner berhenti tanpa mengirim command
REM perubahan apa pun (exit code 2).
REM ============================================================
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Python tidak ditemukan. Instal Python 3 dari python.org lalu coba lagi.
  if not defined DAFFIYANET_NO_PAUSE pause
  exit /b 1
)

python -u telnet_runner.py %*
set RC=%ERRORLEVEL%

if "%RC%"=="0" echo UNLOCK IDN_XL: BERHASIL dan terverifikasi.
if "%RC%"=="2" echo UNLOCK IDN_XL: NEEDS_VALIDATION - belum ada profil berdokumentasi resmi, tidak ada command dikirim.
if "%RC%"=="1" echo UNLOCK IDN_XL: GAGAL - lihat alasan di output di atas.

if not defined DAFFIYANET_NO_PAUSE pause
exit /b %RC%
