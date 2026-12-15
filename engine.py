"""Mesin konfigurasi modular mode SIMULASI / DRY-RUN.

Alur: deteksi dari banner -> cek kompatibilitas -> validasi ->
backup otomatis file lokal -> konfirmasi -> eksekusi SIMULASI
(berhenti sebelum perintah apa pun dikirim) -> verifikasi ->
pemulihan (siapkan file restore). Tidak ada perintah Telnet
yang dikarang atau dikirim oleh modul ini.
"""
import re
import backup as backup_mod
from compat import check_compatibility
from fiberhome import parse_banner

PRECONFIG_RE = re.compile(r"\bIDN_[A-Z0-9]+\b")

def detect_from_banner(text):
    info = parse_banner(text)
    m = PRECONFIG_RE.search(text or "")
    info["preconfig_terdeteksi"] = m.group(0) if m else None
    return info

def validate_plan(detected, compat, target="IDN_XL"):
    errors = []
    if not detected.get("model_terdeteksi"):
        errors.append("Model tidak terbukti dari banner perangkat.")
    if not detected.get("firmware_terdeteksi"):
        errors.append("Firmware tidak terbukti dari banner perangkat.")
    if compat["status"] != "SUPPORTED_VERIFIED":
        errors.append("Kompatibilitas " + target + ": " + compat["status"]
                      + " — " + compat["alasan"])
    return errors

class DryRunEngine:
    def __init__(self):
        self.history = []

    def _step(self, steps, name, status, detail=""):
        steps.append({"langkah": name, "status": status, "detail": detail})
        self.history.append(f"{name}: {status}" + (f" — {detail}" if detail else ""))

    def run(self, banner_text, config_path=None, backup_dir=None,
            confirm=False, target="IDN_XL"):
        steps = []
        detected = detect_from_banner(banner_text)
        self._step(steps, "deteksi", "OK",
                   f"model={detected['model_terdeteksi']} "
                   f"firmware={detected['firmware_terdeteksi']} "
                   f"preconfig={detected['preconfig_terdeteksi']}")
        compat = check_compatibility(detected["model_terdeteksi"],
                                     detected["firmware_terdeteksi"])
        self._step(steps, "kompatibilitas", compat["status"], compat["alasan"])
        errors = validate_plan(detected, compat, target)
        self._step(steps, "validasi", "GAGAL" if errors else "OK",
                   "; ".join(errors))
        backup_path = None
        if config_path and backup_dir:
            backup_path = backup_mod.backup_config(
                config_path, backup_dir,
                model=detected["model_terdeteksi"] or "FiberHome")
            self._step(steps, "backup_otomatis", "OK", str(backup_path))
        else:
            self._step(steps, "backup_otomatis", "DILEWATI",
                       "tidak ada file config lokal yang dipilih")
        if not confirm:
            self._step(steps, "konfirmasi", "MENUNGGU",
                       "pengguna belum mengonfirmasi")
            return self._result("NEEDS_CONFIRMATION", detected, compat,
                                steps, backup_path)
        self._step(steps, "konfirmasi", "OK")
        # EKSEKUSI = SIMULASI. Berhenti di sini: tidak ada perintah
        # yang dikirim ke perangkat, apa pun hasil validasinya,
        # selama dukungan belum SUPPORTED_VERIFIED.
        self._step(steps, "eksekusi", "SIMULASI_BERHENTI",
                   "dry-run: tidak ada perintah dikirim ke ONT")
        verified = compat["status"] == "SUPPORTED_VERIFIED" and not errors
        self._step(steps, "verifikasi", "OK" if verified else "NEEDS_VALIDATION",
                   "perubahan nyata tidak dilakukan, tidak ada yang "
                   "bisa diklaim berhasil" if not verified else "")
        self._step(steps, "pemulihan", "SIAP" if backup_path else "TIDAK_ADA_BACKUP",
                   str(backup_path) if backup_path else
                   "buat backup dulu sebelum perubahan apa pun")
        status = "DRY_RUN_OK" if verified else "NEEDS_VALIDATION"
        return self._result(status, detected, compat, steps, backup_path)

    def _result(self, status, detected, compat, steps, backup_path):
        return {"status": status, "terdeteksi": detected,
                "kompatibilitas": compat, "langkah": steps,
                "backup": str(backup_path) if backup_path else None,
                "perintah_dikirim": []}
