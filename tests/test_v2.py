import pathlib, sys, socket
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from compat import load_profiles, find_profile, check_compatibility, FIELDS
from engine import DryRunEngine, detect_from_banner, validate_plan
from telnet_client import TelnetClient, TelnetError

def test_database_profiles():
    profiles=load_profiles()
    keys={(p["model"],p["firmware_version"]) for p in profiles}
    assert ("HG6145D2","RP4742") in keys
    assert ("HG6145F1","RP4307") in keys
    assert ("HG6145F1","RP4423") in keys
    assert any(p["model"]=="HG6145X6" for p in profiles)
    for p in profiles:
        for f in FIELDS: assert f in p
        assert p["dukungan_idn_xl"]=="NEEDS_VALIDATION"
        assert p["status_pengujian"]=="NOT_TESTED_PHYSICAL"

def test_compatibility_honest():
    assert check_compatibility("HG6145D2","RP4742")["status"]=="NEEDS_VALIDATION"
    assert check_compatibility("HG6145F1","RP9999")["status"]=="UNKNOWN_PROFILE"
    assert check_compatibility(None)["status"]=="UNKNOWN_PROFILE"
    assert find_profile("HG6145F1","RP4307")["hardware_version"]=="WKE2.094.424A01"

def test_detect_model_firmware_preconfig():
    d=detect_from_banner("FiberHome HG6145D2 RP4742 IDN_TELKOM login:")
    assert d["model_terdeteksi"]=="HG6145D2"
    assert d["firmware_terdeteksi"]=="RP4742"
    assert d["preconfig_terdeteksi"]=="IDN_TELKOM"
    d=detect_from_banner("hello")
    assert d["model_terdeteksi"] is None and d["preconfig_terdeteksi"] is None

def test_validate_plan_blocks_unvalidated():
    d=detect_from_banner("HG6145D2 RP4742")
    errors=validate_plan(d,check_compatibility("HG6145D2","RP4742"))
    assert errors and any("NEEDS_VALIDATION" in e for e in errors)

def test_dry_run_needs_confirmation():
    r=DryRunEngine().run("HG6145D2 RP4742",confirm=False)
    assert r["status"]=="NEEDS_CONFIRMATION"
    assert r["perintah_dikirim"]==[]

def test_dry_run_simulation_stops_before_command(tmp_path):
    cfg=tmp_path/"usrconfig_conf.bin"; cfg.write_bytes(b"config")
    eng=DryRunEngine()
    r=eng.run("HG6145F1 RP4307",config_path=cfg,
              backup_dir=tmp_path/"backups",confirm=True)
    assert r["status"]=="NEEDS_VALIDATION"
    assert r["perintah_dikirim"]==[]
    assert r["backup"] and pathlib.Path(r["backup"]).exists()
    names=[s["langkah"] for s in r["langkah"]]
    assert names==["deteksi","kompatibilitas","validasi","backup_otomatis",
                   "konfirmasi","eksekusi","verifikasi","pemulihan"]
    assert eng.history

def test_dry_run_failure_unknown_device():
    r=DryRunEngine().run("banner asing",confirm=True)
    assert r["status"]=="NEEDS_VALIDATION"
    assert r["kompatibilitas"]["status"]=="UNKNOWN_PROFILE"

def test_telnet_friendly_errors():
    def timeout_factory(): raise socket.timeout()
    c=TelnetClient("192.168.1.1",sock_factory=timeout_factory)
    try:
        c.connect(); assert False
    except TelnetError as e:
        assert "timeout" in str(e) and "ACL" in str(e)
    def refused_factory(): raise ConnectionRefusedError()
    c=TelnetClient("192.168.1.1",sock_factory=refused_factory)
    try:
        c.connect(); assert False
    except TelnetError as e:
        assert "menolak" in str(e)

def test_telnet_disconnect_handling():
    class DeadSock:
        def settimeout(self,t): pass
        def recv(self,n): return b"login: "
        def sendall(self,data): raise BrokenPipeError("putus")
        def close(self): pass
    c=TelnetClient("192.168.1.1",sock_factory=lambda: DeadSock())
    c.connect(); assert c.is_connected
    try:
        c.login("admin","rahasia"); assert False
    except TelnetError as e:
        assert "terputus" in str(e)
    assert not c.is_connected
