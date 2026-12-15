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
import inspect
import json
import pathlib
import re
import sys

import backup as backup_mod
from engine import detect_from_banner
from logger import get_logger
from telnet_client import TelnetClient, TelnetError
from fiberhome import detect_mac
from network import (METHODS, METHOD_LABEL, check_connectivity,
                     choose_interface, detect_interfaces)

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
    def __init__(self, client_factory=None, logger=None,
                 interface_detector=None, connectivity_checker=None,
                 mac_detector=None):
        # client_factory(ip, source_address) -> objek dengan
        # connect/login/send_line/read_available/close (TelnetClient
        # atau fake untuk test). Factory lama satu argumen (ip) tetap
        # diterima.
        self._factory = client_factory or (
            lambda ip, source=None: TelnetClient(
                ip, source_address=source))
        self.logger = logger or get_logger("daffiyanet.unlock")
        # Injeksi untuk test; default membaca sistem sungguhan.
        self._detect_interfaces = interface_detector or detect_interfaces
        self._check_connectivity = connectivity_checker or check_connectivity
        self._detect_mac = mac_detector or detect_mac

    def _make_client(self, ip, source_address):
        try:
            params = inspect.signature(self._factory).parameters
            accepts_source = len(params) >= 2 or any(
                p.kind == inspect.Parameter.VAR_POSITIONAL
                for p in params.values())
        except (TypeError, ValueError):
            accepts_source = False
        if accepts_source:
            return self._factory(ip, source_address)
        return self._factory(ip)

    def _step(self, steps, name, status, detail=""):
        steps.append({"langkah": name, "status": status, "detail": detail})
        self.logger.info("[UNLOCK IDN_XL] %s: %s %s", name, status, detail)

    def run(self, ip, mac=None, username="", password="",
            config_path=None, backup_dir=None, confirm=False,
            profiles=None, target="IDN_XL", method=None,
            interfaces=None):
        steps = []
        result = {
            "status": "GAGAL", "target": target, "ip": ip,
            "mac": None, "model_terdeteksi": None,
            "firmware_terdeteksi": None, "preconfig_terdeteksi": None,
            "profil": None, "backup": None, "perintah_dikirim": [],
            "permanen": False, "langkah": steps, "alasan": "",
            "metode_koneksi": method, "interface_terpilih": None,
            "ip_komputer": None, "konektivitas": None,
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
        # 1b. Metode koneksi LAN/WIRELESS: deteksi interface aktif,
        # prioritaskan sesuai pilihan, periksa konektivitas ke ONT.
        # Konfigurasi jaringan komputer TIDAK diubah; pilihan hanya
        # menentukan interface untuk ARP + binding source Telnet.
        source_address = None
        if method is not None:
            if method not in METHODS:
                result["alasan"] = ("Metode koneksi tidak dikenal: %r "
                                    "(pilih lan/wireless)" % (method,))
                self._step(steps, "metode_koneksi", "GAGAL",
                           result["alasan"])
                return result
            ifaces = interfaces if interfaces is not None \
                else self._detect_interfaces()
            for iface in ifaces:
                self._step(
                    steps, "interface_terdeteksi",
                    "AKTIF" if iface.get("active") else "TIDAK_AKTIF",
                    "%s [%s] IP komputer=%s" % (
                        iface.get("name"), iface.get("kind"),
                        ", ".join(iface.get("ipv4", [])) or "-"))
            pilihan = choose_interface(ifaces, method, ont_ip=ip)
            chosen = pilihan["interface"]
            result["interface_terpilih"] = (
                chosen["name"] if chosen else None)
            result["ip_komputer"] = pilihan["ip_komputer"]
            source_address = pilihan["ip_komputer"]
            self._step(steps, "metode_koneksi",
                       "OK" if pilihan["sesuai_pilihan"] else "FALLBACK",
                       "metode=%s interface=%s IP komputer=%s IP ONT=%s. %s"
                       % (METHOD_LABEL[method],
                          result["interface_terpilih"] or "-",
                          result["ip_komputer"] or "-", ip,
                          pilihan["catatan"]))
            konektivitas = self._check_connectivity(
                ip, source_address=source_address)
            result["konektivitas"] = konektivitas
            self._step(steps, "konektivitas_ont",
                       "OK" if konektivitas["terhubung"] else "TIDAK_MENJAWAB",
                       "TCP23=%s TCP80=%s ping=%s. %s" % (
                           konektivitas["tcp_23"], konektivitas["tcp_80"],
                           konektivitas["ping"], konektivitas["catatan"]))
        if not result["mac"]:
            # Deteksi MAC dari ARP sistem SEBELUM koneksi Telnet,
            # diprioritaskan dari interface terpilih. Informasi/
            # identitas saja, tidak pernah jadi password.
            try:
                mac_info = self._detect_mac(
                    ip, interface_ip=result["ip_komputer"])
            except TypeError:
                mac_info = self._detect_mac(ip)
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
        # 3. Koneksi + login Telnet lewat jaringan terpilih
        # (binding source address = IP komputer interface terpilih
        # bila valid; bila binding gagal, laporkan lalu coba tanpa
        # binding — konfigurasi jaringan tidak diubah).
        client = self._make_client(ip, source_address)
        try:
            banner = client.connect()
            login_resp = client.login(username, password)
        except TelnetError as e:
            if source_address and "Binding source address" in str(e):
                self._step(steps, "binding_interface", "GAGAL",
                           str(e) + " Mencoba tanpa binding.")
                source_address = None
                client = self._make_client(ip, None)
                try:
                    banner = client.connect()
                    login_resp = client.login(username, password)
                except TelnetError as e2:
                    result["alasan"] = str(e2)
                    self._step(steps, "koneksi_telnet", "GAGAL", str(e2))
                    return result
            else:
                result["alasan"] = str(e)
                self._step(steps, "koneksi_telnet", "GAGAL", str(e))
                return result
        self._step(steps, "koneksi_telnet", "OK",
                   "terhubung ke %s dari IP komputer %s (interface %s) "
                   "dan login terkirim; keberhasilan dinilai dari "
                   "respons perangkat" % (
                       ip, source_address or "default",
                       result["interface_terpilih"] or "-"))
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
        # 9. Putus + sambung ulang untuk verifikasi (jaringan sama)
        client2 = self._make_client(ip, source_address)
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
    ap.add_argument("--method", choices=list(METHODS), default="lan",
                    help="Metode koneksi: lan (Ethernet, prioritas "
                         "interface kabel) atau wireless (Wi-Fi, "
                         "prioritas interface nirkabel). Konfigurasi "
                         "jaringan komputer tidak diubah.")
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
        confirm=args.confirm, method=args.method)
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
