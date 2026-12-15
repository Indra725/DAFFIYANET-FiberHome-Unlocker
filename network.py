"""Deteksi interface jaringan komputer untuk pilihan LAN/WIRELESS.

Hanya MEMBACA keadaan jaringan sistem (Windows `ipconfig`, Linux
`ip addr`) dan memeriksa konektivitas ke ONT (TCP 23/80 + ping
sistem bila tersedia). Modul ini TIDAK mengubah konfigurasi jaringan
komputer dalam bentuk apa pun: tidak ada perintah set IP, route,
adapter, atau Wi-Fi. Pilihan LAN/WIRELESS hanya menentukan interface
mana yang diprioritaskan (deteksi MAC ARP + binding source address
Telnet bila IP interface itu valid).
"""
import ipaddress
import re
import socket
import subprocess
import sys

METHODS = ("lan", "wireless")
METHOD_LABEL = {"lan": "LAN (Ethernet)", "wireless": "WIRELESS (Wi-Fi)"}

_WIRELESS_HINTS = ("wi-fi", "wifi", "wireless", "wlan", "802.11")
_LAN_HINTS = ("ethernet", "eth", "enp", "eno", "ens", "lan")
_VIRTUAL_HINTS = ("virtual", "vethernet", "vmware", "virtualbox",
                  "hyper-v", "docker", "veth", "bridge", "tap", "tun",
                  "loopback", "bluetooth", "tailscale", "zerotier")


def classify_interface(name, description=""):
    """Klasifikasikan interface: 'lan', 'wireless', atau 'unknown'.

    Berdasarkan nama/deskripsi apa adanya. Interface virtual dikenali
    lebih dulu supaya tidak diprioritaskan sebagai LAN/Wi-Fi fisik.
    """
    text = ((name or "") + " " + (description or "")).lower()
    if any(h in text for h in _VIRTUAL_HINTS):
        return "unknown"
    if any(h in text for h in _WIRELESS_HINTS):
        return "wireless"
    # Nama Linux: wlan0/wlp3s0 = Wi-Fi, eth0/enp0s3/eno1 = Ethernet.
    base = (name or "").lower()
    if re.match(r"^(wlan|wlp|wlx)", base):
        return "wireless"
    if re.match(r"^(eth|enp|eno|ens|enx)", base):
        return "lan"
    if any(h in text for h in _LAN_HINTS):
        return "lan"
    return "unknown"


def _is_usable_ipv4(ip):
    try:
        addr = ipaddress.IPv4Address(ip)
    except ValueError:
        return False
    # APIPA/link-local dan loopback bukan jalur ke ONT.
    return not (addr.is_link_local or addr.is_loopback
                or addr.is_unspecified or addr.is_multicast)


def _iface(name, description="", ipv4=None, gateway=None, media_up=True):
    ipv4 = [ip for ip in (ipv4 or []) if _is_usable_ipv4(ip)]
    return {
        "name": name,
        "description": description or "",
        "kind": classify_interface(name, description),
        "ipv4": ipv4,
        "gateway": gateway,
        "active": bool(media_up and ipv4),
    }


def parse_ipconfig(text):
    """Parse output `ipconfig` Windows menjadi daftar interface."""
    interfaces = []
    current = None

    def flush():
        if current is not None:
            interfaces.append(_iface(
                current["name"], current.get("description", ""),
                current.get("ipv4", []), current.get("gateway"),
                media_up=not current.get("disconnected", False)))

    for raw in (text or "").splitlines():
        line = raw.rstrip()
        m = re.match(r"^(\S.*?) adapter (.+?):\s*$", line)
        if m:
            flush()
            # "Ethernet adapter Ethernet:" / "Wireless LAN adapter Wi-Fi:"
            current = {"name": m.group(2).strip(),
                       "description": m.group(1).strip(),
                       "ipv4": [], "gateway": None,
                       "disconnected": False}
            continue
        if current is None:
            continue
        low = line.lower()
        if "media disconnected" in low:
            current["disconnected"] = True
        m = re.search(r"ipv4 address[^:]*:\s*([\d.]+)", low)
        if m:
            current["ipv4"].append(m.group(1))
            continue
        m = re.search(r"default gateway[^:]*:\s*([\d.]+)", low)
        if m:
            current["gateway"] = m.group(1)
    flush()
    return interfaces


def parse_ip_addr(text):
    """Parse output `ip addr` Linux menjadi daftar interface."""
    interfaces = []
    current = None

    def flush():
        if current is not None and current["name"] != "lo":
            interfaces.append(_iface(
                current["name"], "", current.get("ipv4", []),
                media_up=current.get("up", False)))

    for raw in (text or "").splitlines():
        m = re.match(r"^\d+:\s+([^:@\s]+)(?:@\S+)?:\s+<([^>]*)>", raw)
        if m:
            flush()
            flags = m.group(2)
            current = {"name": m.group(1), "ipv4": [],
                       "up": "UP" in flags.split(",")}
            continue
        if current is None:
            continue
        m = re.match(r"^\s+inet\s+([\d.]+)/\d+", raw)
        if m:
            current["ipv4"].append(m.group(1))
    flush()
    return interfaces


def detect_interfaces(runner=None, platform=None):
    """Baca interface aktif dari sistem. runner(cmd)->stdout untuk test.

    Mengembalikan daftar interface (termasuk yang tidak aktif, supaya
    GUI bisa menampilkannya apa adanya). Kegagalan perintah sistem
    menghasilkan daftar kosong, bukan tebakan.
    """
    platform = platform if platform is not None else sys.platform
    runner = runner or (lambda cmd: subprocess.run(
        cmd, capture_output=True, text=True, timeout=10).stdout)
    if platform.startswith("win"):
        cmd, parser = ["ipconfig"], parse_ipconfig
    else:
        cmd, parser = ["ip", "addr"], parse_ip_addr
    try:
        out = runner(cmd)
    except Exception:
        return []
    return parser(out)


def _same_subnet(ip_a, ip_b):
    """True bila dua IPv4 satu /24 (perkiraan LAN yang sama)."""
    try:
        a = ipaddress.IPv4Address(ip_a)
        b = ipaddress.IPv4Address(ip_b)
    except ValueError:
        return False
    return ipaddress.IPv4Network(a, strict=False).supernet(
        new_prefix=24) == ipaddress.IPv4Network(b, strict=False).supernet(
        new_prefix=24)


def choose_interface(interfaces, method, ont_ip=None):
    """Pilih interface sesuai metode. Prioritas:
    1. aktif + jenis sesuai pilihan + satu subnet /24 dengan ONT
    2. aktif + jenis sesuai pilihan
    3. aktif jenis lain satu subnet dengan ONT (dilaporkan sebagai
       fallback, konfigurasi jaringan tidak diubah)
    4. aktif apa pun
    Mengembalikan dict {interface, ip_komputer, sesuai_pilihan, catatan}
    atau interface=None bila tidak ada interface aktif.
    """
    if method not in METHODS:
        raise ValueError("Metode koneksi tidak dikenal: %r "
                         "(pilih lan/wireless)" % (method,))
    active = [i for i in (interfaces or []) if i.get("active")]
    if not active:
        return {"interface": None, "ip_komputer": None,
                "sesuai_pilihan": False,
                "catatan": "Tidak ada interface jaringan aktif terbaca "
                           "dari sistem."}

    def score(iface):
        kind_match = iface.get("kind") == method
        subnet = bool(ont_ip and any(
            _same_subnet(ip, ont_ip) for ip in iface.get("ipv4", [])))
        return (kind_match and subnet, kind_match, subnet)

    ranked = sorted(active, key=score, reverse=True)
    chosen = ranked[0]
    sesuai = chosen.get("kind") == method
    # IP komputer: utamakan yang satu subnet dengan ONT.
    ips = chosen.get("ipv4", [])
    ip_komputer = next(
        (ip for ip in ips if ont_ip and _same_subnet(ip, ont_ip)),
        ips[0] if ips else None)
    if sesuai:
        catatan = "Interface %s diprioritaskan untuk metode %s." % (
            chosen["name"], METHOD_LABEL[method])
    else:
        catatan = ("Tidak ada interface %s aktif; memakai %s (%s) "
                   "sebagai fallback tanpa mengubah konfigurasi "
                   "jaringan komputer." % (
                       METHOD_LABEL[method], chosen["name"],
                       chosen.get("kind", "unknown")))
    return {"interface": chosen, "ip_komputer": ip_komputer,
            "sesuai_pilihan": sesuai, "catatan": catatan}


def _ping_once(ip, runner=None, platform=None):
    platform = platform if platform is not None else sys.platform
    if platform.startswith("win"):
        cmd = ["ping", "-n", "1", "-w", "1000", ip]
    else:
        cmd = ["ping", "-c", "1", "-W", "1", ip]
    runner = runner or (lambda c: subprocess.run(
        c, capture_output=True, text=True, timeout=5).returncode)
    try:
        return runner(cmd) == 0
    except Exception:
        return None  # ping tidak tersedia; bukan bukti ONT mati


def check_connectivity(ont_ip, connector=None, ping_runner=None,
                       platform=None, source_address=None):
    """Periksa konektivitas ke ONT tanpa mengubah jaringan komputer.

    TCP 23 (Telnet) dan 80 (Web UI), plus ping sistem bila tersedia.
    connector(host, port, timeout) untuk test; source_address dipakai
    sebagai binding bila diberikan dan valid.
    """
    def default_connector(host, port, timeout):
        kw = {}
        if source_address and _is_usable_ipv4(source_address):
            kw["source_address"] = (source_address, 0)
        return socket.create_connection((host, port), timeout=timeout, **kw)

    connector = connector or default_connector
    result = {"ip_ont": ont_ip, "tcp_23": False, "tcp_80": False,
              "ping": None, "terhubung": False, "catatan": ""}
    for port, key in ((23, "tcp_23"), (80, "tcp_80")):
        try:
            s = connector(ont_ip, port, 2)
            s.close()
            result[key] = True
        except OSError:
            result[key] = False
    result["ping"] = _ping_once(ont_ip, runner=ping_runner,
                                platform=platform)
    result["terhubung"] = bool(result["tcp_23"] or result["tcp_80"]
                               or result["ping"])
    if result["tcp_23"]:
        result["catatan"] = "ONT menjawab di port Telnet 23."
    elif result["terhubung"]:
        result["catatan"] = ("ONT terjangkau, tetapi port Telnet 23 "
                             "tertutup (cek ACL Settings ONT).")
    else:
        result["catatan"] = ("ONT tidak menjawab TCP 23/80 maupun ping. "
                             "Cek kabel/Wi-Fi dan IP ONT; konfigurasi "
                             "jaringan komputer tidak diubah.")
    return result
