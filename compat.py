"""Database kompatibilitas FiberHome (compat_db.json).

Semua dukungan IDN_XL berstatus NEEDS_VALIDATION sampai ada
dokumentasi perintah resmi + uji fisik. Modul ini tidak pernah
menganggap profil kompatibel hanya karena modelnya mirip.
"""
import json, pathlib

DB_PATH = pathlib.Path(__file__).with_name("compat_db.json")
FIELDS = ["model","hardware_version","firmware_version","config_version",
          "preconfig_saat_ini","dukungan_idn_xl","metode_konfigurasi_resmi",
          "status_pengujian"]

def load_profiles(path=None):
    data = json.loads(pathlib.Path(path or DB_PATH).read_text(encoding="utf-8"))
    profiles = data.get("profiles", [])
    for p in profiles:
        for f in FIELDS:
            p.setdefault(f, None)
    return profiles

def find_profile(model, firmware=None, profiles=None):
    """Cocok persis model (+firmware bila diberikan). Tidak ada tebakan."""
    if not model:
        return None
    for p in (profiles if profiles is not None else load_profiles()):
        if p["model"] != model:
            continue
        if firmware and p["firmware_version"] not in (None, firmware):
            continue
        if firmware and p["firmware_version"] == firmware:
            return p
        if not firmware:
            return p
    return None

def check_compatibility(model, firmware=None, profiles=None):
    p = find_profile(model, firmware, profiles)
    if p is None:
        return {"status": "UNKNOWN_PROFILE", "profile": None,
                "alasan": "Model/firmware tidak ada di database. "
                          "Jangan samakan perintah antar-model."}
    if p["dukungan_idn_xl"] != "SUPPORTED_VERIFIED":
        return {"status": "NEEDS_VALIDATION", "profile": p,
                "alasan": "Profil dikenal, tetapi dukungan IDN_XL belum "
                          "terverifikasi resmi dan belum diuji fisik."}
    return {"status": "SUPPORTED_VERIFIED", "profile": p, "alasan": ""}
