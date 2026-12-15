# Laporan Kompatibilitas FiberHome V3

Semua dukungan IDN_XL: **NEEDS_VALIDATION**. Belum ada uji fisik unlock.
Tidak ada dokumentasi resmi publik perubahan preconfig (lihat RISET_PRECONFIG_RESMI.md).

## HG6145D2 RP4742
- Hardware: belum dicatat
- Preconfig saat ini: belum terbaca
- Dukungan IDN_XL: NEEDS_VALIDATION
- Metode resmi: Web UI resmi + Telnet manual dengan kredensial pengguna
- Status pengujian: NOT_TESTED_PHYSICAL
- Catatan: Model prioritas Indra. Menu Add WAN terkunci di firmware operator menurut video yang ditinjau; metode ganti preconfig belum terverifikasi resmi.

## HG6145F1 RP4307
- Hardware: WKE2.094.424A01
- Preconfig saat ini: belum terbaca
- Dukungan IDN_XL: NEEDS_VALIDATION
- Metode resmi: Web UI resmi + Telnet manual dengan kredensial pengguna
- Status pengujian: NOT_TESTED_PHYSICAL
- Catatan: Hardware version terverifikasi dari Device Information unit Indra. GUI RP4307 tidak menampilkan Uplink Settings.

## HG6145F1 RP4423
- Hardware: belum dicatat
- Preconfig saat ini: belum terbaca
- Dukungan IDN_XL: NEEDS_VALIDATION
- Metode resmi: Web UI resmi + Telnet manual dengan kredensial pengguna
- Status pengujian: NOT_TESTED_PHYSICAL
- Catatan: Custom webui terverifikasi komunitas untuk RP4423, bukan RP4307. Tetap bukan bukti dukungan IDN_XL.

## HG6145X6 (firmware belum dicatat)
- Hardware: belum dicatat
- Preconfig saat ini: belum terbaca
- Dukungan IDN_XL: NEEDS_VALIDATION
- Metode resmi: Web UI resmi + Telnet manual dengan kredensial pengguna
- Status pengujian: NOT_TESTED_PHYSICAL
- Catatan: Firmware persis belum dicatat; jangan samakan perintah dengan HG6145D2/F1.

## Kebutuhan teknis aktivasi IDN_XL
- Dokumentasi resmi FiberHome/operator: daftar preconfig, prosedur ganti, otorisasi, rollback.
- Config sebelum/sesudah dari unit yang sama untuk CONFIG COMPARATOR.
- Uji fisik satu unit cadangan dengan backup + rollback terverifikasi.
