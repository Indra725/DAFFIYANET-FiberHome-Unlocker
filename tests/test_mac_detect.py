import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from fiberhome import parse_arp_table, detect_mac, mac_last6, normalize_mac_text

ARP_WINDOWS = """Interface: 192.168.1.10 --- 0x5
  Internet Address      Physical Address      Type
  192.168.1.1           aa-bb-cc-dd-ee-ff     dynamic
  192.168.1.255         ff-ff-ff-ff-ff-ff     static
  224.0.0.22            01-00-5e-00-00-16     static
"""
ARP_LINUX_IPNEIGH = """192.168.1.1 dev eth0 lladdr AA:BB:CC:DD:EE:FF REACHABLE
192.168.1.50 dev eth0 lladdr 11:22:33:44:55:66 STALE
"""
ARP_LINUX_ARP_N = """Address                  HWtype  HWaddress           Flags Mask            Iface
192.168.1.1              ether   aa:bb:cc:dd:ee:ff   C                     eth0
"""

def test_parse_arp_windows():
    assert parse_arp_table(ARP_WINDOWS, "192.168.1.1") == "AA:BB:CC:DD:EE:FF"

def test_parse_arp_linux():
    assert parse_arp_table(ARP_LINUX_IPNEIGH, "192.168.1.1") == "AA:BB:CC:DD:EE:FF"
    assert parse_arp_table(ARP_LINUX_ARP_N, "192.168.1.1") == "AA:BB:CC:DD:EE:FF"
    assert parse_arp_table(ARP_LINUX_IPNEIGH, "192.168.1.50") == "11:22:33:44:55:66"

def test_parse_arp_tidak_ada_dan_ip_mirip():
    assert parse_arp_table(ARP_WINDOWS, "192.168.1.2") is None
    # IP mirip tidak boleh tertukar: 192.168.1.1 vs 192.168.1.10/100
    assert parse_arp_table(ARP_WINDOWS, "192.168.1.10") is None
    assert parse_arp_table("", "192.168.1.1") is None
    assert parse_arp_table(ARP_WINDOWS, "") is None

def test_mac_6_digit_terakhir():
    assert mac_last6("AA:BB:CC:DD:EE:FF") == "DDEEFF"
    assert mac_last6("aa-bb-cc-dd-ee-ff") == "DDEEFF"
    assert mac_last6("bukan mac") is None
    assert normalize_mac_text("aa-bb-cc-dd-ee-ff") == "AA:BB:CC:DD:EE:FF"

def test_detect_mac_dari_runner():
    r = detect_mac("192.168.1.1", runner=lambda cmd: ARP_WINDOWS)
    assert r["mac"] == "AA:BB:CC:DD:EE:FF"
    assert r["mac_6_digit_terakhir"] == "DDEEFF"
    assert "bukan password" in r["catatan"]

def test_detect_mac_belum_di_arp():
    r = detect_mac("192.168.1.1", runner=lambda cmd: "kosong")
    assert r["mac"] is None and r["mac_6_digit_terakhir"] is None
    assert "satu LAN" in r["catatan"]
    def boom(cmd): raise OSError("arp tidak ada")
    r = detect_mac("192.168.1.1", runner=boom)
    assert r["mac"] is None
