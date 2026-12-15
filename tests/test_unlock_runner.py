import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from telnet_runner import (UnlockRunner, load_unlock_profiles,
                           find_unlock_profile, profile_is_executable,
                           normalize_mac)
from logger import get_logger

ROOT = pathlib.Path(__file__).resolve().parents[1]

class FakeClient:
    """Klien Telnet palsu: mencatat send_line, banner tetap."""
    def __init__(self, banner="FiberHome HG6145D2 RP4742 IDN_TELKOM login: ",
                 login_resp="Welcome"):
        self.banner = banner; self.login_resp = login_resp
        self.sent = []; self.logins = []; self.closed = False
    def connect(self): return self.banner
    def login(self, u, p):
        self.logins.append((u, p)); return self.login_resp
    def send_line(self, line): self.sent.append(line)
    def read_available(self): return "ok"
    def close(self): self.closed = True

def test_profil_semua_gated():
    profiles = load_unlock_profiles()
    keys = {(p["model"], p["firmware_version"]) for p in profiles}
    assert ("HG6145D2", "RP4742") in keys
    assert ("HG6145F1", "RP4307") in keys
    assert ("HG6145F1", "RP4423") in keys
    assert any(p["model"] == "HG6145X6" for p in profiles)
    for p in profiles:
        assert p["status"] == "NEEDS_VALIDATION"
        assert p["dokumentasi_resmi"] is None
        assert p["perintah_perubahan"] == []
        assert p["perintah_simpan"] == []
        ok, reason = profile_is_executable(p)
        assert ok is False and reason
    assert find_unlock_profile("HG6145D2", "RP4742") is not None
    assert find_unlock_profile("HG6145D2", "RP9999") is None
    assert find_unlock_profile(None, "RP4742") is None

def test_runner_berhenti_tanpa_command():
    fake = FakeClient()
    r = UnlockRunner(client_factory=lambda ip: fake).run(
        ip="192.168.1.1", mac="aa-bb-cc-dd-ee-ff",
        username="admin", password="rahasia123", confirm=True)
    assert r["status"] == "NEEDS_VALIDATION"
    assert r["perintah_dikirim"] == []
    assert fake.sent == []            # tidak ada command dikirim
    assert r["permanen"] is False
    assert r["model_terdeteksi"] == "HG6145D2"
    assert r["firmware_terdeteksi"] == "RP4742"
    assert r["preconfig_terdeteksi"] == "IDN_TELKOM"
    assert r["mac"] == "AA:BB:CC:DD:EE:FF"
    assert fake.closed

def test_runner_password_tidak_di_log_dan_hasil():
    lines = []
    logger = get_logger("test-unlock-redact", callback=lines.append)
    fake = FakeClient()
    r = UnlockRunner(client_factory=lambda ip: fake, logger=logger).run(
        ip="192.168.1.1", username="admin", password="rahasia123",
        confirm=True)
    assert "rahasia123" not in str(r)
    assert all("rahasia123" not in ln for ln in lines)

def test_runner_tanpa_kredensial_gagal_tanpa_koneksi():
    dibuat = []
    def factory(ip):
        dibuat.append(ip); return FakeClient()
    r = UnlockRunner(client_factory=factory).run(
        ip="192.168.1.1", username="", password="", confirm=True)
    assert r["status"] == "GAGAL"
    assert dibuat == []               # tidak mencoba koneksi/menebak password
    assert r["perintah_dikirim"] == []

def test_runner_mac_tidak_valid():
    try:
        normalize_mac("bukan-mac"); assert False
    except ValueError:
        pass
    assert normalize_mac("aa:bb:cc:dd:ee:ff") == "AA:BB:CC:DD:EE:FF"
    r = UnlockRunner(client_factory=lambda ip: FakeClient()).run(
        ip="192.168.1.1", mac="xyz", username="a", password="b")
    assert r["status"] == "GAGAL"

def test_runner_backup_config_lokal(tmp_path):
    cfg = tmp_path / "usrconfig_conf.bin"; cfg.write_bytes(b"config")
    fake = FakeClient()
    r = UnlockRunner(client_factory=lambda ip: fake).run(
        ip="192.168.1.1", username="admin", password="rahasia123",
        config_path=cfg, backup_dir=tmp_path / "backups", confirm=True)
    assert r["status"] == "NEEDS_VALIDATION"
    assert r["backup"] and pathlib.Path(r["backup"]).exists()

def test_mekanisme_profil_terverifikasi_sambung_ulang():
    """Mekanisme eksekusi+verifikasi hanya jalan untuk profil
    SUPPORTED_VERIFIED berdokumentasi. Perintah di sini string uji,
    bukan perintah perangkat nyata."""
    profile = {"model": "HG6145D2", "firmware_version": "RP4742",
               "status": "SUPPORTED_VERIFIED",
               "dokumentasi_resmi": "Dokumen resmi uji (test saja)",
               "perintah_perubahan": ["CMD_UJI_UBAH"],
               "perintah_simpan": ["CMD_UJI_SIMPAN"],
               "perintah_verifikasi": []}
    clients = [FakeClient(),
               FakeClient(banner="FiberHome HG6145D2 RP4742 IDN_XL login: ")]
    r = UnlockRunner(client_factory=lambda ip: clients.pop(0)).run(
        ip="192.168.1.1", username="admin", password="rahasia123",
        confirm=True, profiles=[profile])
    assert r["status"] == "BERHASIL" and r["permanen"] is True
    assert r["perintah_dikirim"] == ["CMD_UJI_UBAH", "CMD_UJI_SIMPAN"]
    # Tanpa konfirmasi: tidak eksekusi walau profil terverifikasi.
    fake = FakeClient()
    r2 = UnlockRunner(client_factory=lambda ip: fake).run(
        ip="192.168.1.1", username="admin", password="rahasia123",
        confirm=False, profiles=[profile])
    assert r2["status"] == "NEEDS_CONFIRMATION" and fake.sent == []
    # Sambung ulang tidak menunjukkan IDN_XL: tidak diklaim permanen.
    clients = [FakeClient(), FakeClient()]
    r3 = UnlockRunner(client_factory=lambda ip: clients.pop(0)).run(
        ip="192.168.1.1", username="admin", password="rahasia123",
        confirm=True, profiles=[profile])
    assert r3["status"] == "GAGAL_TIDAK_TERVERIFIKASI"
    assert r3["permanen"] is False

def test_bat_ada_dan_aman():
    bat = ROOT / "unlock_idn_xl.bat"
    assert bat.is_file()
    text = bat.read_text(encoding="utf-8", errors="replace")
    assert "telnet_runner.py" in text
    assert "NEEDS_VALIDATION" in text
    # Tidak ada pola password turunan MAC di seluruh proyek.
    for f in ROOT.rglob("*"):
        if f.is_file() and "__pycache__" not in str(f) \
                and f.suffix in (".py", ".bat", ".json", ".md"):
            assert ("Fh" + "@") not in f.read_text(encoding="utf-8", errors="replace"), f
