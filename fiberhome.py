"""Deteksi perangkat dari banner/respons Telnet apa adanya.
Tidak mengarang model/firmware: hanya melaporkan teks yang benar-benar
diterima dan kata kunci yang benar-benar ada di teks itu.
"""
import re, socket

KNOWN_MODELS=["HG6145D2","HG6145F1","HG6145X6","HG6245","HG6543C"]
KNOWN_FIRMWARE=re.compile(r"RP\d{4}")

def tcp_open(host, port=23, timeout=5, connector=None):
    connector=connector or (lambda h,p,t: socket.create_connection((h,p),timeout=t))
    try:
        s=connector(host,port,timeout); s.close(); return True
    except OSError:
        return False

def parse_banner(text):
    text=text or ""
    models=[m for m in KNOWN_MODELS if m in text]
    firmware=KNOWN_FIRMWARE.findall(text)
    return {
        "banner": text.strip(),
        "model_terdeteksi": models[0] if models else None,
        "firmware_terdeteksi": firmware[0] if firmware else None,
        "catatan": ("Model/firmware hanya diisi bila teksnya benar-benar "
                    "muncul di respons perangkat."),
    }

# --- Deteksi MAC ONT dari tabel ARP sistem (informasi saja) ---
# MAC dibaca dari ARP untuk IP ONT yang dimasukkan pengguna, sebelum
# koneksi Telnet. MAC hanya ditampilkan sebagai informasi perangkat.
# MAC TIDAK dipakai untuk menurunkan/menebak password dan TIDAK ada
# percobaan login dengan password turunan MAC. Login tetap hanya
# kredensial yang dimasukkan pengguna.
import subprocess, sys

MAC_FULL_RE = re.compile(r"\b([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")

def normalize_mac_text(mac):
    if not mac:
        return None
    m = MAC_FULL_RE.search(mac)
    if not m:
        return None
    return m.group(0).replace("-", ":").upper()

def mac_last6(mac):
    """6 digit hex terakhir MAC, untuk tampilan informasi saja."""
    norm = normalize_mac_text(mac)
    if not norm:
        return None
    return norm.replace(":", "")[-6:]

def parse_arp_table(text, ip, interface_ip=None):
    """Cari MAC untuk IP persis di output ARP (Windows `arp -a`,
    Linux `ip neigh` / `arp -n`). Kembalikan MAC ternormalisasi
    atau None. Baris broadcast/multicast dan MAC nol diabaikan.

    interface_ip: IP komputer pada interface terpilih (LAN/WIRELESS).
    Output `arp -a` Windows berkelompok per interface
    ("Interface: 192.168.1.10 --- 0x..."); entri dari kelompok
    interface itu diprioritaskan."""
    if not text or not ip:
        return None
    ip_re = re.compile(r"(?<![\d.])" + re.escape(ip.strip()) + r"(?![\d.])")
    candidates = []  # (dari_interface_terpilih, mac)
    current_interface_ip = None
    for line in text.splitlines():
        m = re.match(r"\s*Interface:\s*([\d.]+)", line)
        if m:
            current_interface_ip = m.group(1)
            continue
        if not ip_re.search(line):
            continue
        mac = normalize_mac_text(line)
        if not mac:
            continue
        if mac in ("00:00:00:00:00:00", "FF:FF:FF:FF:FF:FF"):
            continue
        if mac.startswith("01:00:5E"):  # multicast IPv4
            continue
        candidates.append(
            (bool(interface_ip
                  and current_interface_ip == interface_ip), mac))
    if not candidates:
        return None
    candidates.sort(key=lambda c: c[0], reverse=True)
    return candidates[0][1]

def _arp_commands():
    if sys.platform.startswith("win"):
        return [["arp", "-a"]]
    return [["ip", "neigh", "show"], ["arp", "-n"]]

def detect_mac(ip, runner=None, interface_ip=None):
    """Baca MAC ONT dari tabel ARP sistem untuk IP tersebut.

    Mengembalikan dict {mac, mac_6_digit_terakhir, sumber, catatan}.
    Batasan: ARP hanya terisi bila ONT satu LAN/subnet dengan komputer
    ini dan pernah berkomunikasi (mis. sesudah ping/buka web UI).
    Bila belum ada, mac=None dan pengguna bisa mengisi manual.
    """
    runner = runner or (lambda cmd: subprocess.run(
        cmd, capture_output=True, text=True, timeout=10).stdout)
    for cmd in _arp_commands():
        try:
            out = runner(cmd)
        except Exception:
            continue
        mac = parse_arp_table(out, ip, interface_ip=interface_ip)
        if mac:
            return {"mac": mac, "mac_6_digit_terakhir": mac_last6(mac),
                    "sumber": " ".join(cmd),
                    "catatan": "MAC dari tabel ARP sistem; informasi saja, "
                               "bukan password."}
    return {"mac": None, "mac_6_digit_terakhir": None, "sumber": None,
            "catatan": "MAC belum ada di tabel ARP. ARP hanya terisi bila "
                       "ONT satu LAN dan pernah berkomunikasi (ping/buka "
                       "web UI dulu), atau isi MAC manual."}
