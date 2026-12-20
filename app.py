"""
Sistem Informasi Nilai & IPK Mahasiswa
======================================
Aplikasi web (Streamlit) dengan 2 peran pengguna:

1. MAHASISWA  -> login pakai NIM + password (bisa daftar akun sendiri).
                 Bisa MENGINPUT nilai mata kuliahnya sendiri, lalu melihat
                 IPK, IPS, dan rincian nilainya sendiri.
                 TIDAK melihat ranking / data mahasiswa lain.
                 Bisa mengganti password sendiri di tab **Ganti Password**
                 dan reset password sendiri lewat tab **Lupa Password**
                 (pertanyaan keamanan, tanpa email).

2. DOSEN      -> login pakai username + password (akun di database, bisa
                 daftar sendiri; bukan akun demo).
                 Dapat menginput/mengubah nilai mahasiswa, melihat
                 ranking IPK seluruh mahasiswa, dan mengunduh rekap CSV.
                 Bisa mengganti password sendiri di tab **Ganti Password**
                 dan reset password sendiri lewat tab **Lupa Password**.

Tidak ada akun demo. Semua akun dibuat sendiri oleh penggunanya. Password
disimpan sebagai hash SHA-256; akun lama yang masih teks biasa otomatis
di-hash saat login berikutnya.

Cara menjalankan:
    pip install -r requirements.txt
    streamlit run app.py
"""

import hashlib
import os
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

# ---------------------------------------------------------------------------
# 1. KONFIGURASI HALAMAN
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Sistem IPK Mahasiswa",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# 2. KONSTANTA
# ---------------------------------------------------------------------------
# Bobot nilai sesuai ketentuan tugas
BOBOT_NILAI = {"A": 4.0, "AB": 3.5, "B": 3.0, "BC": 2.5, "C": 2.0, "D": 1.0, "E": 0.0}
PILIHAN_NILAI = list(BOBOT_NILAI.keys())

# Predikat kelulusan berdasarkan IPK
PREDIKAT = [
    (3.51, "🏆 Cumlaude"),
    (3.01, "🥇 Sangat Memuaskan"),
    (2.76, "🥈 Memuaskan"),
    (2.00, "🥉 Cukup"),
    (0.00, "⚠️ Kurang"),
]

# Panjang minimal password yang boleh dipakai
MIN_PANJANG_PASSWORD = 6

# Pertanyaan keamanan untuk pemulihan password sendiri (tanpa email)
PERTANYAAN_KEAMANAN = [
    "Nama panggilan masa kecil?",
    "Nama hewan peliharaan pertama?",
    "Kota tempat lahir?",
    "Nama sekolah dasar?",
    "Makanan favorit?",
]


def kode_dosen() -> str:
    """Kode akses untuk mendaftar akun dosen tambahan.

    Diambil dari environment variable / secrets Streamlit bernama `KODE_DOSEN`.
    Bila kosong, pendaftaran dosen tambahan dinonaktifkan (kecuali belum ada
    akun dosen sama sekali, untuk akun dosen pertama).
    """
    kode = os.environ.get("KODE_DOSEN", "").strip()
    if kode:
        return kode
    try:
        return str(st.secrets.get("KODE_DOSEN", "")).strip()
    except Exception:  # secrets belum dibuat
        return ""

# Database SQLite disimpan di folder aplikasi
DB_PATH = Path(__file__).parent / "data_ipk.db"


def tentukan_predikat(ipk: float) -> str:
    """Mengembalikan predikat kelulusan dari nilai IPK."""
    for batas, nama in PREDIKAT:
        if ipk >= batas:
            return nama
    return "-"


def hash_password(password: str) -> str:
    """Mengubah password menjadi hash SHA-256 (tidak disimpan apa adanya)."""
    return hashlib.sha256(password.strip().encode("utf-8")).hexdigest()


def normalisasi_jawaban(jawaban: str) -> str:
    """Merapikan jawaban (huruf kecil, spasi dirapatkan) sebelum di-hash."""
    return " ".join(jawaban.strip().lower().split())


def hash_jawaban(jawaban: str) -> str:
    """Hash SHA-256 untuk jawaban pertanyaan keamanan."""
    return hashlib.sha256(normalisasi_jawaban(jawaban).encode("utf-8")).hexdigest()


def set_flash(pesan: str, tipe: str = "success") -> None:
    """Menyimpan pesan singkat agar tetap tampil setelah halaman di-reload."""
    st.session_state["flash"] = (tipe, pesan)


def tampilkan_flash() -> None:
    """Menampilkan lalu menghapus pesan yang disimpan set_flash()."""
    flash = st.session_state.pop("flash", None)
    if flash:
        tipe, pesan = flash
        getattr(st, tipe if tipe in {"success", "warning", "error", "info"}
                else "info")(pesan)


# ---------------------------------------------------------------------------
# 3. DATABASE (SQLite)
# ---------------------------------------------------------------------------
def koneksi() -> sqlite3.Connection:
    """Membuka koneksi database."""
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


@st.cache_resource
def siapkan_database() -> bool:
    """Membuat tabel database bila belum ada (tanpa akun demo)."""
    with koneksi() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS mahasiswa (
                nim           TEXT PRIMARY KEY,
                nama          TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                pertanyaan    TEXT,
                jawaban_hash  TEXT
            );
            CREATE TABLE IF NOT EXISTS nilai (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                nim         TEXT NOT NULL,
                semester    INTEGER NOT NULL,
                mata_kuliah TEXT NOT NULL,
                sks         INTEGER NOT NULL,
                nilai       TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS dosen (
                username      TEXT PRIMARY KEY,
                nama          TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                pertanyaan    TEXT,
                jawaban_hash  TEXT
            );
            """
        )
        # Migrasi database lama: tambah kolom pertanyaan keamanan bila belum ada
        for tabel in ("mahasiswa", "dosen"):
            kolom = {r[1] for r in conn.execute(f"PRAGMA table_info({tabel})")}
            if "pertanyaan" not in kolom:
                conn.execute(f"ALTER TABLE {tabel} ADD COLUMN pertanyaan TEXT")
            if "jawaban_hash" not in kolom:
                conn.execute(
                    f"ALTER TABLE {tabel} ADD COLUMN jawaban_hash TEXT")

        # Bersihkan akun demo versi lama (password = NIM) yang mungkin masih
        # tersisa di database, supaya NIM tersebut bisa dipakai pemiliknya.
        for nim, nama in (
            ("L300260046", "Aisyah Syifa Kusumastuti"),
            ("L300260047", "Budi Santoso"),
            ("L300260048", "Citra Dewi"),
        ):
            cur = conn.execute(
                "DELETE FROM mahasiswa WHERE nim = ? AND nama = ? "
                "AND password_hash = ?",
                (nim, nama, hash_password(nim)),
            )
            if cur.rowcount:
                conn.execute("DELETE FROM nilai WHERE nim = ?", (nim,))
    return True


# ---------------------------------------------------------------------------
# 4. FUNGSI DATA MAHASISWA
# ---------------------------------------------------------------------------
def daftar_mahasiswa() -> pd.DataFrame:
    """Semua mahasiswa: kolom nim, nama."""
    with koneksi() as conn:
        return pd.read_sql_query(
            "SELECT nim, nama FROM mahasiswa ORDER BY nim", conn
        )


def _berupa_hash(nilai: str) -> bool:
    """True bila isi kolom password sudah berupa hash SHA-256 (64 hex)."""
    nilai = nilai.strip()
    if len(nilai) != 64:
        return False
    try:
        int(nilai, 16)
    except ValueError:
        return False
    return True


def cek_password(conn: sqlite3.Connection, tabel: str, kolom: str,
                 id_user: str, password: str) -> bool:
    """Cocokkan password dengan data di database.

    Bila data lama masih berupa teks biasa (belum di-hash), password yang
    cocok langsung dimigrasikan ke hash SHA-256 saat login berhasil.
    """
    row = conn.execute(
        f"SELECT password_hash FROM {tabel} WHERE {kolom} = ?", (id_user,)
    ).fetchone()
    if row is None:
        return False

    tersimpan = str(row["password_hash"])
    if _berupa_hash(tersimpan):
        return tersimpan == hash_password(password)

    # Akun lama: password masih teks biasa -> cocokkan lalu migrasikan.
    if tersimpan == password or tersimpan == password.strip():
        conn.execute(
            f"UPDATE {tabel} SET password_hash = ? WHERE {kolom} = ?",
            (hash_password(password), id_user),
        )
        return True
    return False


def login_mahasiswa(nim: str, password: str) -> dict | None:
    """Mengembalikan data mahasiswa jika NIM & password benar."""
    nim = nim.strip().upper()
    with koneksi() as conn:
        if not cek_password(conn, "mahasiswa", "nim", nim, password):
            return None
        row = conn.execute(
            "SELECT nim, nama FROM mahasiswa WHERE nim = ?", (nim,)
        ).fetchone()
    return dict(row) if row else None


def tambah_mahasiswa(nim: str, nama: str, password: str,
                     pertanyaan: str = "", jawaban: str = "") -> bool:
    """Menambah mahasiswa baru. False jika NIM sudah terdaftar."""
    try:
        with koneksi() as conn:
            conn.execute(
                "INSERT INTO mahasiswa "
                "(nim, nama, password_hash, pertanyaan, jawaban_hash) "
                "VALUES (?, ?, ?, ?, ?)",
                (nim.strip().upper(), nama.strip(), hash_password(password),
                 pertanyaan or None, hash_jawaban(jawaban) if jawaban else None),
            )
        return True
    except sqlite3.IntegrityError:
        return False


def reset_password(nim: str, password_baru: str) -> None:
    with koneksi() as conn:
        conn.execute(
            "UPDATE mahasiswa SET password_hash = ? WHERE nim = ?",
            (hash_password(password_baru), nim),
        )


def hapus_mahasiswa(nim: str) -> None:
    with koneksi() as conn:
        conn.execute("DELETE FROM nilai WHERE nim = ?", (nim,))
        conn.execute("DELETE FROM mahasiswa WHERE nim = ?", (nim,))


# ---------------------------------------------------------------------------
# 4b. FUNGSI AKUN DOSEN (tersimpan di database, bukan akun demo)
# ---------------------------------------------------------------------------
def ada_dosen() -> bool:
    """True bila sudah ada minimal satu akun dosen di database."""
    with koneksi() as conn:
        return conn.execute("SELECT COUNT(*) FROM dosen").fetchone()[0] > 0


def login_dosen(username: str, password: str) -> dict | None:
    """Mengembalikan data dosen jika username & password benar."""
    username = username.strip().lower()
    with koneksi() as conn:
        if not cek_password(conn, "dosen", "username", username, password):
            return None
        row = conn.execute(
            "SELECT username, nama FROM dosen WHERE username = ?", (username,)
        ).fetchone()
    return dict(row) if row else None


def tambah_dosen(username: str, nama: str, password: str,
                 pertanyaan: str = "", jawaban: str = "") -> bool:
    """Membuat akun dosen baru. False jika username sudah dipakai."""
    try:
        with koneksi() as conn:
            conn.execute(
                "INSERT INTO dosen "
                "(username, nama, password_hash, pertanyaan, jawaban_hash) "
                "VALUES (?, ?, ?, ?, ?)",
                (username.strip().lower(), nama.strip(), hash_password(password),
                 pertanyaan or None, hash_jawaban(jawaban) if jawaban else None),
            )
        return True
    except sqlite3.IntegrityError:
        return False


def reset_password_dosen(username: str, password_baru: str) -> bool:
    """Reset password dosen (dipakai fitur lupa password + KODE_DOSEN)."""
    with koneksi() as conn:
        cur = conn.execute(
            "UPDATE dosen SET password_hash = ? WHERE username = ?",
            (hash_password(password_baru), username.strip().lower()),
        )
        return cur.rowcount > 0


# Tabel & kolom identitas yang boleh dipakai fungsi ganti_password()
AKUN_TABEL = {
    "mahasiswa": ("mahasiswa", "nim"),
    "dosen": ("dosen", "username"),
}


def ganti_password(peran: str, id_user: str, password_lama: str,
                   password_baru: str) -> bool:
    """Mengganti password milik sendiri setelah password lama diverifikasi.

    Mengembalikan False bila password lama salah.
    """
    tabel, kolom = AKUN_TABEL[peran]
    with koneksi() as conn:
        if not cek_password(conn, tabel, kolom, id_user, password_lama):
            return False
        conn.execute(
            f"UPDATE {tabel} SET password_hash = ? WHERE {kolom} = ?",
            (hash_password(password_baru), id_user),
        )
    return True


def ambil_pertanyaan(peran: str, id_user: str) -> str | None:
    """Pertanyaan keamanan akun, atau None bila belum diatur/tidak ada."""
    tabel, kolom = AKUN_TABEL[peran]
    with koneksi() as conn:
        row = conn.execute(
            f"SELECT pertanyaan FROM {tabel} WHERE {kolom} = ?", (id_user,)
        ).fetchone()
    return row["pertanyaan"] if row and row["pertanyaan"] else None


def simpan_pertanyaan_keamanan(peran: str, id_user: str,
                               pertanyaan: str, jawaban: str) -> None:
    """Menyimpan/mengganti pertanyaan keamanan akun."""
    tabel, kolom = AKUN_TABEL[peran]
    with koneksi() as conn:
        conn.execute(
            f"UPDATE {tabel} SET pertanyaan = ?, jawaban_hash = ? "
            f"WHERE {kolom} = ?",
            (pertanyaan, hash_jawaban(jawaban), id_user),
        )


def reset_password_dengan_jawaban(peran: str, id_user: str, jawaban: str,
                                  password_baru: str) -> bool:
    """Reset password setelah jawaban pertanyaan keamanan benar."""
    tabel, kolom = AKUN_TABEL[peran]
    with koneksi() as conn:
        row = conn.execute(
            f"SELECT jawaban_hash FROM {tabel} WHERE {kolom} = ?", (id_user,)
        ).fetchone()
        if not row or not row["jawaban_hash"]:
            return False
        if row["jawaban_hash"] != hash_jawaban(jawaban):
            return False
        conn.execute(
            f"UPDATE {tabel} SET password_hash = ? WHERE {kolom} = ?",
            (hash_password(password_baru), id_user),
        )
    return True


def akun_ada(peran: str, id_user: str) -> bool:
    """True bila akun dengan NIM/username tersebut terdaftar."""
    tabel, kolom = AKUN_TABEL[peran]
    with koneksi() as conn:
        row = conn.execute(
            f"SELECT 1 FROM {tabel} WHERE {kolom} = ?", (id_user,)
        ).fetchone()
    return row is not None


# ---------------------------------------------------------------------------
# 5. FUNGSI DATA NILAI
# ---------------------------------------------------------------------------
def nilai_mahasiswa(nim: str) -> pd.DataFrame:
    """Nilai milik satu mahasiswa."""
    with koneksi() as conn:
        return pd.read_sql_query(
            "SELECT semester, mata_kuliah, sks, nilai FROM nilai "
            "WHERE nim = ? ORDER BY semester, id",
            conn,
            params=(nim,),
        )


def semua_nilai() -> pd.DataFrame:
    """Semua nilai + nama mahasiswa (untuk dosen)."""
    with koneksi() as conn:
        return pd.read_sql_query(
            "SELECT n.nim, m.nama, n.semester, n.mata_kuliah, n.sks, n.nilai "
            "FROM nilai n JOIN mahasiswa m ON m.nim = n.nim "
            "ORDER BY n.nim, n.semester, n.id",
            conn,
        )


def simpan_nilai(nim: str, df: pd.DataFrame) -> None:
    """Mengganti seluruh baris nilai milik satu mahasiswa."""
    with koneksi() as conn:
        conn.execute("DELETE FROM nilai WHERE nim = ?", (nim,))
        conn.executemany(
            "INSERT INTO nilai (nim, semester, mata_kuliah, sks, nilai) "
            "VALUES (?, ?, ?, ?, ?)",
            [
                (nim, int(r.semester), str(r.mata_kuliah), int(r.sks), str(r.nilai))
                for r in df.itertuples()
            ],
        )


# ---------------------------------------------------------------------------
# 6. PERHITUNGAN IPK / IPS
# ---------------------------------------------------------------------------
def hitung(df: pd.DataFrame) -> dict:
    """Menghitung IPK, IPS per semester, dan rincian tiap mata kuliah."""
    df = df.copy()
    df["bobot"] = df["nilai"].map(BOBOT_NILAI).astype(float)
    df["mutu"] = df["bobot"] * df["sks"]

    total_sks = int(df["sks"].sum())
    total_mutu = float(df["mutu"].sum())
    # Rumus IPK = total (bobot x SKS) / total SKS
    ipk = total_mutu / total_sks if total_sks > 0 else 0.0

    ips = (
        df.groupby("semester", as_index=False)
        .agg(**{"sks": ("sks", "sum"), "mutu": ("mutu", "sum"),
                "jumlah_mk": ("mata_kuliah", "count")})
        .sort_values("semester")
    )
    ips["ips"] = (ips["mutu"] / ips["sks"]).round(2)

    return {
        "rincian": df,
        "ipk": ipk,
        "total_sks": total_sks,
        "total_mutu": total_mutu,
        "jumlah_mk": int(len(df)),
        "ips": ips,
    }


def rekap_ipk() -> pd.DataFrame:
    """Rekap IPK + peringkat seluruh mahasiswa (khusus dosen)."""
    mhs = daftar_mahasiswa()
    semua = semua_nilai()
    baris = []
    for r in mhs.itertuples():
        data = semua[semua["nim"] == r.nim]
        if data.empty:
            baris.append({"NIM": r.nim, "Nama": r.nama, "Total SKS": 0,
                          "Jumlah MK": 0, "IPK": 0.0, "Predikat": "Belum ada nilai"})
            continue
        h = hitung(data)
        baris.append({"NIM": r.nim, "Nama": r.nama, "Total SKS": h["total_sks"],
                      "Jumlah MK": h["jumlah_mk"], "IPK": round(h["ipk"], 2),
                      "Predikat": tentukan_predikat(h["ipk"])})
    df = pd.DataFrame(baris).sort_values("IPK", ascending=False, ignore_index=True)
    df.insert(0, "Peringkat", range(1, len(df) + 1))
    return df


def csv_bytes(df: pd.DataFrame) -> bytes:
    """Mengubah DataFrame ke CSV (pakai BOM agar rapi di Excel)."""
    return df.to_csv(index=False).encode("utf-8-sig")


# ---------------------------------------------------------------------------
# 7. LOGIN
# ---------------------------------------------------------------------------
siapkan_database()

if "user" not in st.session_state:
    st.session_state.user = None


def logout() -> None:
    st.session_state.user = None
    st.rerun()


def tab_ganti_password(user: dict) -> None:
    """Tab Ganti Password: ganti password + atur pertanyaan keamanan.

    Password lama wajib benar. Password baru minimal 6 karakter, harus sama
    dengan konfirmasinya, dan tidak boleh sama dengan password lama. Hasil
    (sukses/gagal) ditampilkan lewat flash message milik aplikasi.
    """
    _form_ganti_password(user)
    st.divider()
    _form_pertanyaan_keamanan(user)


def _form_ganti_password(user: dict) -> None:
    peran = user["role"]
    id_user = user["nim"] if peran == "mahasiswa" else user["username"]

    st.markdown("Ganti password akunmu sendiri. Masukkan **password lama** "
                "untuk memastikan akun ini benar milikmu.")
    st.caption("Password disimpan dalam bentuk hash SHA-256, bukan teks biasa.")

    with st.form("form_ganti_password", clear_on_submit=True):
        lama = st.text_input("Password lama", type="password",
                             key="ganti_lama")
        baru = st.text_input("Password baru", type="password", key="ganti_baru",
                             help=f"Minimal {MIN_PANJANG_PASSWORD} karakter "
                                  "dan berbeda dari password lama")
        konfirmasi = st.text_input("Konfirmasi password baru",
                                   type="password", key="ganti_konfirmasi")
        kirim = st.form_submit_button("🔑 Simpan password baru",
                                      type="primary", width="stretch")
    if not kirim:
        return

    if not lama or not baru or not konfirmasi:
        set_flash("⚠️ Semua kolom wajib diisi.", "warning")
    elif len(baru) < MIN_PANJANG_PASSWORD:
        set_flash(f"❌ Password baru minimal {MIN_PANJANG_PASSWORD} karakter.",
                  "error")
    elif baru == lama:
        set_flash("❌ Password baru tidak boleh sama dengan password lama.",
                  "error")
    elif baru != konfirmasi:
        set_flash("❌ Konfirmasi password baru tidak sama dengan password baru.",
                  "error")
    elif not ganti_password(peran, id_user, lama, baru):
        set_flash("❌ Password lama salah. Password tidak diubah.", "error")
    else:
        set_flash("✅ Password berhasil diganti. Gunakan password baru saat "
                  "login berikutnya.", "success")
    st.rerun()


def _form_pertanyaan_keamanan(user: dict) -> None:
    """Atur pertanyaan keamanan untuk pemulihan password tanpa email."""
    peran = user["role"]
    id_user = user["nim"] if peran == "mahasiswa" else user["username"]

    st.markdown("### 🛟 Pertanyaan keamanan")
    st.caption("Dipakai saat kamu lupa password (tab *Lupa Password* di "
               "halaman login). Jawaban disimpan sebagai hash.")
    sekarang = ambil_pertanyaan(peran, id_user)
    if sekarang:
        st.info(f"Pertanyaan saat ini: **{sekarang}**")
    else:
        st.warning("⚠️ Belum ada pertanyaan keamanan. Atur sekarang supaya "
                   "kamu bisa reset password sendiri saat lupa.")

    index = (PERTANYAAN_KEAMANAN.index(sekarang)
             if sekarang in PERTANYAAN_KEAMANAN else 0)
    with st.form("form_pertanyaan_keamanan", clear_on_submit=True):
        pertanyaan = st.selectbox("Pertanyaan keamanan", PERTANYAAN_KEAMANAN,
                                  index=index, key="keamanan_pertanyaan")
        jawaban = st.text_input("Jawaban", type="password",
                                key="keamanan_jawaban")
        kirim = st.form_submit_button("💾 Simpan pertanyaan keamanan",
                                      width="stretch")
    if not kirim:
        return
    if not jawaban.strip():
        set_flash("⚠️ Jawaban wajib diisi.", "warning")
    else:
        simpan_pertanyaan_keamanan(peran, id_user, pertanyaan, jawaban)
        set_flash("✅ Pertanyaan keamanan disimpan. Kamu bisa reset password "
                  "sendiri lewat tab Lupa Password.", "success")
    st.rerun()


def tab_lupa_password() -> None:
    """Tab Lupa Password: reset password dengan pertanyaan keamanan."""
    st.caption("Lupa password? Masukkan NIM/username, jawab pertanyaan "
               "keamananmu, lalu tentukan password baru.")

    jenis = st.radio("Jenis akun", ["Mahasiswa", "Dosen"],
                     horizontal=True, key="lupa_peran")
    peran = "mahasiswa" if jenis == "Mahasiswa" else "dosen"
    label = "NIM" if peran == "mahasiswa" else "Username dosen"
    id_user = st.text_input(label, key="lupa_id").strip()
    id_user = id_user.upper() if peran == "mahasiswa" else id_user.lower()

    if not id_user:
        st.info("Masukkan NIM/username dulu untuk melihat pertanyaan keamanan.")
        return

    pertanyaan = ambil_pertanyaan(peran, id_user)
    if pertanyaan is None:
        st.warning("⚠️ Akun tidak ditemukan atau belum mengatur pertanyaan "
                   "keamanan. Mahasiswa: minta dosen mereset password di tab "
                   "*Data Mahasiswa*. Dosen: minta pemilik aplikasi mereset.")
        return

    st.info(f"Pertanyaan keamanan: **{pertanyaan}**")
    with st.form("form_lupa_password", clear_on_submit=True):
        jawaban = st.text_input("Jawaban", type="password", key="lupa_jawaban")
        baru = st.text_input("Password baru", type="password", key="lupa_baru",
                             help=f"Minimal {MIN_PANJANG_PASSWORD} karakter")
        ulang = st.text_input("Ulangi password baru", type="password",
                              key="lupa_ulang")
        kirim = st.form_submit_button("🔓 Reset password", type="primary",
                                      width="stretch")
    if not kirim:
        return

    if not jawaban or not baru or not ulang:
        set_flash("⚠️ Semua kolom wajib diisi.", "warning")
    elif len(baru) < MIN_PANJANG_PASSWORD:
        set_flash(f"❌ Password baru minimal {MIN_PANJANG_PASSWORD} karakter.",
                  "error")
    elif baru != ulang:
        set_flash("❌ Password baru dan ulangi password tidak sama.", "error")
    elif not reset_password_dengan_jawaban(peran, id_user, jawaban, baru):
        set_flash("❌ Jawaban pertanyaan keamanan salah.", "error")
    else:
        set_flash(f"✅ Password {id_user} berhasil direset. Silakan login "
                  "dengan password baru.", "success")
    st.rerun()


def halaman_login() -> None:
    """Halaman login: form mahasiswa dan dosen dipisah, plus pendaftaran.

    Tidak ada akun demo — semua akun dibuat sendiri oleh penggunanya.
    """
    st.title("🎓 Sistem Informasi Nilai & IPK")
    st.caption("Silakan masuk dengan akunmu. Belum punya akun? Daftar dulu "
               "di tab yang tersedia. Tidak ada akun demo.")
    tampilkan_flash()

    (tab_mhs, tab_dosen, tab_daftar_mhs, tab_daftar_dosen,
     tab_lupa) = st.tabs(
        ["🎓 Login Mahasiswa", "👨‍🏫 Login Dosen",
         "📝 Daftar Mahasiswa", "🧑‍🏫 Daftar Dosen", "🔓 Lupa Password"]
    )

    with tab_mhs:
        with st.form("form_login_mahasiswa"):
            nim = st.text_input("NIM", placeholder="contoh: L300260049",
                                key="login_nim")
            pw = st.text_input("Password", type="password",
                               key="login_pw_mhs")
            masuk = st.form_submit_button("Masuk sebagai Mahasiswa",
                                          type="primary", width="stretch")
        if masuk:
            nim = nim.strip().upper()
            data = login_mahasiswa(nim, pw)
            if data:
                st.session_state.user = {"role": "mahasiswa", **data}
                st.rerun()
            elif akun_ada("mahasiswa", nim):
                st.error("❌ Password salah untuk NIM tersebut. Coba lagi, "
                         "atau pakai tab *Lupa Password*.")
            else:
                st.error("❌ NIM belum terdaftar. Daftar dulu di tab "
                         "*Daftar Mahasiswa*. Kalau kamu yakin sudah pernah "
                         "daftar, kemungkinan data aplikasi ter-reset saat "
                         "app restart — silakan daftar ulang.")

    with tab_dosen:
        with st.form("form_login_dosen"):
            username = st.text_input("Username dosen",
                                     key="login_username_dosen")
            pw = st.text_input("Password dosen", type="password",
                               key="login_pw_dosen")
            masuk = st.form_submit_button("Masuk sebagai Dosen",
                                          type="primary", width="stretch")
        if masuk:
            data = login_dosen(username, pw)
            if data:
                st.session_state.user = {"role": "dosen", **data}
                st.rerun()
            elif akun_ada("dosen", username.strip().lower()):
                st.error("❌ Password salah untuk username tersebut. Coba "
                         "lagi, atau pakai tab *Lupa Password*.")
            else:
                st.error("❌ Username dosen belum terdaftar. Daftar dulu di "
                         "tab *Daftar Dosen*. Kalau kamu yakin sudah pernah "
                         "daftar, kemungkinan data aplikasi ter-reset saat "
                         "app restart — silakan daftar ulang.")
        st.caption("Akun dosen tersimpan di database. Lupa password? Buka "
                   "menu **🔑 Lupa password dosen** di bawah.")

        with st.expander("🔑 Lupa password dosen?"):
            kode = kode_dosen()
            if not kode:
                st.info("Fitur ini membutuhkan `KODE_DOSEN` yang diatur "
                        "pemilik aplikasi di *secrets* Streamlit / "
                        "environment variable.")
            else:
                with st.form("form_lupa_password_dosen"):
                    uname = st.text_input("Username dosen")
                    pw1 = st.text_input("Password baru", type="password",
                                        help=f"Minimal {MIN_PANJANG_PASSWORD}"
                                             " karakter")
                    pw2 = st.text_input("Ulangi password baru",
                                        type="password")
                    kode_in = st.text_input("Kode akses dosen",
                                            type="password")
                    kirim = st.form_submit_button("🔑 Reset password",
                                                  width="stretch")
                if kirim:
                    if not uname.strip() or not pw1 or not pw2 or not kode_in:
                        st.warning("⚠️ Semua kolom wajib diisi.")
                    elif kode_in.strip() != kode:
                        st.error("❌ Kode akses dosen salah.")
                    elif len(pw1) < MIN_PANJANG_PASSWORD:
                        st.error(f"❌ Password minimal "
                                 f"{MIN_PANJANG_PASSWORD} karakter.")
                    elif pw1 != pw2:
                        st.error("❌ Password baru dan ulangi password tidak "
                                 "sama.")
                    elif reset_password_dosen(uname, pw1):
                        st.success("✅ Password dosen berhasil direset. "
                                   "Silakan login dengan password baru.")
                    else:
                        st.error("❌ Username dosen tidak terdaftar.")

    with tab_daftar_mhs:
        st.caption("Belum punya akun? Daftar dulu di sini, lalu login.")
        with st.form("form_daftar_mahasiswa", clear_on_submit=True):
            nim_baru = st.text_input("NIM", placeholder="contoh: L300260049",
                                     key="daftar_nim")
            nama_baru = st.text_input("Nama lengkap", key="daftar_nama")
            pw_baru = st.text_input("Password", type="password",
                                    key="daftar_pw",
                                    help=f"Minimal {MIN_PANJANG_PASSWORD} "
                                         "karakter")
            pw_ulang = st.text_input("Ulangi password", type="password",
                                     key="daftar_pw2")
            pertanyaan = st.selectbox("Pertanyaan keamanan",
                                      PERTANYAAN_KEAMANAN, key="daftar_q",
                                      help="Dipakai untuk reset password "
                                           "sendiri saat lupa")
            jawaban = st.text_input("Jawaban pertanyaan keamanan",
                                    type="password", key="daftar_ans")
            daftar = st.form_submit_button("Daftar sebagai Mahasiswa",
                                           type="primary", width="stretch")
        if daftar:
            nim_baru = nim_baru.strip().upper()
            if not nim_baru or not nama_baru.strip() or not pw_baru:
                st.warning("⚠️ NIM, nama, dan password wajib diisi.")
            elif not jawaban.strip():
                st.warning("⚠️ Jawaban pertanyaan keamanan wajib diisi.")
            elif len(pw_baru) < MIN_PANJANG_PASSWORD:
                st.error(f"❌ Password minimal {MIN_PANJANG_PASSWORD} karakter.")
            elif pw_baru != pw_ulang:
                st.error("❌ Password dan ulangi password tidak sama.")
            elif tambah_mahasiswa(nim_baru, nama_baru, pw_baru,
                                  pertanyaan, jawaban):
                st.success(f"✅ Akun {nim_baru} berhasil dibuat. "
                           "Silakan login di tab *Login Mahasiswa*.")
            else:
                st.error("❌ NIM sudah terdaftar. Gunakan tab Login Mahasiswa.")

    with tab_daftar_dosen:
        kode = kode_dosen()
        boleh_daftar = bool(kode) or not ada_dosen()
        if not boleh_daftar:
            st.info("Pendaftaran dosen tambahan sedang dinonaktifkan. "
                    "Pemilik aplikasi bisa mengaktifkannya dengan mengisi "
                    "`KODE_DOSEN` di *secrets* Streamlit / environment "
                    "variable.")
        else:
            if not kode:
                st.warning("⚠️ Belum ada akun dosen dan `KODE_DOSEN` belum "
                           "diatur. Akun dosen **pertama** yang dibuat di "
                           "sini menjadi pemilik aplikasi — segera buat "
                           "setelah aplikasi di-deploy, lalu isi "
                           "`KODE_DOSEN` agar orang lain tidak bisa "
                           "mendaftar sebagai dosen.")
            else:
                st.caption("Masukkan kode akses dosen untuk membuat akun "
                           "baru.")

            with st.form("form_daftar_dosen", clear_on_submit=True):
                username_baru = st.text_input("Username dosen",
                                              placeholder="contoh: dosen_budi",
                                              key="dosen_daftar_username")
                nama_dosen = st.text_input("Nama lengkap dosen",
                                           key="dosen_daftar_nama")
                pw_baru = st.text_input("Password", type="password",
                                        key="dosen_daftar_pw",
                                        help=f"Minimal {MIN_PANJANG_PASSWORD} "
                                             "karakter")
                pw_ulang = st.text_input("Ulangi password", type="password",
                                         key="dosen_daftar_pw2")
                pertanyaan = st.selectbox("Pertanyaan keamanan",
                                          PERTANYAAN_KEAMANAN,
                                          key="dosen_daftar_q")
                jawaban = st.text_input("Jawaban pertanyaan keamanan",
                                        type="password",
                                        key="dosen_daftar_ans")
                kode_input = st.text_input("Kode akses dosen",
                                           type="password",
                                           key="dosen_daftar_kode")
                daftar = st.form_submit_button("Daftar sebagai Dosen",
                                               type="primary",
                                               width="stretch")
            if daftar:
                username_baru = username_baru.strip().lower()
                if not username_baru or not nama_dosen.strip() or not pw_baru:
                    st.warning("⚠️ Username, nama, dan password wajib diisi.")
                elif " " in username_baru:
                    st.error("❌ Username tidak boleh mengandung spasi.")
                elif not jawaban.strip():
                    st.warning("⚠️ Jawaban pertanyaan keamanan wajib diisi.")
                elif len(pw_baru) < MIN_PANJANG_PASSWORD:
                    st.error(f"❌ Password minimal {MIN_PANJANG_PASSWORD} "
                             "karakter.")
                elif pw_baru != pw_ulang:
                    st.error("❌ Password dan ulangi password tidak sama.")
                elif kode and kode_input.strip() != kode:
                    st.error("❌ Kode akses dosen salah.")
                elif tambah_dosen(username_baru, nama_dosen, pw_baru,
                                  pertanyaan, jawaban):
                    st.success(f"✅ Akun dosen {username_baru} berhasil "
                               "dibuat. Silakan login di tab *Login Dosen*.")
                else:
                    st.error("❌ Username dosen sudah terdaftar.")

    with tab_lupa:
        tab_lupa_password()


# ---------------------------------------------------------------------------
# 8. TAMPILAN HASIL MILIK MAHASISWA (tanpa ranking)
# ---------------------------------------------------------------------------
def tampilkan_hasil_mahasiswa(nim: str, nama: str) -> None:
    data = nilai_mahasiswa(nim)

    st.subheader(f"👋 Halo, {nama}")
    st.caption(f"NIM: {nim}")

    if data.empty:
        st.info("📭 Belum ada nilai. Buka tab **✍️ Input Nilai Saya** untuk "
                "mengisi mata kuliah, SKS, dan nilaimu.")
        return

    h = hitung(data)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("IPK", f"{h['ipk']:.2f}")
    k2.metric("Total SKS", h["total_sks"])
    k3.metric("Jumlah Mata Kuliah", h["jumlah_mk"])
    k4.metric("Predikat", tentukan_predikat(h["ipk"]))
    st.progress(min(h["ipk"] / 4.0, 1.0), text=f"IPK {h['ipk']:.2f} dari 4.00")
    st.caption("Catatan: halaman ini hanya menampilkan nilai milikmu sendiri.")

    st.markdown("### 📈 Indeks Prestasi Semester (IPS)")
    tabel_ips = h["ips"][["semester", "jumlah_mk", "sks", "ips"]].rename(
        columns={"semester": "Semester", "jumlah_mk": "Jumlah MK",
                 "sks": "Total SKS", "ips": "IPS"}
    )
    tabel_ips["Semester"] = tabel_ips["Semester"].astype(int).astype(str)
    st.dataframe(tabel_ips, hide_index=True, width="stretch")

    grafik = h["ips"].copy()
    grafik["semester"] = grafik["semester"].astype(int).astype(str)
    st.bar_chart(grafik.set_index("semester")[["ips"]], y="ips",
                 height=300, width="stretch")

    with st.expander("🧾 Rincian perhitungan tiap mata kuliah"):
        rincian = h["rincian"][["semester", "mata_kuliah", "sks", "nilai",
                                "bobot", "mutu"]].rename(
            columns={"semester": "Semester", "mata_kuliah": "Mata Kuliah",
                     "sks": "SKS", "nilai": "Nilai", "bobot": "Bobot",
                     "mutu": "Bobot × SKS"}
        )
        st.dataframe(rincian, hide_index=True, width="stretch")
        st.caption(f"Total mutu = {h['total_mutu']:.2f} · Total SKS = "
                   f"{h['total_sks']} · IPK = {h['ipk']:.2f}")
        st.download_button(
            "⬇️ Unduh rincian saya (CSV)",
            data=csv_bytes(rincian),
            file_name=f"rincian_{nim}.csv",
            mime="text/csv",
        )


def tab_input_nilai_sendiri(user: dict) -> None:
    """Mahasiswa menginput sendiri mata kuliah, SKS, dan nilainya."""
    nim = user["nim"]
    st.markdown(
        "Isi mata kuliah, **SKS**, dan **nilai** milikmu. Klik ikon **＋** di "
        "bawah tabel untuk menambah baris, lalu tekan **💾 Simpan & Hitung IPK**."
    )
    st.caption("Nilai yang kamu simpan akan menggantikan nilai lamamu "
               "untuk mata kuliah yang sama.")

    data_lama = nilai_mahasiswa(nim).rename(
        columns={"semester": "Semester", "mata_kuliah": "Mata Kuliah",
                 "sks": "SKS", "nilai": "Nilai"}
    )

    kunci = f"editor_mhs_{nim}"
    data_edit = editor_nilai(data_lama, kunci)

    with st.expander("ℹ️ Skala bobot nilai"):
        st.dataframe(
            pd.DataFrame({"Nilai": PILIHAN_NILAI,
                          "Bobot": [BOBOT_NILAI[n] for n in PILIHAN_NILAI]}),
            hide_index=True, width="content",
        )

    c1, c2 = st.columns([1, 1])
    with c1:
        simpan = st.button("💾 Simpan & Hitung IPK", type="primary",
                           width="stretch")
    with c2:
        st.caption("Mengosongkan tabel = semua nilai milikmu dihapus.")

    if simpan:
        bersih = rapikan_nilai(data_edit)
        masalah = validasi_nilai(bersih)
        if masalah:
            st.warning("⚠️ Data belum lengkap:")
            for m in masalah:
                st.markdown(f"- {m}")
        else:
            simpan_nilai(nim, bersih)
            st.session_state.pop(kunci, None)
            set_flash(f"✅ Nilai berhasil disimpan. Lihat IPK-mu di tab "
                      f"**📊 Nilai Saya**.")
            st.rerun()


def halaman_mahasiswa(user: dict) -> None:
    """Halaman mahasiswa: input nilai sendiri + lihat IPK miliknya."""
    st.title("🎓 Dasbor Mahasiswa")
    st.caption(f"Masuk sebagai **{user['nama']}** · NIM {user['nim']}")
    tampilkan_flash()

    t1, t2, t3 = st.tabs(
        ["📊 Nilai Saya", "✍️ Input Nilai Saya", "🔑 Ganti Password"]
    )
    with t1:
        tampilkan_hasil_mahasiswa(user["nim"], user["nama"])
    with t2:
        tab_input_nilai_sendiri(user)
    with t3:
        tab_ganti_password(user)


# ---------------------------------------------------------------------------
# 9. TAMPILAN DOSEN
# ---------------------------------------------------------------------------
def rapikan_nilai(df: pd.DataFrame) -> pd.DataFrame:
    """Membersihkan hasil editan tabel: buang baris kosong & rapikan tipe."""
    df = df.dropna(how="all").copy()
    if df.empty:
        return df
    df["Mata Kuliah"] = df["Mata Kuliah"].astype("string").str.strip()
    df["Nilai"] = df["Nilai"].astype("string").str.upper().str.strip()
    df["Semester"] = pd.to_numeric(df["Semester"], errors="coerce")
    df["SKS"] = pd.to_numeric(df["SKS"], errors="coerce")
    return df.rename(
        columns={"Semester": "semester", "Mata Kuliah": "mata_kuliah",
                 "SKS": "sks", "Nilai": "nilai"}
    )


def validasi_nilai(df: pd.DataFrame) -> list[str]:
    """Mengembalikan daftar pesan bila data nilai belum lengkap."""
    masalah = []
    if df.empty:
        return masalah  # tabel kosong = semua nilai dihapus (boleh)

    if df[["semester", "sks"]].isna().any().any():
        masalah.append("Kolom **Semester** dan **SKS** wajib diisi.")
    if (df["mata_kuliah"].isna() | (df["mata_kuliah"] == "")).any():
        masalah.append("Kolom **Mata Kuliah** wajib diisi.")
    if ~df["nilai"].isin(PILIHAN_NILAI).all():
        masalah.append("Kolom **Nilai** wajib dipilih (A, AB, B, BC, C, D, E).")
    if not df["sks"].isna().any() and (df["sks"] <= 0).any():
        masalah.append("Nilai **SKS** harus lebih besar dari 0.")
    return masalah


def konfigurasi_kolom_nilai() -> dict:
    """Pengaturan kolom untuk tabel input nilai (dipakai dosen & mahasiswa)."""
    return {
        "Semester": st.column_config.NumberColumn(
            "Semester", min_value=1, max_value=14, step=1,
            format="%d", required=True),
        "Mata Kuliah": st.column_config.TextColumn(
            "Mata Kuliah", required=True),
        "SKS": st.column_config.NumberColumn(
            "SKS", min_value=1, max_value=6, step=1,
            format="%d", required=True),
        "Nilai": st.column_config.SelectboxColumn(
            "Nilai", options=PILIHAN_NILAI, required=True),
    }


def editor_nilai(data_lama: pd.DataFrame, kunci: str) -> pd.DataFrame:
    """Tabel input nilai dengan baris yang bisa ditambah/dihapus."""
    return st.data_editor(
        data_lama,
        num_rows="dynamic",
        width="stretch",
        hide_index=True,
        key=kunci,
        column_config=konfigurasi_kolom_nilai(),
    )


def tab_input_nilai() -> None:
    """Dosen memilih mahasiswa lalu menginput nilainya."""
    st.markdown("Pilih mahasiswa, lalu isi nilainya. Baris bisa ditambah/dihapus.")

    mhs = daftar_mahasiswa()
    if mhs.empty:
        st.warning("Belum ada mahasiswa. Tambahkan dulu di tab **Data Mahasiswa**.")
        return

    opsi = {f"{r.nim} — {r.nama}": r.nim for r in mhs.itertuples()}
    label = st.selectbox("Mahasiswa", list(opsi.keys()))
    nim = opsi[label]

    data_lama = nilai_mahasiswa(nim).rename(
        columns={"semester": "Semester", "mata_kuliah": "Mata Kuliah",
                 "sks": "SKS", "nilai": "Nilai"}
    )

    kunci_editor = f"editor_{nim}"
    data_edit = editor_nilai(data_lama, kunci_editor)

    col1, col2 = st.columns([1, 1])
    with col1:
        simpan = st.button("💾 Simpan nilai", type="primary", width="stretch")
    with col2:
        st.caption("Mengosongkan tabel = semua nilai mahasiswa ini dihapus.")

    if simpan:
        bersih = rapikan_nilai(data_edit)
        masalah = validasi_nilai(bersih)

        if masalah:
            st.warning("⚠️ Data belum lengkap:")
            for m in masalah:
                st.markdown(f"- {m}")
        else:
            simpan_nilai(nim, bersih)
            st.session_state.pop(kunci_editor, None)
            set_flash(f"✅ Nilai {label} berhasil disimpan.")
            st.rerun()


def tab_ranking() -> None:
    """Dosen melihat ranking IPK seluruh mahasiswa."""
    st.markdown("Ranking IPK seluruh mahasiswa (hanya terlihat oleh dosen).")
    rekap = rekap_ipk()

    k1, k2, k3 = st.columns(3)
    k1.metric("Jumlah Mahasiswa", len(rekap))
    k2.metric("Rata-rata IPK", f"{rekap['IPK'].mean():.2f}")
    k3.metric("IPK Tertinggi", f"{rekap['IPK'].max():.2f}")

    st.dataframe(rekap, hide_index=True, width="stretch")

    grafik = rekap[rekap["Total SKS"] > 0].copy()
    if not grafik.empty:
        grafik["Mahasiswa"] = grafik["Nama"]
        st.bar_chart(grafik.set_index("Mahasiswa")[["IPK"]], y="IPK",
                     height=320, width="stretch")


def tab_unduh() -> None:
    """Dosen mengunduh rekap seluruh data dalam bentuk CSV."""
    st.markdown("Unduh seluruh data yang sudah diinput dalam bentuk **CSV**.")

    rekap = rekap_ipk()
    semua = semua_nilai()
    rincian = semua.copy()
    rincian["bobot"] = rincian["nilai"].map(BOBOT_NILAI)
    rincian["mutu"] = rincian["bobot"] * rincian["sks"]
    rincian = rincian.rename(columns={
        "nim": "NIM", "nama": "Nama", "semester": "Semester",
        "mata_kuliah": "Mata Kuliah", "sks": "SKS", "nilai": "Nilai",
        "bobot": "Bobot", "mutu": "Bobot × SKS",
    })

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**1. Rekap IPK + ranking**")
        st.dataframe(rekap, hide_index=True, width="stretch")
        st.download_button(
            "⬇️ Unduh rekap_ipk.csv",
            data=csv_bytes(rekap),
            file_name="rekap_ipk.csv",
            mime="text/csv",
            type="primary",
            width="stretch",
        )
    with c2:
        st.markdown("**2. Seluruh baris nilai**")
        st.dataframe(rincian, hide_index=True, width="stretch")
        st.download_button(
            "⬇️ Unduh data_nilai.csv",
            data=csv_bytes(rincian),
            file_name="data_nilai.csv",
            mime="text/csv",
            width="stretch",
        )


def tab_data_mahasiswa() -> None:
    """Dosen mengelola akun mahasiswa."""
    st.markdown("Tambah mahasiswa baru, atau reset password mahasiswa yang "
                "**lupa password**.")

    mhs = daftar_mahasiswa()
    with st.form("form_tambah_mahasiswa", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        nim = c1.text_input("NIM baru")
        nama = c2.text_input("Nama lengkap")
        pw = c3.text_input("Password awal")
        kirim = st.form_submit_button("➕ Tambah mahasiswa", width="stretch")
    if kirim:
        if not nim.strip() or not nama.strip() or not pw.strip():
            st.warning("⚠️ NIM, nama, dan password wajib diisi.")
        elif len(pw) < MIN_PANJANG_PASSWORD:
            st.error(f"❌ Password minimal {MIN_PANJANG_PASSWORD} karakter.")
        elif tambah_mahasiswa(nim, nama, pw):
            st.success(f"✅ Mahasiswa {nim.upper()} ditambahkan.")
            st.rerun()
        else:
            st.error("❌ NIM sudah terdaftar.")

    st.dataframe(mhs.rename(columns={"nim": "NIM", "nama": "Nama"}),
                 hide_index=True, width="stretch")

    if not mhs.empty:
        st.markdown("### 🔧 Atur akun")
        st.caption("Mahasiswa bisa mengganti password-nya sendiri lewat tab "
                   "**🔑 Ganti Password** di dasbornya. Reset di sini hanya "
                   "untuk yang lupa password.")
        pilih = st.selectbox("Pilih mahasiswa",
                             [f"{r.nim} — {r.nama}" for r in mhs.itertuples()])
        nim_pilih = pilih.split(" — ")[0]
        c1, c2 = st.columns(2)
        pw_baru = c1.text_input("Password baru", type="password", key="pw_baru")
        if c1.button("🔑 Reset password", width="stretch"):
            if len(pw_baru.strip()) < MIN_PANJANG_PASSWORD:
                st.error(f"❌ Password minimal {MIN_PANJANG_PASSWORD} karakter.")
            else:
                reset_password(nim_pilih, pw_baru)
                st.success(f"✅ Password {nim_pilih} diperbarui.")
        if c2.button("🗑️ Hapus mahasiswa + nilainya", width="stretch"):
            hapus_mahasiswa(nim_pilih)
            st.warning(f"Mahasiswa {nim_pilih} dihapus.")
            st.rerun()


def halaman_dosen(user: dict) -> None:
    st.title("👨‍🏫 Dasbor Dosen")
    st.caption(f"Masuk sebagai **{user['nama']}** — "
               f"{len(daftar_mahasiswa())} mahasiswa terdaftar")
    tampilkan_flash()

    t1, t2, t3, t4, t5 = st.tabs(
        ["📝 Input Nilai", "🏆 Ranking IPK", "⬇️ Unduh Rekap",
         "👥 Data Mahasiswa", "🔑 Ganti Password"]
    )
    with t1:
        tab_input_nilai()
    with t2:
        tab_ranking()
    with t3:
        tab_unduh()
    with t4:
        tab_data_mahasiswa()
    with t5:
        tab_ganti_password(user)


# ---------------------------------------------------------------------------
# 10. ROUTER UTAMA
# ---------------------------------------------------------------------------
user = st.session_state.user

if user is None:
    halaman_login()
else:
    with st.sidebar:
        st.markdown(f"### 👤 {user['nama']}")
        st.caption("Mahasiswa · " + user["nim"] if user["role"] == "mahasiswa"
                   else "Dosen · " + user["username"])
        st.divider()
        if st.button("🚪 Keluar", width="stretch"):
            logout()
        st.divider()
        st.caption("Sistem Informasi Nilai & IPK · Tugas Pemrograman Dasar")

    if user["role"] == "mahasiswa":
        halaman_mahasiswa(user)
    else:
        halaman_dosen(user)
