"""Eksekutor otomatis UNLOCK IDN_XL untuk tombol GUI.

Tombol UNLOCK IDN_XL di GUI menjalankan unlock_idn_xl.bat sebagai
subprocess di Windows. Di platform lain (Linux/macOS, tempat BAT tidak
bisa jalan) fallback-nya menjalankan telnet_runner.py langsung dengan
argumen yang sama, dan catatan itu ditulis ke log.

Keamanan:
- IP/MAC/username diteruskan sebagai argumen.
- Password TIDAK pernah jadi argumen dan tidak ditulis ke log:
  diteruskan satu baris lewat stdin subprocess (runner membacanya
  dengan flag --password-stdin).
- Seluruh stdout+stderr subprocess di-stream baris demi baris ke
  callback log GUI secara real-time (thread pembaca + queue).
- Exit code diterjemahkan: 0=BERHASIL terverifikasi,
  2=NEEDS_VALIDATION/NEEDS_CONFIRMATION, selain itu GAGAL.
  Tidak ada klaim berhasil/permanen dari executor ini; status hanya
  dari exit code runner, yang sendiri hanya BERHASIL sesudah
  verifikasi sambung ulang.
"""
import os
import pathlib
import queue
import subprocess
import sys
import threading

BASE_DIR = pathlib.Path(__file__).resolve().parent
BAT_PATH = BASE_DIR / "unlock_idn_xl.bat"
RUNNER_PATH = BASE_DIR / "telnet_runner.py"

EXIT_STATUS = {
    0: "BERHASIL",
    2: "NEEDS_VALIDATION",
}


def status_from_exit_code(rc):
    return EXIT_STATUS.get(rc, "GAGAL")


def build_command(ip, mac=None, username="", confirm=True,
                  platform=None, python_exe=None, method="lan"):
    """Susun perintah subprocess. Password tidak pernah masuk sini.

    Mengembalikan (cmd_list, catatan) — catatan menjelaskan jalur
    yang dipakai (BAT di Windows / fallback runner di platform lain).
    method: 'lan' (Ethernet) atau 'wireless' (Wi-Fi), diteruskan ke
    BAT/runner sebagai --method.
    """
    if method not in ("lan", "wireless"):
        raise ValueError("Metode koneksi tidak dikenal: %r "
                         "(pilih lan/wireless)" % (method,))
    platform = platform if platform is not None else sys.platform
    args = ["--ip", ip, "--username", username, "--password-stdin",
            "--method", method]
    if mac:
        args += ["--mac", mac]
    if confirm:
        args.append("--confirm")
    if platform.startswith("win"):
        # cmd.exe /c menjalankan .bat; DAFFIYANET_NO_PAUSE mencegah
        # 'pause' menggantung subprocess GUI.
        cmd = ["cmd.exe", "/c", str(BAT_PATH)] + args
        catatan = "Menjalankan unlock_idn_xl.bat sebagai eksekutor otomatis."
    else:
        cmd = [python_exe or sys.executable, str(RUNNER_PATH)] + args
        catatan = ("Platform ini bukan Windows, unlock_idn_xl.bat tidak "
                   "bisa jalan di sini; fallback menjalankan "
                   "telnet_runner.py langsung dengan argumen yang sama.")
    return cmd, catatan


def run_unlock_executor(ip, mac=None, username="", password="",
                        confirm=True, on_line=None, popen_factory=None,
                        platform=None, method="lan"):
    """Jalankan BAT/runner, stream log baris demi baris, kembalikan
    dict {status, exit_code, perintah, baris_log}.

    on_line(line) dipanggil untuk setiap baris stdout/stderr secara
    real-time dari thread pembaca lewat queue. Password hanya ditulis
    ke stdin subprocess, tidak ke argumen dan tidak ke baris log.
    """
    on_line = on_line or (lambda line: None)
    cmd, catatan = build_command(ip, mac=mac, username=username,
                                 confirm=confirm, platform=platform,
                                 method=method)
    lines = []
    q = queue.Queue()

    def emit(line):
        lines.append(line)
        on_line(line)

    emit("[UNLOCK IDN_XL] " + catatan)
    emit("[UNLOCK IDN_XL] perintah: " + " ".join(cmd))
    env = dict(os.environ)
    env["DAFFIYANET_NO_PAUSE"] = "1"
    factory = popen_factory or subprocess.Popen
    proc = factory(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                   stderr=subprocess.STDOUT, text=True, bufsize=1,
                   cwd=str(BASE_DIR), env=env)

    def reader():
        try:
            for raw in proc.stdout:
                q.put(raw.rstrip("\r\n"))
        finally:
            q.put(None)

    t = threading.Thread(target=reader, daemon=True)
    t.start()
    # Password satu baris lewat stdin, lalu tutup supaya runner lanjut.
    try:
        proc.stdin.write(password + "\n")
        proc.stdin.close()
    except (BrokenPipeError, OSError, ValueError):
        pass
    while True:
        line = q.get()
        if line is None:
            break
        # Jaga-jaga: jangan pernah meneruskan password ke log GUI.
        if password and password in line:
            line = line.replace(password, "***")
        emit(line)
    rc = proc.wait()
    t.join(timeout=5)
    status = status_from_exit_code(rc)
    emit("[UNLOCK IDN_XL] exit_code=%s status=%s" % (rc, status))
    return {"status": status, "exit_code": rc, "perintah": cmd,
            "baris_log": lines}
