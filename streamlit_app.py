"""
Kalkulator IPK — versi Streamlit
================================
Aplikasi kalkulator IPS/IPK tanpa login. Profil dan nilai disimpan
selama sesi Streamlit berjalan; rekap dapat diunduh sebagai Excel/CSV.

Jalankan lokal:
    pip install -r requirements.txt
    streamlit run streamlit_app.py
"""

from __future__ import annotations

import csv
import io
import math
import os
import re

import pandas as pd
import streamlit as st
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

# ---------------------------------------------------------------------------
# KONSTANTA & DATA DEMO
# ---------------------------------------------------------------------------

BOBOT = {"A": 4.0, "AB": 3.5, "B": 3.0, "BC": 2.5, "C": 2.0, "D": 1.0, "E": 0.0}
DAFTAR_NILAI = list(BOBOT)
MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
TUTORIAL_URL = ""  # Isi dengan URL video tutorial yang benar

# Banner paling atas (path aman dari lokasi file, tetap jalan dari folder lain).
# Satu gambar saja untuk semua layar: newbanner.jpeg (desain utuh 1600x900, 16:9).
# Rasionya sudah cukup tinggi, jadi tetap enak dilihat di laptop maupun HP tegak
# tanpa perlu versi potret terpisah. Gambar SELALU tampil utuh (tanpa crop).
_DIR_APP = os.path.dirname(__file__)
BANNER = os.path.join(_DIR_APP, "newbanner.jpeg")

DEMO_PROFIL = {
    "nama": "Budi Santoso",
    "nim": "2024001",
    "prodi": "Teknik Informatika",
}

DEMO_NILAI = [
    {"Semester": 1, "Mata Kuliah": "Dasar Pemrograman", "SKS": 3, "Nilai": "A"},
    {"Semester": 1, "Mata Kuliah": "Matematika Dasar", "SKS": 2, "Nilai": "B"},
    {"Semester": 1, "Mata Kuliah": "Pengantar Teknologi Informasi", "SKS": 2, "Nilai": "A"},
    {"Semester": 2, "Mata Kuliah": "Struktur Data", "SKS": 3, "Nilai": "AB"},
    {"Semester": 2, "Mata Kuliah": "Basis Data", "SKS": 4, "Nilai": "A"},
    {"Semester": 2, "Mata Kuliah": "Jaringan Komputer", "SKS": 3, "Nilai": "B"},
]

HEADER_FILL = PatternFill("solid", fgColor="4F46E5")
HEADER_FONT = Font(bold=True, color="FFFFFF")
BOLD_FONT = Font(bold=True, color="1E293B")


# ---------------------------------------------------------------------------
# PERHITUNGAN
# ---------------------------------------------------------------------------

def predikat(ipk: float) -> str:
    if ipk >= 3.51:
        return "Cumlaude"
    if ipk >= 3.00:
        return "Sangat Memuaskan"
    if ipk >= 2.75:
        return "Memuaskan"
    if ipk >= 2.00:
        return "Cukup"
    return "Kurang"


def hitung_ipk(daftar: list[dict]) -> dict:
    """Hitung IPS per semester dan IPK dari daftar nilai yang valid."""
    per_semester: dict[int, dict] = {}
    total_mutu = 0.0
    total_sks = 0
    detail: list[dict] = []

    for n in daftar:
        bobot = BOBOT.get(str(n.get("Nilai", "")))
        semester = int(n.get("Semester", 0))
        sks = int(n.get("SKS", 0))
        if bobot is None or semester <= 0 or sks <= 0:
            continue
        mutu = bobot * sks
        total_mutu += mutu
        total_sks += sks
        detail.append({
            "Semester": semester,
            "Mata Kuliah": str(n.get("Mata Kuliah", "")),
            "SKS": sks,
            "Nilai": str(n.get("Nilai", "")),
            "Bobot": bobot,
            "Bobot x SKS": mutu,
        })
        if semester not in per_semester:
            per_semester[semester] = {"Semester": semester, "total_mutu": 0.0, "total_sks": 0, "jumlah_mk": 0}
        item = per_semester[semester]
        item["total_mutu"] += mutu
        item["total_sks"] += sks
        item["jumlah_mk"] += 1

    ips = []
    for semester in sorted(per_semester):
        item = per_semester[semester]
        ips.append({
            "Semester": semester,
            "Jumlah Mata Kuliah": item["jumlah_mk"],
            "Total SKS": item["total_sks"],
            "IPS": item["total_mutu"] / item["total_sks"] if item["total_sks"] else 0.0,
        })

    ipk = total_mutu / total_sks if total_sks else 0.0
    detail.sort(key=lambda x: x["Semester"])

    return {
        "ipk": ipk,
        "total_sks": total_sks,
        "jumlah_mk": len(detail),
        "predikat": predikat(ipk) if total_sks else "—",
        "per_semester": ips,
        "detail": detail,
    }


def _kosong(nilai) -> bool:
    if nilai is None:
        return True
    if isinstance(nilai, str):
        return nilai.strip() == ""
    try:
        return bool(pd.isna(nilai))
    except (TypeError, ValueError):
        return False


def _int_positif(nilai):
    if _kosong(nilai):
        return None
    try:
        angka = float(nilai)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(angka) or angka <= 0 or not angka.is_integer():
        return None
    return int(angka)


def validasi_nilai(df: pd.DataFrame) -> tuple[list[dict], list[str]]:
    """Validasi data editor; kembalikan baris bersih dan daftar error."""
    baris_bersih: list[dict] = []
    error: list[str] = []

    for posisi, (_, row) in enumerate(df.iterrows(), start=1):
        semester = row.get("Semester")
        mata_kuliah = row.get("Mata Kuliah")
        sks = row.get("SKS")
        nilai = row.get("Nilai")

        if all(_kosong(x) for x in (semester, mata_kuliah, sks, nilai)):
            continue

        sem = _int_positif(semester)
        sks_angka = _int_positif(sks)
        mk = str(mata_kuliah).strip() if not _kosong(mata_kuliah) else ""
        nilai_teks = str(nilai).strip() if not _kosong(nilai) else ""

        pesan = ""
        if sem is None:
            pesan = "Semester harus bilangan bulat positif."
        elif not mk:
            pesan = "Mata kuliah wajib diisi."
        elif len(mk) > 100:
            pesan = "Nama mata kuliah maksimal 100 karakter."
        elif sks_angka is None:
            pesan = "SKS harus bilangan bulat positif."
        elif nilai_teks not in BOBOT:
            pesan = "Nilai wajib dipilih."

        if pesan:
            error.append(f"Baris {posisi}: {pesan}")
        else:
            baris_bersih.append({
                "Semester": sem,
                "Mata Kuliah": mk,
                "SKS": sks_angka,
                "Nilai": nilai_teks,
            })

    if not baris_bersih and not error:
        error.append("Tambahkan minimal satu mata kuliah, atau muat akun demo.")

    return baris_bersih, error


# ---------------------------------------------------------------------------
# CSV & EXCEL
# ---------------------------------------------------------------------------

def _sel_csv(nilai) -> str:
    if isinstance(nilai, float) and nilai.is_integer():
        teks = str(int(nilai))
    else:
        teks = str("" if nilai is None else nilai)
    if teks.startswith(("=", "+", "-", "@", "\t", "\r")):
        teks = "'" + teks
    return teks


def buat_csv(hasil: dict) -> bytes:
    keluaran = io.StringIO()
    penulis = csv.writer(keluaran, lineterminator="\r\n")
    penulis.writerow(["Semester", "Mata Kuliah", "SKS", "Nilai", "Bobot", "Bobot x SKS"])
    for n in hasil["detail"]:
        penulis.writerow([
            _sel_csv(n["Semester"]),
            _sel_csv(n["Mata Kuliah"]),
            _sel_csv(n["SKS"]),
            _sel_csv(n["Nilai"]),
            _sel_csv(n["Bobot"]),
            _sel_csv(n["Bobot x SKS"]),
        ])
    return keluaran.getvalue().encode("utf-8-sig")


def _isi_sel(ws, baris: int, kolom: int, nilai, angka_format: str | None = None):
    sel = ws.cell(row=baris, column=kolom, value=nilai)
    if isinstance(nilai, str):
        # Paksa sebagai teks supaya teks seperti "=..." tidak menjadi formula.
        sel.data_type = "s"
    if angka_format:
        sel.number_format = angka_format
    return sel


def _header(ws, baris: int, daftar: list[str]) -> None:
    for kolom, teks in enumerate(daftar, start=1):
        sel = ws.cell(row=baris, column=kolom, value=teks)
        sel.fill = HEADER_FILL
        sel.font = HEADER_FONT
        sel.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _lebar_kolom(ws, lebar: list[int]) -> None:
    for kolom, ukuran in enumerate(lebar, start=1):
        ws.column_dimensions[get_column_letter(kolom)].width = ukuran


def buat_excel(profil: dict, hasil: dict) -> bytes:
    wb = Workbook()

    # Sheet 1: profil + ringkasan
    ws = wb.active
    ws.title = "Profil & Ringkasan"
    _header(ws, 1, ["Profil Mahasiswa", "Keterangan"])
    label_nilai = [
        ("Nama Mahasiswa", profil.get("nama") or "-"),
        ("NIM", profil.get("nim") or "-"),
        ("Program Studi", profil.get("prodi") or "-"),
    ]
    for idx, (label, nilai) in enumerate(label_nilai, start=2):
        _isi_sel(ws, idx, 1, label).font = BOLD_FONT
        _isi_sel(ws, idx, 2, nilai)

    baris = 6
    _isi_sel(ws, baris, 1, "Ringkasan Akademik").font = BOLD_FONT
    _isi_sel(ws, baris, 2, "")
    ringkasan = [
        ("IPK", hasil["ipk"], "0.00"),
        ("Total SKS", hasil["total_sks"], None),
        ("Jumlah Mata Kuliah", hasil["jumlah_mk"], None),
        ("Predikat", hasil["predikat"], None),
    ]
    for idx, (label, nilai, fmt) in enumerate(ringkasan, start=baris + 1):
        _isi_sel(ws, idx, 1, label).font = BOLD_FONT
        sel = _isi_sel(ws, idx, 2, nilai, fmt)
        if label == "IPK":
            sel.font = BOLD_FONT
    ws.freeze_panes = "A2"
    _lebar_kolom(ws, [26, 48])

    # Sheet 2: IPS per semester
    ws2 = wb.create_sheet("IPS per Semester")
    _header(ws2, 1, ["Semester", "Jumlah Mata Kuliah", "Total SKS", "IPS"])
    for idx, s in enumerate(hasil["per_semester"], start=2):
        _isi_sel(ws2, idx, 1, s["Semester"])
        _isi_sel(ws2, idx, 2, s["Jumlah Mata Kuliah"])
        _isi_sel(ws2, idx, 3, s["Total SKS"])
        _isi_sel(ws2, idx, 4, round(s["IPS"], 2), "0.00")
    ws2.freeze_panes = "A2"
    _lebar_kolom(ws2, [12, 20, 12, 10])

    # Sheet 3: rincian nilai
    ws3 = wb.create_sheet("Rincian Nilai")
    _header(ws3, 1, ["Semester", "Mata Kuliah", "SKS", "Nilai", "Bobot", "Bobot x SKS"])
    for idx, n in enumerate(hasil["detail"], start=2):
        _isi_sel(ws3, idx, 1, n["Semester"])
        _isi_sel(ws3, idx, 2, n["Mata Kuliah"])
        _isi_sel(ws3, idx, 3, n["SKS"])
        _isi_sel(ws3, idx, 4, n["Nilai"])
        _isi_sel(ws3, idx, 5, n["Bobot"])
        _isi_sel(ws3, idx, 6, n["Bobot x SKS"])
    ws3.freeze_panes = "A2"
    _lebar_kolom(ws3, [12, 38, 8, 8, 10, 14])

    keluaran = io.BytesIO()
    wb.save(keluaran)
    return keluaran.getvalue()


# ---------------------------------------------------------------------------
# APLIKASI STREAMLIT
# ---------------------------------------------------------------------------

_CSS_HALAMAN = """
          /* Padding atas HALAMAN hanya dirapatkan di HP (lihat @media di bawah);
             di laptop tampilan tetap seperti semula. */
          .block-container { max-width: 1100px; padding-top: 1.5rem; padding-bottom: 3rem; }
          h1, h2, h3 { letter-spacing: -0.025em; }
          [data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid #e8ecf4;
            border-radius: 16px;
            padding: 16px 18px;
            box-shadow: 0 4px 16px rgba(30, 41, 59, 0.04);
          }
          [data-testid="stMetricLabel"] p {
            color: #64748b;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            font-size: 0.75rem;
          }
          [data-testid="stMetricValue"] { color: #1e293b; font-weight: 800; }
          [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 16px; }
          .stButton > button, .stDownloadButton > button { border-radius: 10px; font-weight: 600; }
          .stCaption, [data-testid="stCaptionContainer"] { color: #64748b; }

          /* --- BANNER: satu gambar (newbanner.jpeg), selalu utuh (tanpa crop) --- */
          /* Sembunyikan wadah <style> agar tidak menyisakan jarak di atas banner */
          .app-style, [data-testid="stElementContainer"]:has(.app-style) {
            display: none !important;
          }
          [data-testid="stImage"], [data-testid="stImageContainer"] { margin: 0 !important; }
          /* Kunci ukuran gambar: lebar penuh, TINGGI MENGIKUTI RASIO ASLI.
             Gambar dipaksa tampil UTUH: `object-fit: contain` + `height: auto`,
             tanpa max-height, tanpa aspect-ratio, tanpa clip-path, tanpa sudut
             membulat. Jadi tidak ada satu piksel pun yang terpotong. */
          [data-testid="stImage"],
          [data-testid="stImageContainer"] { max-height: none !important; overflow: visible !important; }
          [data-testid="stImage"] img {
            display: block;
            width: 100% !important;
            height: auto !important;
            max-height: none !important;
            max-width: 100% !important;
            aspect-ratio: auto !important;
            object-fit: contain !important;
            object-position: center !important;
            clip-path: none !important;
            border-radius: 0 !important;
          }
          /* Paksa SELURUH rantai wadah banner selebar induknya.
             Streamlit `width="stretch"` menyuntik lebar piksel inline (mis. 504px,
             lebih lebar dari layar HP), lalu container ikut mengecil-mengejar angka
             itu sehingga gambar melebihi layar dan terpotong di kiri/kanan. */
          .st-key-banner,
          .st-key-banner [data-testid="stElementContainer"],
          .st-key-banner [data-testid="stFullScreenFrame"],
          .st-key-banner [width],
          .st-key-banner [data-testid="stImage"],
          .st-key-banner [data-testid="stImageContainer"] {
            width: 100% !important;
            max-width: 100% !important;
            min-width: 0 !important;
            margin-left: 0 !important;
            margin-right: 0 !important;
            overflow: visible !important;
          }
          /* Wadah banner: jangan memotong apa pun (tanpa overflow hidden / radius) */
          .st-key-banner { overflow: visible !important; border-radius: 0 !important; }
          /* Hilangkan padding/margin atas judul agar dekat ke banner */
          h1,
          [data-testid="stHeading"]:has(h1) {
            padding-top: 0 !important;
            margin-top: 0 !important;
          }

          @media (max-width: 640px) {
            /* Header Streamlit menumpuk di atas halaman (position: absolute, 60px)
               sehingga menutupi bagian atas banner. Di HP header disembunyikan
               supaya banner tampil utuh mulai dari tepi paling atas. */
            header[data-testid="stHeader"],
            [data-testid="stToolbar"] { display: none !important; }
            /* Halaman mulai dekat atas layar */
            .block-container {
              padding-top: 0.25rem !important;
              padding-left: 0.75rem !important;
              padding-right: 0.75rem !important;
            }
            /* Banner selebar layar (menembus padding kiri/kanan halaman).
               width calc wajib: flex item tidak otomatis melebar oleh margin negatif.
               Selector memakai nama kunci kontainer (.st-key-banner) karena
               Streamlit 1.50+ tidak lagi memakai testid stElementContainer. */
            .st-key-banner {
              margin-left: -0.75rem !important;
              margin-right: -0.75rem !important;
              width: calc(100% + 1.5rem) !important;
              /* Streamlit memasang max-width:100% pada container -> harus dilepas,
                 kalau tidak lebar tetap terpotong padding halaman. */
              max-width: none !important;
              margin-bottom: 0 !important;         /* jangan dorong/overlap banner */
              overflow: visible !important;
              border-radius: 0 !important;         /* tanpa sudut membulat: tidak ada yang terpotong */
            }
          }
"""


def _style_halaman() -> None:
    """Suntik CSS halaman.

    Penting: CSS dikirim ke st.markdown sebagai SATU BARIS (newline diratakan).
    Kalau dikirim multi-baris, parser markdown memotong blok HTML pada baris
    kosong, lalu sisa CSS ikut tampil sebagai teks biasa di halaman.
    st.html() tidak dipakai karena membuang tag <style> (div jadi kosong).
    """
    css = " ".join(_CSS_HALAMAN.split())
    st.markdown(
        f'<div class="app-style" style="display:none"><style>{css}</style></div>',
        unsafe_allow_html=True,
    )


def _tampilkan_banner() -> None:
    """Pasang banner di paling atas halaman.

    Hanya satu gambar (newbanner.jpeg) dipakai untuk semua ukuran layar;
    CSS (lihat _CSS_HALAMAN) menjaga gambar tampil utuh mengikuti rasio aslinya.
    """
    if not os.path.exists(BANNER):
        return
    with st.container(key="banner"):
        st.image(BANNER, width="stretch")


@st.dialog("Video Tutorial")
def _tampilkan_tutorial() -> None:
    if TUTORIAL_URL:
        st.markdown(
            "Tonton video tutorial berikut untuk melihat panduan penggunaan aplikasi. "
            "Video akan terbuka di YouTube."
        )
        st.link_button("Tonton Video di YouTube", TUTORIAL_URL, type="primary", width="stretch")
    else:
        st.info("Link video tutorial belum tersedia. Silakan hubungi pengelola.")


def _flash() -> None:
    pesan = st.session_state.pop("flash", None)
    if not pesan:
        return
    tipe, teks = pesan
    if tipe == "success":
        st.success(teks)
    else:
        st.error(teks)


def _init_state() -> None:
    if "profil" not in st.session_state:
        st.session_state.profil = {"nama": "", "nim": "", "prodi": ""}
    if "nilai_tersimpan" not in st.session_state:
        st.session_state.nilai_tersimpan = []
    if "editor_version" not in st.session_state:
        st.session_state.editor_version = 0
    if "in_nama" not in st.session_state:
        st.session_state.in_nama = st.session_state.profil["nama"]
    if "in_nim" not in st.session_state:
        st.session_state.in_nim = st.session_state.profil["nim"]
    if "in_prodi" not in st.session_state:
        st.session_state.in_prodi = st.session_state.profil["prodi"]


def _muat_demo() -> None:
    st.session_state.profil = dict(DEMO_PROFIL)
    st.session_state.in_nama = DEMO_PROFIL["nama"]
    st.session_state.in_nim = DEMO_PROFIL["nim"]
    st.session_state.in_prodi = DEMO_PROFIL["prodi"]
    st.session_state.nilai_tersimpan = [dict(n) for n in DEMO_NILAI]
    st.session_state.editor_version += 1
    st.session_state.flash = (
        "success",
        "Akun demo berhasil dimuat. Silakan lihat hasil IPK dan coba unduh rekap Excel.",
    )
    st.rerun()


def _kosongkan_data() -> None:
    st.session_state.profil = {"nama": "", "nim": "", "prodi": ""}
    st.session_state.in_nama = ""
    st.session_state.in_nim = ""
    st.session_state.in_prodi = ""
    st.session_state.nilai_tersimpan = []
    st.session_state.editor_version += 1
    st.session_state.flash = ("success", "Data berhasil dikosongkan. Silakan mulai input nilai baru.")
    st.rerun()


def _nama_berkas(profil: dict, ekstensi: str) -> str:
    nim = re.sub(r"[^A-Za-z0-9_-]", "", str(profil.get("nim", "")))
    return f"rekap_nilai_{nim or 'mahasiswa'}.{ekstensi}"


def main() -> None:
    st.set_page_config(
        page_title="My GPA",
        page_icon="🎓",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    _style_halaman()
    _tampilkan_banner()
    _init_state()
    _flash()

    st.caption(
        "Hitung IPS, IPK, dan predikat secara otomatis. Tanpa login — "
        "isi profil dan nilai, lalu unduh rekap Excel."
    )

    kolom_demo, kolom_video, kolom_reset, kolom_catatan = st.columns(
        [1.2, 1, 1, 2.3], vertical_alignment="center"
    )
    with kolom_demo:
        if st.button("Muat Akun Demo", type="primary", width="stretch", key="btn_demo"):
            _muat_demo()
    with kolom_video:
        if st.button("Video Tutorial", width="stretch", key="btn_tutorial"):
            _tampilkan_tutorial()
    with kolom_reset:
        if st.button("Kosongkan Data", width="stretch", key="btn_reset"):
            _kosongkan_data()
    with kolom_catatan:
        st.caption("Data tersimpan selama sesi ini. Unduh Excel untuk menyimpan rekap secara permanen.")

    if "tutorial_pernah_tampil" not in st.session_state:
        st.session_state.tutorial_pernah_tampil = True
        _tampilkan_tutorial()

    st.divider()

    # ---------------- Profil ----------------
    with st.container(border=True):
        st.subheader("Profil Mahasiswa")
        st.caption("Nama, NIM, dan program studi akan dicantumkan pada rekap Excel.")
        with st.form("form_profil", border=False):
            c1, c2, c3 = st.columns([1.2, 0.8, 1.2])
            c1.text_input("Nama Lengkap", key="in_nama", placeholder="Nama lengkap mahasiswa")
            c2.text_input("NIM", key="in_nim", placeholder="Contoh: 2024001")
            c3.text_input("Program Studi", key="in_prodi", placeholder="Contoh: Teknik Informatika")
            simpan_profil = st.form_submit_button("Simpan Profil", type="primary")

        if simpan_profil:
            nama = st.session_state.in_nama.strip()
            nim = st.session_state.in_nim.strip()
            prodi = st.session_state.in_prodi.strip()
            if nim and not re.fullmatch(r"[A-Za-z0-9]+", nim):
                st.error("NIM hanya boleh berisi huruf dan angka, tanpa spasi atau simbol.")
            else:
                st.session_state.profil = {"nama": nama, "nim": nim, "prodi": prodi}
                st.success("Profil berhasil disimpan.")

    # ---------------- Input nilai ----------------
    with st.container(border=True):
        st.subheader("Input Nilai")
        st.caption(
            "Tambahkan baris dengan tombol + di tabel. Semester dan SKS harus bilangan bulat positif. "
            "Klik Simpan & Hitung IPK setelah selesai."
        )

        kolom_tabel = ["Semester", "Mata Kuliah", "SKS", "Nilai"]
        df_awal = pd.DataFrame(st.session_state.nilai_tersimpan, columns=kolom_tabel)
        edited = st.data_editor(
            df_awal,
            num_rows="dynamic",
            hide_index=True,
            width="stretch",
            key=f"editor_nilai_{st.session_state.editor_version}",
            column_config={
                "Semester": st.column_config.NumberColumn("Semester", min_value=1, step=1, format="%d"),
                "Mata Kuliah": st.column_config.TextColumn("Mata Kuliah", max_chars=100),
                "SKS": st.column_config.NumberColumn("SKS", min_value=1, step=1, format="%d"),
                "Nilai": st.column_config.SelectboxColumn("Nilai", options=DAFTAR_NILAI, required=True),
            },
        )

        if st.button("Simpan & Hitung IPK", type="primary", key="btn_simpan_nilai"):
            baris_baru, error = validasi_nilai(edited)
            if error:
                st.error("  \n".join(error))
            else:
                st.session_state.nilai_tersimpan = baris_baru
                st.success("Nilai berhasil disimpan. Hasil IPK diperbarui di bawah.")

    # ---------------- Hasil ----------------
    st.divider()
    st.subheader("Hasil Kalkulator")
    hasil = hitung_ipk(st.session_state.nilai_tersimpan)
    ada_nilai = hasil["jumlah_mk"] > 0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("IPK", f"{hasil['ipk']:.2f}" if ada_nilai else "—", border=True)
    m2.metric("Total SKS", f"{hasil['total_sks']}", border=True)
    m3.metric("Jumlah Mata Kuliah", f"{hasil['jumlah_mk']}", border=True)
    m4.metric("Predikat", hasil["predikat"] if ada_nilai else "—", border=True)

    if not ada_nilai:
        st.info(
            "Belum ada nilai yang dihitung. Tambahkan nilai di tabel di atas, "
            "atau klik **Muat Akun Demo** untuk melihat contoh lengkap."
        )
        st.caption("Data tersimpan di sesi Streamlit ini. Unduh Excel untuk menyimpan rekap.")
        return

    st.subheader("Grafik IPS per Semester")
    grafik = pd.DataFrame({
        "Semester": [f"Smt {s['Semester']}" for s in hasil["per_semester"]],
        "IPS": [s["IPS"] for s in hasil["per_semester"]],
    }).set_index("Semester")
    st.bar_chart(grafik, color="#4f46e5", height=300, width="stretch")

    st.subheader("IPS per Semester")
    tabel_ips = pd.DataFrame([
        {
            "Semester": s["Semester"],
            "Jumlah Mata Kuliah": s["Jumlah Mata Kuliah"],
            "Total SKS": s["Total SKS"],
            "IPS": f"{s['IPS']:.2f}",
        }
        for s in hasil["per_semester"]
    ])
    st.dataframe(tabel_ips, hide_index=True, width="stretch")

    st.subheader("Rekap Nilai")
    tabel_rincian = pd.DataFrame(hasil["detail"])
    st.dataframe(tabel_rincian, hide_index=True, width="stretch")

    st.subheader("Unduh Rekap")
    berkas_excel = buat_excel(st.session_state.profil, hasil)
    berkas_csv = buat_csv(hasil)
    d1, d2 = st.columns(2)
    with d1:
        st.download_button(
            "Unduh Rekap Excel (.xlsx)",
            data=berkas_excel,
            file_name=_nama_berkas(st.session_state.profil, "xlsx"),
            mime=MIME_XLSX,
            type="primary",
            width="stretch",
            key="download_excel",
        )
    with d2:
        st.download_button(
            "Unduh CSV",
            data=berkas_csv,
            file_name=_nama_berkas(st.session_state.profil, "csv"),
            mime="text/csv;charset=utf-8",
            width="stretch",
            key="download_csv",
        )

    st.caption("Data tersimpan di sesi Streamlit ini. Unduh Excel untuk menyimpan rekap.")


if __name__ == "__main__":
    main()
