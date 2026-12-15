"""UNLOCK IDN_XL: NONAKTIF secara sengaja.

Alasan: tidak ada dokumentasi perintah resmi yang terverifikasi untuk
mengganti preconfig operator (mis. ke IDN_XL) pada FiberHome HG6145
series. Menjalankan perintah karangan atau mengambil kredensial dari
config untuk membuka menu yang dikunci firmware adalah bypass, dan
tidak dilakukan aplikasi ini. Tombol ditampilkan nonaktif dengan
alasan ini supaya pengguna tidak mengira fitur ini berfungsi.
"""

UNLOCK_ENABLED=False
UNLOCK_REASON=(
    "UNLOCK IDN_XL nonaktif: tidak ada dokumentasi perintah resmi "
    "yang terverifikasi untuk mengganti preconfig operator. "
    "Aplikasi ini tidak mengarang perintah Telnet, tidak mengambil "
    "kredensial, dan tidak membypass kunci firmware. Gunakan menu "
    "resmi perangkat / akun administrator dari ISP."
)

def unlock_idn_xl(*args, **kwargs):
    raise NotImplementedError(UNLOCK_REASON)
