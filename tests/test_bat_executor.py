"""Test integrasi BAT executor tombol UNLOCK IDN_XL (mock subprocess)."""
import io
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from executor import build_command, run_unlock_executor, status_from_exit_code

PW = "sandi-rahasia-uji"


class FakeStdin:
    def __init__(self):
        self.data = ""
    def write(self, s):
        self.data += s
    def close(self):
        pass


class FakeProc:
    def __init__(self, lines, rc):
        self.stdout = io.StringIO("".join(l + "\n" for l in lines))
        self.stdin = FakeStdin()
        self._rc = rc

    def wait(self):
        return self._rc


def test_windows_command_memakai_bat_tanpa_password():
    cmd, catatan = build_command("192.168.1.1", mac="AA:BB:CC:DD:EE:FF",
                                 username="admin", platform="win32")
    assert cmd[:2] == ["cmd.exe", "/c"]
    assert cmd[2].endswith("unlock_idn_xl.bat")
    assert "--ip" in cmd and "192.168.1.1" in cmd
    assert "--mac" in cmd and "AA:BB:CC:DD:EE:FF" in cmd
    assert "--username" in cmd and "admin" in cmd
    assert "--password-stdin" in cmd
    assert PW not in " ".join(cmd)
    assert "unlock_idn_xl.bat" in catatan


def test_non_windows_fallback_runner_dengan_catatan():
    cmd, catatan = build_command("192.168.1.1", username="admin",
                                 platform="linux")
    assert cmd[1].endswith("telnet_runner.py")
    assert "bukan Windows" in catatan


def test_log_terstream_password_lewat_stdin_bukan_argumen_log():
    seen = {}
    lines_out = []

    def factory(cmd, **kw):
        seen["cmd"] = cmd
        seen["kw"] = kw
        proc = FakeProc(["[UNLOCK IDN_XL] deteksi_input: OK",
                         "STATUS AKHIR: NEEDS_VALIDATION | permanen: False"],
                        rc=2)
        seen["proc"] = proc
        return proc

    r = run_unlock_executor(ip="192.168.1.1", mac=None, username="admin",
                            password=PW, on_line=lines_out.append,
                            popen_factory=factory, platform="win32")
    assert r["status"] == "NEEDS_VALIDATION"
    assert r["exit_code"] == 2
    # password hanya di stdin, tidak di argumen, tidak di log
    assert seen["proc"].stdin.data == PW + "\n"
    assert PW not in " ".join(seen["cmd"])
    assert all(PW not in l for l in lines_out)
    assert all(PW not in l for l in r["baris_log"])
    # log subprocess ter-stream ke callback
    assert any("STATUS AKHIR: NEEDS_VALIDATION" in l for l in lines_out)
    assert seen["kw"]["env"]["DAFFIYANET_NO_PAUSE"] == "1"


def test_password_di_output_subprocess_diredaksi():
    def factory(cmd, **kw):
        return FakeProc(["bocor " + PW + " di output"], rc=1)
    r = run_unlock_executor(ip="192.168.1.1", username="admin",
                            password=PW, popen_factory=factory,
                            platform="linux")
    assert r["status"] == "GAGAL"
    assert all(PW not in l for l in r["baris_log"])
    assert any("***" in l for l in r["baris_log"])


def test_status_dari_exit_code():
    assert status_from_exit_code(0) == "BERHASIL"
    assert status_from_exit_code(2) == "NEEDS_VALIDATION"
    assert status_from_exit_code(1) == "GAGAL"


def test_gui_handler_memanggil_executor_bukan_runner_langsung():
    gui = (pathlib.Path(__file__).resolve().parent.parent / "gui.py").read_text()
    assert "run_unlock_executor" in gui
    assert "UnlockRunner(" not in gui


def test_bat_tidak_pause_saat_dari_gui_dan_unbuffered():
    bat = (pathlib.Path(__file__).resolve().parent.parent /
           "unlock_idn_xl.bat").read_text()
    assert "DAFFIYANET_NO_PAUSE" in bat
    assert "python -u telnet_runner.py %*" in bat
    assert PW not in bat
