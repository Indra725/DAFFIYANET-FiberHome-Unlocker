import gzip, io, tarfile, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from analyzer import analyze_config, compare_configs, inspect_firmware, decode_usrconfig

UCI = """config 'wan' 'wan1'
\toption 'Name' '1_INTERNET_R_VID_200'
\toption 'ConnectionType' 'IP_Routed'
\toption 'VLANID' '200'
\toption 'NATEnabled' '1'
\toption 'Username' 'user@isp'
\toption 'Password' 'rahasia123'
config 'acl' 'acl1'
\toption 'Enable' '1'
config 'custom' 'custom1'
\toption 'Operator' 'IDN_TELKOM'
"""

def make_usrconfig(uci=UCI):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w') as tf:
        for name, content in [('usrconfig_conf', uci), ('voice_digitmap_conf', 'x')]:
            data = content.encode()
            info = tarfile.TarInfo(name); info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    gz = gzip.compress(buf.getvalue())
    return bytes(b ^ ((0x27 + i) & 0xFF) for i, b in enumerate(gz))

def test_decode_xor_naik():
    text, fmt, names = decode_usrconfig(make_usrconfig())
    assert 'usrconfig_conf' in names and 'tar' in fmt and 'wan1' in text

def test_analyzer_redaksi():
    r = analyze_config(make_usrconfig())
    s = str(r)
    assert 'rahasia123' not in s and 'user@isp' not in s
    assert r['wan'] and r['acl']
    assert r['preconfig']['status_idn_xl'] == 'NEEDS_VALIDATION'
    assert any('IDN_TELKOM' in x for x in r['preconfig']['parameter_ditemukan'])

def test_analyzer_uci_polos():
    r = analyze_config(UCI.encode())
    assert r['jumlah_section'] == 3

def test_comparator():
    b = UCI.replace("'200'", "'0'").replace('rahasia123', 'baru456')
    d = compare_configs(make_usrconfig(), make_usrconfig(b))
    changed = {(c['option']) for c in d['option_berubah']}
    assert 'VLANID' in changed and 'Password' in changed
    assert 'rahasia123' not in str(d) and 'baru456' not in str(d)

def test_firmware_inspector():
    data = b'\x00\x01HG6145D2 firmware RP4742 password=abc123\x00'
    r = inspect_firmware(data)
    assert r['model_ditemukan'] == ['HG6145D2']
    assert r['versi_rp_ditemukan'] == ['RP4742']
    assert 'abc123' not in str(r) and len(r['sha256']) == 64
