"""Backup/restore config sebagai salin file lokal pilihan pengguna.
Restore hanya menyiapkan file, TIDAK upload otomatis ke ONT.
Backup lama tidak pernah ditimpa.
"""
import pathlib, re, shutil, datetime

def _safe(name):
    return re.sub(r"[^A-Za-z0-9._-]+","_",name or "ONT")

def backup_config(source_path, dest_dir, model="ONT", now=None):
    src=pathlib.Path(source_path)
    if not src.is_file():
        raise FileNotFoundError(f"File config tidak ditemukan: {src}")
    dest=pathlib.Path(dest_dir); dest.mkdir(parents=True,exist_ok=True)
    stamp=(now or datetime.datetime.now()).strftime("%Y%m%d_%H%M%S")
    target=dest/f"{_safe(model)}_{stamp}{src.suffix}"
    n=1
    while target.exists():
        target=dest/f"{_safe(model)}_{stamp}_{n}{src.suffix}"; n+=1
    shutil.copy2(src,target)
    return target

def prepare_restore(backup_path, dest_path):
    """Salin backup ke lokasi pilihan pengguna untuk di-upload manual
    lewat menu resmi ONT. Tidak mengirim apa pun ke perangkat."""
    src=pathlib.Path(backup_path)
    if not src.is_file():
        raise FileNotFoundError(f"File backup tidak ditemukan: {src}")
    dest=pathlib.Path(dest_path)
    if dest.exists():
        raise FileExistsError(f"Tujuan sudah ada, tidak ditimpa: {dest}")
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(src,dest)
    return dest
