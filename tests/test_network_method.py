"""Test pilihan metode koneksi LAN/WIRELESS menu UNLOCK IDN_XL."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from network import (check_connectivity, choose_interface,
                     classify_interface, detect_interfaces,
                     parse_ip_addr, parse_ipconfig)
from executor import build_command
from fiberhome import parse_arp_table
from telnet_runner import UnlockRunner

ROOT = pathlib.Path(__file__).resolve().parents[1]

IPCONFIG = """
Windows IP Configuration


Ethernet adapter Ethernet:

   Connection-specific DNS Suffix  . :
   IPv4 Address. . . . . . . . . . . : 192.168.1.10
   Subnet Mask . . . . . . . . . . . : 255.255.255.0
   Default Gateway . . . . . . . . . : 192.168.1.1

Wireless LAN adapter Wi-Fi:

   Connection-specific DNS Suffix  . :
   IPv4 Address. . . . . . . . . . . : 192.168.1.20
   Subnet Mask . . . . . . . . . . . : 255.255.255.0
   Default Gateway . . . . . . . . . : 192.168.1.1

Ethernet adapter Ethernet 2:

   Media State . . . . . . . . . . . : Media disconnected
   Connection-specific DNS Suffix  . :

Ethernet adapter vEthernet (WSL):

   IPv4 Address. . . . . . . . . . . : 172.28.0.1
"""

IP_ADDR = """1: lo: <LOOPBACK,UP,LOWER_UP> mtu 65536 state UNKNOWN
    inet 127.0.0.1/8 scope host lo
2: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 state UP
    inet 192.168.1.10/24 brd 192.168.1.255 scope global eth0
3: wlan0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 state UP
    inet 192.168.1.20/24 brd 192.168.1.255 scope global wlan0
4: docker0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 state UP
    inet 172.17.0.1/16 scope global docker0
5: eth1: <BROADCAST,MULTICAST> mtu 1500 state DOWN
    inet 192.168.1.30/24 scope global eth1
"""


def test_parse_ipconfig_klasifikasi_dan_aktif():
    ifaces = {i["name"]: i for i in parse_ipconfig(IPCONFIG)}
    assert ifaces["Ethernet"]["kind"] == "lan"
    assert ifaces["Ethernet"]["ipv4"] == ["192.168.1.10"]
    assert ifaces["Ethernet"]["active"] is True
    assert ifaces["Wi-Fi"]["kind"] == "wireless"
    assert ifaces["Wi-Fi"]["ipv4"] == ["192.168.1.20"]
    assert ifaces["Ethernet 2"]["active"] is False
    assert ifaces["vEthernet (WSL)"]["kind"] == "unknown"


def test_parse_ip_addr_klasifikasi_dan_aktif():
    ifaces = {i["name"]: i for i in parse_ip_addr(IP_ADDR)}
    assert "lo" not in ifaces
    assert ifaces["eth0"]["kind"] == "lan" and ifaces["eth0"]["active"]
    assert ifaces["wlan0"]["kind"] == "wireless"
    assert ifaces["wlan0"]["ipv4"] == ["192.168.1.20"]
    assert ifaces["docker0"]["kind"] == "unknown"
    assert ifaces["eth1"]["active"] is False  # state DOWN


def test_choose_interface_lan_vs_wireless():
    for parser, text in ((parse_ipconfig, IPCONFIG),
                         (parse_ip_addr, IP_ADDR)):
        ifaces = parser(text)
        lan = choose_interface(ifaces, "lan", ont_ip="192.168.1.1")
        wifi = choose_interface(ifaces, "wireless", ont_ip="192.168.1.1")
        assert lan["interface"]["kind"] == "lan"
        assert lan["ip_komputer"] == "192.168.1.10"
        assert lan["sesuai_pilihan"] is True
        assert wifi["interface"]["kind"] == "wireless"
        assert wifi["ip_komputer"] == "192.168.1.20"
        assert wifi["sesuai_pilihan"] is True


def test_choose_interface_fallback_tanpa_ubah_jaringan():
    ifaces = [i for i in parse_ipconfig(IPCONFIG)
              if i["name"] == "Ethernet"]
    r = choose_interface(ifaces, "wireless", ont_ip="192.168.1.1")
    assert r["interface"]["name"] == "Ethernet"
    assert r["sesuai_pilihan"] is False
    assert "tanpa mengubah konfigurasi" in r["catatan"]
    kosong = choose_interface([], "lan", ont_ip="192.168.1.1")
    assert kosong["interface"] is None and kosong["ip_komputer"] is None
    try:
        choose_interface(ifaces, "bluetooth"); assert False
    except ValueError:
        pass


def test_detect_interfaces_runner_injeksi():
    win = detect_interfaces(runner=lambda cmd: IPCONFIG, platform="win32")
    assert any(i["name"] == "Wi-Fi" for i in win)
    lin = detect_interfaces(runner=lambda cmd: IP_ADDR, platform="linux")
    assert any(i["name"] == "eth0" for i in lin)
    def gagal(cmd):
        raise OSError("tidak ada")
    assert detect_interfaces(runner=gagal, platform="linux") == []


def test_konektivitas_mock_kedua_port_dan_ping():
    class Sock:
        def close(self): pass
    def connector(host, port, timeout):
        if port == 23:
            return Sock()
        raise OSError("tertutup")
    r = check_connectivity("192.168.1.1", connector=connector,
                           ping_runner=lambda cmd: 0, platform="linux")
    assert r["tcp_23"] is True and r["tcp_80"] is False
    assert r["ping"] is True and r["terhubung"] is True
    mati = check_connectivity(
        "192.168.1.1",
        connector=lambda h, p, t: (_ for _ in ()).throw(OSError("x")),
        ping_runner=lambda cmd: 1, platform="win32")
    assert mati["terhubung"] is False
    assert "tidak diubah" in mati["catatan"]


def test_executor_meneruskan_method_ke_bat():
    for method in ("lan", "wireless"):
        cmd, _ = build_command("192.168.1.1", username="admin",
                               platform="win32", method=method)
        assert cmd[2].endswith("unlock_idn_xl.bat")
        assert "--method" in cmd
        assert cmd[cmd.index("--method") + 1] == method
    try:
        build_command("192.168.1.1", username="a", method="usb")
        assert False
    except ValueError:
        pass


def test_arp_prioritas_interface_terpilih():
    arp = """
Interface: 192.168.1.20 --- 0x10
  Internet Address      Physical Address      Type
  192.168.1.1           11-22-33-44-55-66     dynamic

Interface: 192.168.1.10 --- 0x6
  Internet Address      Physical Address      Type
  192.168.1.1           aa-bb-cc-dd-ee-ff     dynamic
"""
    assert parse_arp_table(arp, "192.168.1.1",
                           interface_ip="192.168.1.10") == "AA:BB:CC:DD:EE:FF"
    assert parse_arp_table(arp, "192.168.1.1",
                           interface_ip="192.168.1.20") == "11:22:33:44:55:66"


class FakeClient:
    def __init__(self, source=None):
        self.source = source; self.sent = []; self.closed = False
    def connect(self): return "FiberHome HG6145D2 RP4742 IDN_TELKOM login: "
    def login(self, u, p): return "Welcome"
    def send_line(self, line): self.sent.append(line)
    def read_available(self): return "ok"
    def close(self): self.closed = True


def _runner_uji(dibuat):
    def factory(ip, source=None):
        client = FakeClient(source)
        dibuat.append(client)
        return client
    return UnlockRunner(
        client_factory=factory,
        connectivity_checker=lambda ip, source_address=None: {
            "ip_ont": ip, "tcp_23": True, "tcp_80": True,
            "ping": True, "terhubung": True,
            "catatan": "uji", "source": source_address},
        mac_detector=lambda ip, interface_ip=None: {
            "mac": "AA:BB:CC:DD:EE:FF",
            "mac_6_digit_terakhir": "DDEEFF", "sumber": "uji",
            "catatan": "uji", "interface_ip": interface_ip})


def test_runner_metode_lan_dan_wireless_binding():
    ifaces = parse_ipconfig(IPCONFIG)
    for method, ip_komputer in (("lan", "192.168.1.10"),
                                ("wireless", "192.168.1.20")):
        dibuat = []
        r = _runner_uji(dibuat).run(
            ip="192.168.1.1", username="admin", password="rahasia123",
            confirm=True, method=method, interfaces=ifaces)
        assert r["status"] == "NEEDS_VALIDATION"
        assert r["perintah_dikirim"] == []
        assert r["metode_koneksi"] == method
        assert r["ip_komputer"] == ip_komputer
        assert r["interface_terpilih"] in ("Ethernet", "Wi-Fi")
        assert r["konektivitas"]["terhubung"] is True
        # Telnet di-binding ke IP komputer interface terpilih.
        assert dibuat[0].source == ip_komputer
        langkah = {s["langkah"]: s for s in r["langkah"]}
        assert langkah["metode_koneksi"]["status"] == "OK"
        assert ip_komputer in langkah["metode_koneksi"]["detail"]
        assert "192.168.1.1" in langkah["metode_koneksi"]["detail"]
        assert langkah["konektivitas_ont"]["status"] == "OK"
        assert "rahasia123" not in str(r)


def test_runner_binding_gagal_fallback_tanpa_binding():
    from telnet_client import TelnetError
    class BindGagal(FakeClient):
        def connect(self):
            raise TelnetError("Binding source address 192.168.1.10 "
                              "(interface terpilih) gagal: uji")
    dibuat = []
    def factory(ip, source=None):
        client = BindGagal(source) if source else FakeClient(source)
        dibuat.append(client)
        return client
    runner = UnlockRunner(
        client_factory=factory,
        connectivity_checker=lambda ip, source_address=None: {
            "ip_ont": ip, "tcp_23": True, "tcp_80": False,
            "ping": True, "terhubung": True, "catatan": "uji"},
        mac_detector=lambda ip, interface_ip=None: {
            "mac": None, "mac_6_digit_terakhir": None,
            "sumber": None, "catatan": "uji"})
    r = runner.run(ip="192.168.1.1", username="admin",
                   password="rahasia123", confirm=True, method="lan",
                   interfaces=parse_ipconfig(IPCONFIG))
    assert r["status"] == "NEEDS_VALIDATION"
    assert [c.source for c in dibuat] == ["192.168.1.10", None]
    langkah = {s["langkah"]: s for s in r["langkah"]}
    assert langkah["binding_interface"]["status"] == "GAGAL"


def test_gui_dan_bat_pilihan_metode():
    gui = (ROOT / "gui.py").read_text(encoding="utf-8")
    assert "LAN (Ethernet)" in gui and "WIRELESS (Wi-Fi)" in gui
    assert "Radiobutton" in gui and "method=method" in gui
    assert "DETEKSI INTERFACE" in gui
    bat = (ROOT / "unlock_idn_xl.bat").read_text(encoding="utf-8")
    assert "--method lan" in bat and "--method wireless" in bat
    assert classify_interface("Wi-Fi") == "wireless"
    assert classify_interface("Ethernet") == "lan"
