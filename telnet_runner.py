"""Runner aksi UNLOCK IDN_XL lewat Telnet — versi aman / gated.

Alur nyata yang dijalankan modul ini:
  1. Terima IP + MAC dari hasil deteksi yang diberikan pengguna/aplikasi.
     MAC hanya dicatat sebagai identitas perangkat. MAC TIDAK dipakai
     untuk menurunkan/menebak password dalam bentuk apa pun.
  2. Autentikasi Telnet HANYA dengan username/password sah yang
     dimasukkan pengguna. Tidak ada kredensial bawaan, tidak ada bypass.
     Password tidak pernah ditulis ke log dan tidak masuk hasil.
  3. Identifikasi model/firmware/preconfig dari banner + respons login
     apa adanya (tidak ditebak).
  4. Periksa profil IDN_XL di unlock_profiles.json (cocok persis
     model+firmware).
  5. Backup file config lokal bila pengguna memilih file-nya.
  6. Eksekusi perubahan HANYA bila profil berstatus
     SUPPORTED_VERIFIED, punya referensi dokumentasi resmi, dan daftar
     perintah perubahan + simpan terisi dari dokumentasi itu.
     Saat ini TIDAK ADA profil seperti itu, jadi runner berhenti
     dengan status NEEDS_VALIDATION dan tidak mengirim command apa pun
     selain kredensial login pengguna.
  7. Bila eksekusi suatu saat benar-benar jalan (profil terverifikasi):
     kirim perintah perubahan + simpan persis dari profil, putuskan
     koneksi, sambungkan + login kembali, lalu verifikasi target
     preconfig muncul di respons perangkat. Status BERHASIL dan
     permanen=True hanya bila verifikasi itu lolos.
"""
import argparse
import getpass
import json
import pathlib
import re
import sys

import backup as backup_mod
from engine import detect_from_banner
from logger import get_logger
from telnet_client import TelnetClient, TelnetError
from fiberhome import detect_mac

PROFILES_PATH = pathlib.Path(__file__).with_name("unlock_profiles.json")
MAC_RE = re.compile(r"^([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}$")
IP_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")


def load_unlock_profiles(path=None):
    data = json.loads(pathlib.Path(path or PROFILES_PATH).read_text(encoding="utf-8"))
    return data.get("profiles", [])


def find_unlock_profile(model, firmware, profiles=None):
    """Cocok persis model+firmware. Profil tanpa firmware tidak cocok
    untuk eksekusi (firmware harus terbukti)."""
    if not model or not firmware:
        return None
    for p in (profiles if profiles is not None else load_unlock_profiles()):
        if p.get("model") == model and p.get("firmware_version") == firmware:
            return p
    return None


def profile_is_executable(profile):
    """Gate eksekusi: semua syarat dokumentasi resmi harus terpenuhi."""
    if not profile:
        return False, "Profil model+firmware tidak ada di unlock_profiles.json."
    if profile.get("status") != "SUPPORTED_VERIFIED":
        return False, ("Status profil " + str(profile.get("status")) +
                       ": belum ada dokumentasi resmi terverifikasi untuk "
                       "perubahan preconfig model+firmware ini.")
    if not profile.get("dokumentasi_resmi"):
        return False, "Referensi dokumentasi resmi kosong."
    if not profile.get("perintah_perubahan"):
        return False, "Daftar perintah perubahan kosong."
    if not profile.get("perintah_simpan"):
        return False, "Daftar perintah simpan permanen kosong."
    return True, ""


def normalize_mac(mac):
    """Validasi + normalisasi MAC untuk pencatatan identitas saja."""
    if not mac:
        return None
    mac = mac.strip()
    if not MAC_RE.match(mac):
        raise ValueError("Format MAC address tidak valid: " + mac)
    return mac.replace("-", ":").upper()


class UnlockRunner:
    def __init__(self, client_factory=None, logger=None):
        # client_factory(ip) -> objek dengan connect/login/send_line/
        # read_available/close (TelnetClient atau fake untuk test).
        self._factory = client_factory or (lambda ip: TelnetClient(ip))
        self.logger = logger or get_logger("daffiyanet.unlock")

    def _step(self, steps, name, status, detail=""):
        steps.append({"langkah": name, "status": status, "detail": detail})
        self.logger.info("[UNLOCK IDN_XL] %s: %s %s", name, status, detail)

    def run(self, ip, mac=None, username="", password="",
            config_path=None, backup_dir=None, confirm=False,
            profiles=None, target="IDN_XL"):
        steps = []
        result = {
            "status": "GAGAL", "target": target, "ip": ip,
            "mac": None, "model_terdeteksi": None,
            "firmware_terdeteksi": None, "preconfig_terdeteksi": None,
            "profil": None, "backup": None, "perintah_dikirim": [],
            "permanen": False, "langkah": steps, "alasan": "",
        }
        if password:
            self.logger._redact.add_secret(password)
        # 1. IP/MAC dari deteksi pengguna
        try:
            result["mac"] = normalize_mac(mac)
        except ValueError as e:
            result["alasan"] = str(e)
            self._step(steps, "deteksi_input", "GAGAL", str(e))
            return result
        if not ip or not IP_RE.match(ip.strip()):
            result["alasan"] = "IP ONT tidak valid/kosong."
            self._step(steps, "deteksi_input", "GAGAL", result["alasan"])
            return result
        ip = ip.strip(); result["ip"] = ip
        if not result["mac"]:
            # Deteksi MAC dari ARP sistem SEBELUM koneksi Telnet.
            # Informasi/identitas saja, tidak pernah jadi password.
            mac_info = detect_mac(ip)
            if mac_info["mac"]:
                result["mac"] = mac_info["mac"]
                self._step(steps, "deteksi_mac_arp", "OK",
                           "MAC %s (6 digit terakhir %s) dari ARP; "
                           "informasi saja, bukan password" % (
                               mac_info["mac"],
                               mac_info["mac_6_digit_terakhir"]))
            else:
                self._step(steps, "deteksi_mac_arp", "BELUM_TERBACA",
                           mac_info["catatan"])
        self._step(steps, "deteksi_input", "OK",
                   "ip=%s mac=%s (MAC hanya identitas, tidak dipakai "
                   "untuk password)" % (ip, result["mac"] or "-"))
        # 2. Kredensial sah dari pengguna wajib ada
        if not username or not password:
            result["alasan"] = ("Username/password Telnet sah dari pengguna "
                                "wajib diisi. Aplikasi tidak menyediakan "
                                "atau menebak kredensial.")
            self._step(steps, "autentikasi", "GAGAL", result["alasan"])
            return result
        # 3. Koneksi + login Telnet
        client = self._factory(ip)
        try:
            banner = client.connect()
            login_resp = client.login(username, password)
        except TelnetError as e:
            result["alasan"] = str(e)
            self._step(steps, "koneksi_telnet", "GAGAL", str(e))
            return result
        self._step(steps, "koneksi_telnet", "OK",
                   "terhubung dan login terkirim; keberhasilan dinilai "
                   "dari respons perangkat")
        try:
            # 4. Identifikasi dari banner/respons apa adanya
            detected = detect_from_banner((banner or "") + "\n" + (login_resp or ""))
            result["model_terdeteksi"] = detected["model_terdeteksi"]
            result["firmware_terdeteksi"] = detected["firmware_terdeteksi"]
            result["preconfig_terdeteksi"] = detected["preconfig_terdeteksi"]
            self._step(steps, "identifikasi", "OK",
                       "model=%s firmware=%s preconfig=%s" % (
                           result["model_terdeteksi"],
                           result["firmware_terdeteksi"],
                           result["preconfig_terdeteksi"]))
            # 5. Profil IDN_XL
            profile = find_unlock_profile(result["model_terdeteksi"],
                                          result["firmware_terdeteksi"],
                                          profiles)
            result["profil"] = profile
            executable, reason = profile_is_executable(profile)
            self._step(steps, "profil_idn_xl",
                       "SUPPORTED_VERIFIED" if executable else "NEEDS_VALIDATION",
                       reason or "profil terverifikasi resmi")
            # 6. Backup config lokal
            if config_path and backup_dir:
                out = backup_mod.backup_config(
                    config_path, backup_dir,
                    model=result["model_terdeteksi"] or "FiberHome")
                result["backup"] = str(out)
                self._step(steps, "backup", "OK", str(out))
            else:
                self._step(steps, "backup", "DILEWATI",
                           "tidak ada file config lokal yang dipilih")
            # 7. Gate eksekusi
            if not executable:
                result["status"] = "NEEDS_VALIDATION"
                result["alasan"] = reason
                self._step(steps, "eksekusi", "BERHENTI",
                           "tidak ada command perubahan/simpan dikirim")
                return result
            if not confirm:
                result["status"] = "NEEDS_CONFIRMATION"
                result["alasan"] = "Pengguna belum mengonfirmasi perubahan."
                self._step(steps, "konfirmasi", "MENUNGGU", result["alasan"])
                return result
            # 8. Eksekusi persis perintah dari profil terverifikasi
            for cmd in profile["perintah_perubahan"] + profile["perintah_simpan"]:
                client.send_line(cmd)
                result["perintah_dikirim"].append(cmd)
                client.read_available()
            self._step(steps, "eksekusi", "TERKIRIM",
                       "%d perintah dari profil terverifikasi"
                       % len(result["perintah_dikirim"]))
        finally:
            client.close()
        # 9. Putus + sambung ulang untuk verifikasi
        client2 = self._factory(ip)
        try:
            banner2 = client2.connect()
            resp2 = client2.login(username, password)
            verify_out = ""
            for cmd in (profile.get("perintah_verifikasi") or []):
                client2.send_line(cmd)
                result["perintah_dikirim"].append(cmd)
                verify_out += client2.read_available() or ""
        except TelnetError as e:
            result["status"] = "GAGAL_TIDAK_TERVERIFIKASI"
            result["alasan"] = "Sambung ulang untuk verifikasi gagal: " + str(e)
            self._step(steps, "verifikasi", "GAGAL", result["alasan"])
            return result
        finally:
            client2.close()
        combined = (banner2 or "") + "\n" + (resp2 or "") + "\n" + verify_out
        if target in combined:
            result["status"] = "BERHASIL"
            result["permanen"] = True
            self._step(steps, "verifikasi", "OK",
                       target + " terbaca sesudah sambung ulang")
        else:
            result["status"] = "GAGAL_TIDAK_TERVERIFIKASI"
            result["alasan"] = (target + " tidak terbaca sesudah sambung "
                                "ulang; perubahan tidak diklaim permanen.")
            self._step(steps, "verifikasi", "GAGAL", result["alasan"])
        return result


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="UNLOCK IDN_XL (gated): berhenti NEEDS_VALIDATION "
                    "selama belum ada profil berdokumentasi resmi.")
    ap.add_argument("--ip", required=True, help="IP ONT dari hasil deteksi")
    ap.add_argument("--mac", default=None,
                    help="MAC ONT dari hasil deteksi (identitas saja)")
    ap.add_argument("--username", required=True,
                    help="Username Telnet sah milik pengguna")
    ap.add_argument("--config", default=None,
                    help="File config hasil ekspor resmi untuk dibackup")
    ap.add_argument("--backup-dir", default=None, help="Folder backup")
    ap.add_argument("--password-stdin", action="store_true",
                    help="Baca password satu baris dari stdin (dipakai "
                         "GUI/BAT executor; password tidak lewat argumen)")
    ap.add_argument("--confirm", action="store_true",
                    help="Konfirmasi perubahan (hanya berlaku bila profil "
                         "SUPPORTED_VERIFIED)")
    args = ap.parse_args(argv)
    # Password TIDAK lewat argumen (tercatat di history/proses):
    # diminta interaktif dan tidak pernah dicetak.
    if args.password_stdin:
        password = sys.stdin.readline().rstrip("\r\n")
    else:
        password = getpass.getpass("Password Telnet (tidak ditampilkan): ")
    result = UnlockRunner().run(
        ip=args.ip, mac=args.mac, username=args.username, password=password,
        config_path=args.config, backup_dir=args.backup_dir,
        confirm=args.confirm)
    print(json.dumps(result, indent=1, ensure_ascii=False, default=str), flush=True)
    print("STATUS AKHIR:", result["status"],
          "| permanen:", result["permanen"])
    if result["status"] == "BERHASIL":
        return 0
    if result["status"] in ("NEEDS_VALIDATION", "NEEDS_CONFIRMATION"):
        return 2
    return 1


if __name__ == "__main__":
    sys.exit(main())
