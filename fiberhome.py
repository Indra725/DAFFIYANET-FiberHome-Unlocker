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
