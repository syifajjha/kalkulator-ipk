# Kalkulator IPK — Universitas Muhammadiyah Surakarta

Aplikasi kalkulator IPS/IPK **tanpa login**. Pengguna bisa langsung mengisi
profil dan nilai, menghitung IPK, melihat grafik IPS, lalu mengunduh rekap
dalam format **Excel (.xlsx)** atau CSV.

Saat pertama dibuka, muncul popup **Video Tutorial**. Tombol **Video Tutorial**
di bagian atas juga bisa dipakai untuk membuka ulang popup tersebut.

URL video tutorial diatur di:
- `index.html` → konstanta `URL_VIDEO_TUTORIAL`
- `streamlit_app.py` → konstanta `TUTORIAL_URL`

## Akun demo

Karena tidak ada login, akun demo disediakan sebagai data contoh. Klik tombol
**Muat Akun Demo** untuk memuat profil dan nilai contoh:

- Nama: Budi Santoso
- NIM: 2024001
- Program Studi: Teknik Informatika
- IPK demo: 3.62 — Cumlaude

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
- `banner.jpeg` — banner versi **lanskap** (rasio 4:1, 1600×400) untuk laptop / HP landscape
- `banner_potrait.jpeg` — banner versi **potret** (rasio 2:1, 1200×600) untuk HP tegak;
  dibuat dari gambar yang sama + bidang biru di atas/bawah (isi gambar tidak dipotong/di-zoom)

Banner dipilih otomatis sesuai orientasi layar lewat `@media (orientation: portrait)`
(pasangan `st.container(key=...)` → kelas `.st-key-banner_potret` / `.st-key-banner_lanskap`).
Tinggi gambar selalu mengikuti rasio asli file, jadi tidak pernah ter-crop.

> Catatan: file `banner.jpeg` aslinya 1600×400 dan **desainnya sudah terpotong di
tepi bawah** (huruf “GPA” dan kertas sobek berhenti di batas file). Kalau ada file
desain versi utuh (mis. 1600×900), ganti `banner.jpeg` dengan file itu agar hasilnya
lebih rapi.

## Versi statis (GitHub Pages)

`index.html` adalah versi statis satu file yang bisa dibuka langsung di
GitHub Pages: https://syifajjha.github.io/kalkulator-ipk/

Data versi statis disimpan di `localStorage` browser. Versi Streamlit
menyimpan data selama sesi Streamlit berjalan.

## Script presentasi

Panduan narasi untuk mempresentasikan aplikasi ada di folder `presentasi/`:

- `presentasi/index.html` — versi web (buka di browser, bisa dicetak ke PDF)
- `presentasi/Script_Presentasi_Kalkulator_IPK.docx` — versi Word

Catatan: `index.html` di folder utama adalah **aplikasi versi statis**, bukan
script presentasi.

## Deploy Streamlit

GitHub Pages tidak dapat menjalankan server Streamlit. Untuk link Streamlit
yang live, buat app di [share.streamlit.io](https://share.streamlit.io/)
dengan repo ini dan main file `app.py`.
