# 🎓 Sistem Informasi Nilai & IPK Mahasiswa

Aplikasi Streamlit **satu file** (`app.py`) dengan **login 2 peran**:

| Peran | Login | Bisa apa saja |
| ----- | ----- | ------------- |
| 👨‍🏫 **Dosen** | username + password (**daftar sendiri**, bukan akun demo) | Input/ubah nilai mahasiswa · lihat **ranking IPK** semua mahasiswa · unduh **rekap CSV** seluruh data · kelola akun mahasiswa · **ganti password sendiri** |
| 🎓 **Mahasiswa** | NIM + password (**bisa daftar akun sendiri**) | **Input/mengubah nilai mata kuliahnya sendiri** (semester, mata kuliah, SKS, nilai) · melihat **IPK, IPS, dan rincian nilainya sendiri** — **tanpa ranking** dan tanpa data mahasiswa lain · **ganti password sendiri** |

Nilai & akun disimpan di database SQLite (`data_ipk.db`, dibuat otomatis).

## Akun

**Tidak ada akun demo.** Semua akun dibuat sendiri oleh penggunanya:

- **Mahasiswa** mendaftar di tab *Daftar Mahasiswa* (NIM, nama, password,
  pertanyaan keamanan + jawaban).
- **Dosen** mendaftar di tab *Daftar Dosen*. Akun dosen **pertama** bisa dibuat
  tanpa kode; akun dosen berikutnya butuh **kode akses** `KODE_DOSEN`
  (isi lewat *secrets* Streamlit atau environment variable). Bila `KODE_DOSEN`
  kosong, pendaftaran dosen tambahan dinonaktifkan.
- **Ganti password sendiri**: setiap pengguna (mahasiswa maupun dosen) membuka
  tab **🔑 Ganti Password** di dasbornya, lalu mengisi password lama, password
  baru, dan konfirmasi password baru. Tidak perlu menunggu dosen/admin.
  Di tab yang sama, **pertanyaan keamanan** bisa diatur/diganti (untuk akun
  yang dibuat sebelum fitur ini ada).
- **Lupa password sendiri**: buka tab **🔓 Lupa Password** di halaman login,
  masukkan NIM/username, jawab pertanyaan keamanan, lalu tentukan password
  baru. Tidak butuh email.
- **Lupa password dosen** (cadangan): buka menu **🔑 Lupa password dosen** di
  tab *Login Dosen*, isi username + password baru + `KODE_DOSEN`.
- Dosen tetap bisa **mereset password mahasiswa** di tab *Data Mahasiswa* —
  khusus untuk mahasiswa yang lupa password dan tidak bisa menjawab
  pertanyaan keamanannya.

Password disimpan sebagai **hash SHA-256** (bukan teks asli), begitu juga
jawaban pertanyaan keamanan. Akun lama yang masih menyimpan password sebagai
teks biasa otomatis dimigrasikan ke hash saat login berikutnya.

## Instalasi & menjalankan

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
streamlit run app.py
```

Buka `http://localhost:8501`.

## Fitur per peran

### Dosen (5 tab)
1. **📝 Input Nilai** — pilih mahasiswa → tabel `st.data_editor` (baris bisa
   ditambah/dihapus) → **Simpan nilai**. Mengosongkan tabel = menghapus semua
   nilai mahasiswa tersebut.
2. **🏆 Ranking IPK** — tabel peringkat (Peringkat, NIM, Nama, Total SKS,
   Jumlah MK, IPK, Predikat) + grafik batang IPK.
3. **⬇️ Unduh Rekap** — 2 tombol CSV:
   - `rekap_ipk.csv` → peringkat + IPK tiap mahasiswa
   - `data_nilai.csv` → seluruh baris nilai (dengan bobot & bobot × SKS)
   Keduanya UTF-8 + BOM supaya rapi dibuka di Excel.
4. **👥 Data Mahasiswa** — tambah mahasiswa, reset password (untuk yang lupa),
   hapus mahasiswa.
5. **🔑 Ganti Password** — ganti password dosen sendiri (password lama +
   password baru + konfirmasi), hasilnya lewat flash message.

Semua pengguna juga punya tab **🔑 Ganti Password** di dasbornya untuk
ganti password sendiri.

### Mahasiswa (3 tab)
1. **📊 Nilai Saya** — kartu IPK, total SKS, jumlah MK, predikat + progress bar;
   tabel & grafik batang IPS per semester; expander rincian perhitungan tiap
   mata kuliah; unduh rincian nilai sendiri (CSV). Tidak ada menu/angka ranking.
2. **✍️ Input Nilai Saya** — tabel `st.data_editor` berisi nilai milik sendiri:
   tambah/hapus baris, isi **Semester, Mata Kuliah, SKS, Nilai** → tekan
   **💾 Simpan & Hitung IPK**. IPK langsung dihitung ulang dan tampil di tab
   *Nilai Saya*. Mengosongkan tabel = menghapus semua nilai milik sendiri.
3. **🔑 Ganti Password** — ganti password mahasiswa sendiri (password lama +
   password baru + konfirmasi) dan atur pertanyaan keamanan untuk lupa password.

## Pengujian otomatis (AppTest)

```bash
pip install -r requirements.txt
python test_ganti_password.py
```

`test_ganti_password.py` menyalin `app.py` ke folder sementara, membuat database
"versi lama" (password masih teks biasa), lalu menjalankan aplikasi dengan
`streamlit.testing.v1.AppTest`. Yang diuji: tidak ada akun demo, migrasi
password lama ke hash, tab Ganti Password untuk mahasiswa dan dosen, alur
lupa password (pertanyaan keamanan), semua aturan validasi, dan flash message.
Database asli tidak disentuh.

## Rumus

- `IPK = Σ(bobot × SKS) ÷ Σ SKS`
- `IPS per semester = Σ(bobot × SKS semester itu) ÷ Σ SKS semester itu`
- Bobot: A=4, AB=3.5, B=3, BC=2.5, C=2, D=1, E=0
- Predikat: ≥3.51 Cumlaude · ≥3.01 Sangat Memuaskan · ≥2.76 Memuaskan ·
  ≥2.00 Cukup · <2.00 Kurang

## Deploy ke Streamlit Community Cloud

1. Push `app.py`, `requirements.txt`, dan `.gitignore` ke repo GitHub
   (**jangan** ikutkan `data_ipk.db`).
2. Buka https://share.streamlit.io → pilih repo → *Main file* = `app.py` → Deploy.
3. Setiap `git push` berikutnya otomatis membuat app me-reboot dengan kode baru.
4. Kalau app di-set **private**, hanya akun pemilik yang bisa membuka link —
   ubah ke *public* di *App settings → Sharing* bila ingin dosen/teman bisa akses.
5. Setelah app jalan, **buat akun dosen pertama** di tab *Daftar Dosen* (tanpa
   kode), lalu isi `KODE_DOSEN` di *App settings → Secrets* agar hanya orang
   yang tahu kode bisa mendaftar sebagai dosen:

   ```toml
   KODE_DOSEN = "kode-rahasia-pilihanmu"
   ```

> ⚠️ **Catatan penyimpanan:** filesystem Streamlit Community Cloud bersifat
> sementara — `data_ipk.db` bisa kembali ke data awal setiap app reboot/redeploy.
> Untuk pemakaian nyata, simpan nilai di database cloud (Supabase/Postgres) atau
> Google Sheets, atau rutin unduh CSV sebagai backup.

### Akun tiba-tiba "NIM belum terdaftar" / password salah setelah deploy

Penyebab paling umum: app baru saja **reboot/redeploy**, sehingga database
lokal Streamlit Cloud (akun + nilai) ter-reset. Solusinya daftar ulang setelah
deploy selesai. Pesan login sekarang membedakan:

- **NIM/username belum terdaftar** → akun tidak ada (daftar ulang / cek jenis akun).
- **Password salah untuk NIM tersebut** → akun ada, password keliru (pakai tab
  *Lupa Password*).

Akun demo lama (`L300260046/47/48` dengan password = NIM) otomatis dibersihkan
saat aplikasi mulai, jadi NIM tersebut bebas dipakai pemiliknya.

Kalau akun harus **permanen** (tidak hilang saat restart), butuh database
eksternal (Supabase/Neon/Postgres).

## Versi lain

- `app_v1_kalkulator_ipk.py` — versi awal (kalkulator IPK tanpa login), arsip.
- `web-vercel/` — versi web statis (HTML/CSS/JS) untuk Vercel:
  https://kalkulator-ipk-nu.vercel.app (tanpa login, tanpa database).
