"""Analisis defensif konfigurasi & firmware FiberHome (V3).

Membaca file milik pengguna sebagai data. Kredensial selalu
diredaksi; tidak ada ekstraksi password/key, tidak ada perintah
ke perangkat, tidak ada perubahan konfigurasi.
"""
import gzip, hashlib, io, re, tarfile

SENSITIVE = re.compile(r'(?i)(password|passwd|pwd|psk|secret|token|credential|'
                       r'private|key|auth|username|userid|user_name)')
REDACTED = '***REDACTED***'

def redact(key, value):
    return REDACTED if SENSITIVE.search(str(key)) else value

def _try_gzip(data):
    try:
        return gzip.decompress(data)
    except Exception:
        return None

def decode_usrconfig(data: bytes):
    """Kembalikan (teks_uci, format_terdeteksi, daftar_file_tar).

    Format terverifikasi: XOR kunci naik mulai 0x27 -> gzip -> tar
    (usrconfig_conf + voice_digitmap_conf). Juga XOR tetap
    (mis. 0x4A), gzip polos, tar polos, dan UCI teks polos.
    """
    candidates = [('polos', data)]
    candidates.append(('xor-naik-0x27',
                       bytes(b ^ ((0x27 + i) & 0xFF) for i, b in enumerate(data))))
    for k in range(256):
        if data and (data[0] ^ k) == 0x1F:
            candidates.append((f'xor-tetap-0x{k:02X}',
                               bytes(b ^ k for b in data)))
    for name, blob in candidates:
        raw = _try_gzip(blob)
        if raw is None:
            raw = blob if name == 'polos' else None
        if raw is None:
            continue
        # tar?
        try:
            with tarfile.open(fileobj=io.BytesIO(raw)) as tf:
                names = tf.getnames()
                for member in tf.getmembers():
                    if 'usrconfig_conf' in member.name and member.isfile():
                        text = tf.extractfile(member).read().decode('utf-8', 'replace')
                        return text, name + '+gzip+tar', names
                if names:
                    continue
        except Exception:
            pass
        try:
            text = raw.decode('utf-8')
        except Exception:
            continue
        if 'config ' in text or 'option ' in text or '__' in text:
            return text, name, []
    raise ValueError('Format config tidak dikenali (bukan usrconfig/UCI yang diketahui).')

_SECTION = re.compile(r"""^\s*config\s+['"]?([\w.-]+)['"]?(?:\s+['"]([^'"]*)['"])?""")
_OPTION = re.compile(r"""^\s*(?:option|list)\s+['"]?([\w.-]+)['"]?\s+['"](.*)['"]\s*$""")
_FH_SECTION = re.compile(r'^\s*\[?([\w.]+(?:__[\w.]*)+)\]?\s*$')

def parse_uci(text):
    """Parse UCI -> {section: {option: value}} (nilai mentah, internal)."""
    sections, current = {}, None
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        m = _SECTION.match(line)
        if m:
            current = m.group(2) or m.group(1)
            sections.setdefault(current, {'_type': m.group(1)})
            continue
        m = _FH_SECTION.match(line)
        if m and '=' not in line:
            current = m.group(1)
            sections.setdefault(current, {})
            continue
        m = _OPTION.match(line)
        if m and current:
            sections[current][m.group(1)] = m.group(2)
            continue
        if '=' in line and current:
            k, v = line.split('=', 1)
            sections[current][k.strip()] = v.strip().strip("'\"")
    return sections

def _find(sections, *needles):
    out = {}
    for sec, opts in sections.items():
        for k, v in opts.items():
            hay = (sec + ' ' + k).lower()
            if any(n in hay for n in needles):
                out.setdefault(sec, {})[k] = redact(k, v)
    return out

def analyze_config(data: bytes):
    text, fmt, tar_files = decode_usrconfig(data)
    sections = parse_uci(text)
    wan = {}
    for sec, opts in sections.items():
        if re.search(r'(?i)wan|connection', sec):
            keep = {k: redact(k, v) for k, v in opts.items()
                    if re.search(r'(?i)name|type|vlan|nat|bind|interface|enable|service', k)}
            if keep:
                wan[sec] = keep
    return {
        'format': fmt,
        'file_dalam_tar': tar_files,
        'jumlah_section': len(sections),
        'section': sorted(sections),
        'wan': wan,
        'acl': _find(sections, 'acl'),
        'telnet_ssh': _find(sections, 'telnet', 'ssh', 'cli'),
        'uplink': _find(sections, 'uplink', 'upstream'),
        'preconfig': detect_preconfig(sections),
    }

_PRECONFIG_KEYS = ('preconfig', 'operator', 'custom', 'vendor', 'isp',
                   'country', 'region', 'provision', 'tr069', 'acs')

def detect_preconfig(sections):
    found = _find(sections, *_PRECONFIG_KEYS)
    flat = [f'{s}.{k}={v}' for s, opts in found.items() for k, v in opts.items()]
    return {
        'parameter_ditemukan': flat,
        'diketahui': flat,
        'belum_diketahui': ([] if flat else
                            ['Tidak ada parameter operator/preconfig yang terbaca di config ini.']),
        'perlu_validasi': ['Arti nilai parameter di atas untuk aktivasi IDN_XL '
                           'belum terverifikasi dokumentasi resmi.'],
        'status_idn_xl': 'NEEDS_VALIDATION',
    }

def compare_configs(data_a: bytes, data_b: bytes):
    a = parse_uci(decode_usrconfig(data_a)[0])
    b = parse_uci(decode_usrconfig(data_b)[0])
    diff = {'section_tambah': sorted(set(b) - set(a)),
            'section_hapus': sorted(set(a) - set(b)), 'option_berubah': []}
    for sec in sorted(set(a) & set(b)):
        for k in sorted(set(a[sec]) | set(b[sec])):
            va, vb = a[sec].get(k), b[sec].get(k)
            if va != vb:
                diff['option_berubah'].append({
                    'section': sec, 'option': k,
                    'sebelum': redact(k, va), 'sesudah': redact(k, vb)})
    return diff

def inspect_firmware(data: bytes):
    """Baca binary sebagai data: ukuran, hash, string model/versi saja."""
    strings = re.findall(rb'[\x20-\x7e]{4,}', data)
    models, versions = set(), set()
    for s in strings:
        t = s.decode('ascii', 'replace')
        models.update(re.findall(r'HG6\d{3}[A-Z]?\d*(?:-\d+)?', t))
        versions.update(re.findall(r'RP\d{4}', t))
    return {'ukuran_byte': len(data),
            'sha256': hashlib.sha256(data).hexdigest(),
            'model_ditemukan': sorted(models),
            'versi_rp_ditemukan': sorted(versions),
            'catatan': 'Hanya string model/versi; kredensial tidak diekstrak.'}
