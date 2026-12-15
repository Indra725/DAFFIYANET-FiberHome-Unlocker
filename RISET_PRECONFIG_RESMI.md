# Riset Dokumentasi Resmi Perubahan Preconfig FiberHome

Tanggal riset: 16 Desember 2026 (WIB)
Pertanyaan: apakah ada dokumentasi resmi FiberHome/operator yang mendokumentasikan
perubahan preconfig operator (mis. IDN_XL) pada HG6145D2 RP4742,
HG6145F1 RP4307/RP4423, dan HG6145X6, termasuk perintah atau menu resminya?

## Kesimpulan

**Tidak ditemukan.** Sampai riset ini, tidak ada dokumentasi resmi publik
dari FiberHome atau operator yang mendokumentasikan perubahan preconfig
operator pada model/firmware tersebut. Karena itu status semua profil di
`compat_db.json` tetap **NEEDS_VALIDATION** dan tombol UNLOCK IDN_XL tetap
nonaktif/simulasi. Mengaktifkan unlock hanya berdasarkan sumber komunitas
akan melanggar aturan proyek: jangan mengarang perintah dan jangan
menyamakan perintah antar-model/firmware.

## Temuan per model/firmware

### HG6145D2 RP4742
- Sumber resmi/datasheet yang ditemukan: datasheet HG6145D2 (spesifikasi,
  antarmuka, OMCI/Web UI/TR-069, provisioning otomatis). Isinya fitur dan
  spesifikasi, **tidak** memuat prosedur perubahan preconfig operator.
- Pengumuman resmi FiberHome (en.fiberhome.com) menyebut HG6145D2 sebagai
  produk pengganti HG6143D/HG6245D. Itu pengumuman siklus hidup produk,
  bukan panduan konfigurasi preconfig.
- Materi perubahan preconfig untuk model ini hanya muncul di sumber
  komunitas (video, forum, repo tool pihak ketiga). Klasifikasi:
  **komunitas, bukan dokumentasi resmi**. Perintah/langkahnya sengaja tidak
  disalin ke laporan ini.
- Dokumentasi resmi perubahan preconfig: **tidak ada (tidak ditemukan)**.

### HG6145F1 RP4307
- Manual produk resmi yang beredar publik adalah HG6145F Product Manual
  Version A (FiberHome Telecommunication Technologies Co., Ltd.,
  November 2020) untuk keluarga HG6145F. Isinya posisi produk, fitur,
  spesifikasi, dan penanganan masalah umum. **Tidak** memuat perubahan
  preconfig operator, dan bukan manual khusus firmware RP4307.
- Sertifikat Wi-Fi Alliance untuk HG6145F1 hanya membuktikan fitur Wi-Fi,
  bukan prosedur konfigurasi.
- Materi preconfig/uplink untuk RP4307 berasal dari komunitas.
  Klasifikasi: **komunitas**.
- Dokumentasi resmi perubahan preconfig: **tidak ada (tidak ditemukan)**.

### HG6145F1 RP4423
- Sama seperti RP4307: tidak ditemukan manual resmi khusus RP4423 yang
  mendokumentasikan perubahan preconfig.
- Klaim custom webui untuk RP4423 berasal dari komunitas.
  Klasifikasi: **komunitas**.
- Dokumentasi resmi perubahan preconfig: **tidak ada (tidak ditemukan)**.

### HG6145X6
- Pencarian model ini tidak menghasilkan manual/datasheet resmi FiberHome
  publik yang relevan; hasil terdekat adalah manual keluarga HG6145F dan
  datasheet model merek lain. Firmware persis unit juga belum dicatat.
- Dokumentasi resmi perubahan preconfig: **tidak ada (tidak ditemukan)**.

## Klasifikasi sumber yang diperiksa

| Jenis sumber | Contoh temuan | Memuat prosedur resmi ganti preconfig? |
|---|---|---|
| Resmi FiberHome | Pengumuman EOM di en.fiberhome.com; HG6145F Product Manual vA (Nov 2020) | Tidak |
| Datasheet distributor | Datasheet HG6145D2 (spesifikasi/OMCI/TR-069) | Tidak |
| Sertifikasi | Wi-Fi Alliance HG6145F1 | Tidak |
| Operator/ISP | Syarat layanan XL Home (umum, bukan panduan teknis ONT) | Tidak |
| Komunitas | Video, forum RT/RW, repo GitHub tool pihak ketiga, grup Facebook | Ada klaim metode, tetapi bukan dokumentasi resmi; tidak disalin di sini |

Catatan: satu repo komunitas secara eksplisit menyatakan tool-nya bukan
produk resmi FiberHome dan tidak berafiliasi. Itu menguatkan klasifikasi
komunitas di atas.

## Dokumen spesifik yang dibutuhkan untuk validasi

Agar satu profil bisa naik dari NEEDS_VALIDATION, dibutuhkan minimal satu
dari dokumen berikut, diterbitkan FiberHome atau operator pemilik preconfig,
yang menyebut model + firmware secara eksplisit:

1. **HG6145D2 RP4742**
   - Nama: Panduan konfigurasi/commissioning ONT HG6145D2 firmware RP4742
     (atau release notes RP4742) yang memuat daftar preconfig operator yang
     didukung dan prosedur resmi menggantinya.
   - Penerbit: FiberHome Telecommunication Technologies Co., Ltd. atau
     operator Indonesia pemilik preconfig IDN_XL/IDN_TELKOM.
2. **HG6145F1 RP4307**
   - Nama: Panduan konfigurasi HG6145F1 firmware RP4307 (hardware
     WKE2.094.424A01) atau release notes RP4307 dengan prosedur preconfig.
   - Penerbit: FiberHome atau operator terkait.
3. **HG6145F1 RP4423**
   - Nama: Panduan konfigurasi/release notes HG6145F1 firmware RP4423
     dengan prosedur preconfig.
   - Penerbit: FiberHome atau operator terkait.
4. **HG6145X6**
   - Nama: Datasheet + panduan konfigurasi HG6145X6 yang menyebut versi
     firmware persis unit, lalu prosedur preconfig untuk firmware itu.
   - Penerbit: FiberHome atau operator terkait.
5. **Umum (semua model)**
   - Nama: Dokumen definisi preconfig operator Indonesia (daftar nama
     preconfig resmi, model/firmware yang didukung, syarat otorisasi,
     prosedur rollback resmi).
   - Penerbit: Operator pemilik preconfig atau FiberHome.

Sampai dokumen seperti itu tersedia dan cocok dengan model+firmware unit,
prosedur unlock tidak diimplementasikan; mode simulasi/dry-run tetap jalan.

## Dampak ke proyek

- `compat_db.json`: tidak ada profil yang diubah statusnya; catatan riset
  ditambahkan sebagai alasan NEEDS_VALIDATION.
- Tombol UNLOCK IDN_XL: tetap nonaktif; SIMULASI UNLOCK tetap tersedia.
