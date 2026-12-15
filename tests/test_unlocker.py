import pathlib, sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from telnet_client import TelnetClient
from fiberhome import tcp_open, parse_banner
from preconfig import UNLOCK_ENABLED, unlock_idn_xl
import backup as backup_mod
from logger import get_logger
import logging

class FakeSock:
    def __init__(self): self.sent=[]; self.replies=[b"FiberHome HG6145D2 RP4742 login: ",b"Password: ",b"Welcome"]
    def settimeout(self,t): pass
    def recv(self,n): return self.replies.pop(0) if self.replies else b""
    def sendall(self,data): self.sent.append(data)
    def close(self): pass

def test_telnet_login_manual():
    fake=FakeSock()
    c=TelnetClient("192.168.1.1",sock_factory=lambda: fake)
    banner=c.connect()
    assert "HG6145D2" in banner
    c.login("admin","rahasia123")
    assert fake.sent[0]==b"admin\r\n"
    assert fake.sent[1]==b"rahasia123\r\n"

def test_parse_banner_honest():
    info=parse_banner("hello")
    assert info["model_terdeteksi"] is None
    assert info["firmware_terdeteksi"] is None
    info=parse_banner("HG6145F1 RP4307")
    assert info["model_terdeteksi"]=="HG6145F1"
    assert info["firmware_terdeteksi"]=="RP4307"

def test_tcp_open_mock():
    class S:
        def close(self): pass
    assert tcp_open("x",23,connector=lambda h,p,t: S()) is True
    def boom(h,p,t): raise OSError("no")
    assert tcp_open("x",23,connector=boom) is False

def test_unlock_disabled():
    assert UNLOCK_ENABLED is False
    try:
        unlock_idn_xl()
        assert False
    except NotImplementedError as e:
        assert "nonaktif" in str(e)

def test_backup_restore_no_overwrite(tmp_path):
    src=tmp_path/"usrconfig_conf.bin"; src.write_bytes(b"config")
    out=backup_mod.backup_config(src,tmp_path/"backups",model="HG6145D2")
    assert out.exists() and out.read_bytes()==b"config"
    out2=backup_mod.backup_config(src,tmp_path/"backups",model="HG6145D2")
    assert out2!=out  # tidak menimpa backup lama
    dest=tmp_path/"restore.bin"
    backup_mod.prepare_restore(out,dest)
    assert dest.read_bytes()==b"config"
    try:
        backup_mod.prepare_restore(out,dest); assert False
    except FileExistsError:
        pass

def test_password_redacted_in_log():
    lines=[]
    logger=get_logger("test-redact",callback=lines.append)
    logger._redact.add_secret("rahasia123")
    logger.info("login password=rahasia123 selesai")
    assert lines and "rahasia123" not in lines[-1] and "***" in lines[-1]

from inspector import analyze_help_text, inspect_cli, HELP_COMMANDS

HELP_TANPA = """Available commands:
help            show this help
version         show version
exit            logout
"""
HELP_DENGAN = """HG6145D2 RP4742
help            show this help
preconfig       show operator preconfig profile
version         show firmware version
"""

def test_inspector_tanpa_preconfig():
    r = analyze_help_text(HELP_TANPA)
    assert "help" in r["command_tercantum"] and "version" in r["command_tercantum"]
    assert r["kata_kunci_ditemukan"]["preconfig"] is False
    assert "TIDAK DITEMUKAN DI CLI" in r["kesimpulan"]
    assert r["status_idn_xl"] == "NEEDS_VALIDATION"

def test_inspector_dengan_preconfig():
    r = analyze_help_text(HELP_DENGAN)
    assert r["kata_kunci_ditemukan"]["preconfig"] is True
    assert r["baris_preconfig"]
    assert r["model_di_output"] == ["HG6145D2"]
    assert r["firmware_di_output"] == ["RP4742"]
    assert r["status_idn_xl"] == "NEEDS_VALIDATION"

def test_inspector_hanya_help_dan_tanya():
    class FakeClient:
        def __init__(self): self.sent = []
        def send_line(self, line): self.sent.append(line)
        def read_available(self): return HELP_TANPA
    fc = FakeClient()
    r = inspect_cli(fc)
    assert fc.sent == ["help", "?"] == list(HELP_COMMANDS)
    assert r["perintah_dikirim"] == ["help", "?"]

def test_inspector_berhenti_tanpa_respons():
    class FakeClient:
        def __init__(self): self.sent = []
        def send_line(self, line): self.sent.append(line)
        def read_available(self): return ""
    fc = FakeClient()
    r = inspect_cli(fc)
    assert fc.sent == ["help"]
    assert "TIDAK DITEMUKAN DI CLI" in r["kesimpulan"]
