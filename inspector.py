"""TELNET COMMAND INSPECTOR — hanya-baca.

Hanya mengirim permintaan bantuan CLI umum: 'help' lalu '?'.
Tidak mengarang nama command, tidak menjalankan perubahan apa pun.
Analisis hanya dari teks output yang benar-benar diterima.
"""
import re

HELP_COMMANDS = ("help", "?")
KEYWORDS = ("preconfig", "operator", "profile", "version", "firmware", "idn_xl", "idn")

def analyze_help_text(text):
    """Analisis offline teks output help Telnet."""
    text = text or ""
    commands = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        # Baris daftar command: token pertama berupa kata, sisanya deskripsi.
        m = re.match(r"^([A-Za-z][A-Za-z0-9_-]{1,30})\b\s{2,}(\S.*)$", line)
        if m and m.group(1).lower() not in ("usage", "commands", "command", "available"):
            commands.append(m.group(1))
        else:
            # Baris berisi beberapa command dipisah spasi/tab, semua huruf kecil.
            tokens = line.split()
            if len(tokens) >= 3 and all(re.fullmatch(r"[a-z][a-z0-9_-]{1,20}", t) for t in tokens):
                commands.extend(tokens)
    commands = sorted(set(commands))
    lower = text.lower()
    found = {k: (k in lower) for k in KEYWORDS}
    preconfig_lines = [ln.strip() for ln in text.splitlines()
                       if "preconfig" in ln.lower() or "idn_xl" in ln.lower()]
    models = sorted(set(re.findall(r"HG6145[A-Z0-9-]*", text)))
    firmware = sorted(set(re.findall(r"RP\d{4}", text)))
    if preconfig_lines:
        kesimpulan = ("Kata preconfig/IDN_XL MUNCUL di output CLI. "
                      "Barisnya dicatat apa adanya; prosedur perubahan "
                      "tetap butuh validasi dokumentasi resmi sebelum dipakai.")
    else:
        kesimpulan = ("TIDAK DITEMUKAN DI CLI: output help tidak memuat "
                      "kata preconfig/IDN_XL. Tidak ditebak command lain.")
    return {
        "command_tercantum": commands,
        "kata_kunci_ditemukan": found,
        "baris_preconfig": preconfig_lines,
        "model_di_output": models,
        "firmware_di_output": firmware,
        "kesimpulan": kesimpulan,
        "status_idn_xl": "NEEDS_VALIDATION",
    }

def inspect_cli(client):
    """Kirim 'help' lalu '?' lewat koneksi Telnet yang sudah login sah.
    Berhenti bila tidak ada respons. Mengembalikan dict analisis + output mentah."""
    outputs = {}
    for cmd in HELP_COMMANDS:
        client.send_line(cmd)
        out = client.read_available()
        outputs[cmd] = out
        if not out.strip():
            break
    combined = "\n".join(outputs.values())
    result = analyze_help_text(combined)
    result["perintah_dikirim"] = list(outputs.keys())
    result["output_mentah"] = outputs
    return result
