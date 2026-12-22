# Kalkulator IPK — Universitas Muhammadiyah Surakarta

Aplikasi kalkulator IPS/IPK **tanpa login**. Pengguna bisa langsung mengisi
profil dan nilai, menghitung IPK, melihat grafik IPS, lalu mengunduh rekap
dalam format **Excel (.xlsx)** atau CSV.

Saat pertama dibuka, muncul popup **Video Tutorial**. Tombol **Video Tutorial**
di bagian atas juga bisa dipakai untuk membuka ulang popup tersebut.

URL video tutorial diatur di:
- `index.html` → konstanta `URL_VIDEO_TUTORIAL`
- `streamlit_app.py` → konstanta `TUTORIAL_URL`

## Penggunaan

Tanpa login: isi **Profil Mahasiswa**, tambahkan baris pada tabel **Input Nilai**
(satu baris = satu mata kuliah, cukup Semester dan Nilai), lalu klik
**Simpan & Hitung IPK**. Hasil IPK, predikat, grafik IPS, dan unduhan rekap
(Excel/CSV) muncul di bawahnya.

Tombol **Kosongkan Data** menghapus semua isian untuk mulai dari awal.

Setiap baris pada tabel nilai = **satu mata kuliah**; user hanya mengisi
**Semester** dan **Nilai**. Karena SKS tidak diinput, semua mata kuliah
dianggap berbobot sama (1 SKS), sehingga IPK = rata-rata bobot nilai.

## Menjalankan versi Streamlit

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

File utama:
- `app.py` — entry point Streamlit
- `streamlit_app.py` — implementasi aplikasi kalkulator
- `.streamlit/config.toml` — tema tampilan
- `newbanner.jpeg` — banner di paling atas halaman (desain utuh 1600×900, rasio 16:9).
  Satu gambar dipakai untuk semua ukuran layar; tinggi mengikuti rasio asli file,
  jadi tidak pernah ter-crop (kontainer `st.container(key="banner")` → `.st-key-banner`).

> File `banner.jpeg` (1600×400) dan `banner_potrait.jpeg` (1200×600) adalah banner
> lama dan **tidak dipakai lagi** oleh aplikasi. Boleh dihapus dari repo.

## Versi statis (GitHub Pages)

`index.html` adalah versi statis satu file yang bisa dibuka langsung di
GitHub Pages: https://syifajjha.github.io/kalkulator-ipk/

Data versi statis disimpan di `localStorage` browser. Versi Streamlit
menyimpan data selama sesi Streamlit berjalan.

## Script presentasi

Panduan narasi untuk mempresentasikan aplikasi ada di folder `presentasi/`:

- `presentasi/index.html` — versi web (buka di browser, bisa dicetak ke PDF)
- `presentasi/Script_Presentasi_Streamlit_dan_Cara_Akses_Browser.docx` — versi Word

**Akses online (publik, bisa dibuka dari device mana pun):**

- Script presentasi (web): https://syifajjha.github.io/kalkulator-ipk/presentasi/
- Unduh versi Word: https://syifajjha.github.io/kalkulator-ipk/presentasi/Script_Presentasi_Streamlit_dan_Cara_Akses_Browser.docx

Catatan: `index.html` di folder utama adalah **aplikasi versi statis**, bukan
script presentasi.

## Deploy Streamlit

GitHub Pages tidak dapat menjalankan server Streamlit. Untuk link Streamlit
yang live, buat app di [share.streamlit.io](https://share.streamlit.io/)
dengan repo ini dan main file `app.py`.
