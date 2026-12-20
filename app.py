"""
Sistem Informasi Nilai & IPK Mahasiswa
======================================
Aplikasi web (Streamlit) dengan 2 peran pengguna:

1. MAHASISWA  -> login pakai NIM + password.
                 Hanya melihat IPK, IPS, dan rincian nilainya sendiri.
                 TIDAK melihat ranking / data mahasiswa lain.

2. DOSEN      -> login pakai username + password.
                 Dapat menginput/mengubah nilai mahasiswa, melihat
                 ranking IPK seluruh mahasiswa, dan mengunduh rekap CSV.

Cara menjalankan:
    pip install -r requirements.txt
    streamlit run app.py
"""

import hashlib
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

# Akun DOSEN (ganti username/password sesuai kebutuhan)
# Catatan: untuk tugas/demo ini password disimpan apa adanya agar mudah
# dipahami. Untuk aplikasi nyata gunakan hash/nilai rahasia (environment).
AKUN_DOSEN = {
    "dosen": {"nama": "Dosen Pengampu", "password": "dosen123"},
}

# Database SQLite disimpan di folder aplikasi
DB_PATH = Path(__file__).parent / "data_ipk.db"

# Data contoh saat database pertama kali dibuat
CONTOH_MAHASISWA = [
    ("L300260046", "Aisyah Syifa Kusumastuti"),
    ("L300260047", "Budi Santoso"),
    ("L300260048", "Citra Dewi"),
]
CONTOH_NILAI = {
    "L300260046": [(1, "Dasar Pemrograman", 3, "A"), (1, "Matematika Dasar", 2, "B"),
                   (2, "Struktur Data", 3, "AB")],
    "L300260047": [(1, "Dasar Pemrograman", 3, "B"), (1, "Matematika Dasar", 2, "BC"),
                   (2, "Struktur Data", 3, "C")],
    "L300260048": [(1, "Dasar Pemrograman", 3, "AB"), (2, "Basis Data", 3, "A")],
}


def tentukan_predikat(ipk: float) -> str:
    """Mengembalikan predikat kelulusan dari nilai IPK."""
    for batas, nama in PREDIKAT:
        if ipk >= batas:
            return nama
    return "-"


def hash_password(password: str) -> str:
    """Mengubah password menjadi hash SHA-256 (tidak disimpan apa adanya)."""
    return hashlib.sha256(password.strip().encode("utf-8")).hexdigest()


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
    """Membuat tabel + data contoh bila database belum ada."""
    with koneksi() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS mahasiswa (
                nim           TEXT PRIMARY KEY,
                nama          TEXT NOT NULL,
                password_hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS nilai (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                nim         TEXT NOT NULL,
                semester    INTEGER NOT NULL,
                mata_kuliah TEXT NOT NULL,
                sks         INTEGER NOT NULL,
                nilai       TEXT NOT NULL
            );
            """
        )
        # Isi data contoh hanya jika tabel mahasiswa masih kosong
        jumlah = conn.execute("SELECT COUNT(*) FROM mahasiswa").fetchone()[0]
        if jumlah == 0:
            for nim, nama in CONTOH_MAHASISWA:
                # Password awal = NIM (mahasiswa bisa ganti lewat dosen)
                conn.execute(
                    "INSERT INTO mahasiswa (nim, nama, password_hash) VALUES (?, ?, ?)",
                    (nim, nama, hash_password(nim)),
                )
            for nim, daftar_nilai in CONTOH_NILAI.items():
                for semester, mata_kuliah, sks, nilai in daftar_nilai:
                    conn.execute(
                        "INSERT INTO nilai (nim, semester, mata_kuliah, sks, nilai) "
                        "VALUES (?, ?, ?, ?, ?)",
                        (nim, semester, mata_kuliah, sks, nilai),
                    )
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


def login_mahasiswa(nim: str, password: str) -> dict | None:
    """Mengembalikan data mahasiswa jika NIM & password benar."""
    with koneksi() as conn:
        row = conn.execute(
            "SELECT nim, nama FROM mahasiswa WHERE nim = ? AND password_hash = ?",
            (nim.strip().upper(), hash_password(password)),
        ).fetchone()
    return dict(row) if row else None


def tambah_mahasiswa(nim: str, nama: str, password: str) -> bool:
    """Menambah mahasiswa baru. False jika NIM sudah terdaftar."""
    try:
        with koneksi() as conn:
            conn.execute(
                "INSERT INTO mahasiswa (nim, nama, password_hash) VALUES (?, ?, ?)",
                (nim.strip().upper(), nama.strip(), hash_password(password)),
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


def halaman_login() -> None:
    """Halaman login: form mahasiswa dan dosen dipisah."""
    st.title("🎓 Sistem Informasi Nilai & IPK")
    st.caption("Silakan pilih jenis pengguna, lalu masuk dengan akunmu.")

    tab_mhs, tab_dosen = st.tabs(["🎓 Login Mahasiswa", "👨‍🏫 Login Dosen"])

    with tab_mhs:
        with st.form("form_login_mahasiswa"):
            nim = st.text_input("NIM", placeholder="contoh: L300260046")
            pw = st.text_input("Password", type="password")
            masuk = st.form_submit_button("Masuk sebagai Mahasiswa",
                                          type="primary", width="stretch")
        if masuk:
            data = login_mahasiswa(nim, pw)
            if data:
                st.session_state.user = {"role": "mahasiswa", **data}
                st.rerun()
            else:
                st.error("❌ NIM atau password salah.")

    with tab_dosen:
        with st.form("form_login_dosen"):
            user = st.text_input("Username dosen")
            pw = st.text_input("Password dosen", type="password")
            masuk = st.form_submit_button("Masuk sebagai Dosen",
                                          type="primary", width="stretch")
        if masuk:
            akun = AKUN_DOSEN.get(user.strip().lower())
            if akun and akun["password"] == pw:
                st.session_state.user = {"role": "dosen", "nama": akun["nama"],
                                         "nim": user.strip().lower()}
                st.rerun()
            else:
                st.error("❌ Username atau password dosen salah.")

    with st.expander("ℹ️ Akun demo"):
        st.markdown(
            "- **Dosen**: `dosen` / `dosen123`\n"
            "- **Mahasiswa**: NIM `L300260046` / `L300260047` / `L300260048`, "
            "password = NIM masing-masing"
        )


# ---------------------------------------------------------------------------
# 8. TAMPILAN HASIL MILIK MAHASISWA (tanpa ranking)
# ---------------------------------------------------------------------------
def tampilkan_hasil_mahasiswa(nim: str, nama: str) -> None:
    data = nilai_mahasiswa(nim)

    st.subheader(f"👋 Halo, {nama}")
    st.caption(f"NIM: {nim}")

    if data.empty:
        st.info("📭 Belum ada nilai yang diinput oleh dosen. Silakan cek lagi nanti.")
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
    data_edit = st.data_editor(
        data_lama,
        num_rows="dynamic",
        width="stretch",
        hide_index=True,
        key=kunci_editor,
        column_config={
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
        },
    )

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
            st.success(f"✅ Nilai {label} berhasil disimpan.")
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
    st.markdown("Tambah mahasiswa baru atau atur ulang password.")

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
        elif tambah_mahasiswa(nim, nama, pw):
            st.success(f"✅ Mahasiswa {nim.upper()} ditambahkan.")
            st.rerun()
        else:
            st.error("❌ NIM sudah terdaftar.")

    st.dataframe(mhs.rename(columns={"nim": "NIM", "nama": "Nama"}),
                 hide_index=True, width="stretch")

    if not mhs.empty:
        st.markdown("### 🔧 Atur akun")
        pilih = st.selectbox("Pilih mahasiswa",
                             [f"{r.nim} — {r.nama}" for r in mhs.itertuples()])
        nim_pilih = pilih.split(" — ")[0]
        c1, c2 = st.columns(2)
        pw_baru = c1.text_input("Password baru", type="password", key="pw_baru")
        if c1.button("🔑 Reset password", width="stretch") and pw_baru.strip():
            reset_password(nim_pilih, pw_baru)
            st.success("✅ Password diperbarui.")
        if c2.button("🗑️ Hapus mahasiswa + nilainya", width="stretch"):
            hapus_mahasiswa(nim_pilih)
            st.warning(f"Mahasiswa {nim_pilih} dihapus.")
            st.rerun()


def halaman_dosen(user: dict) -> None:
    st.title("👨‍🏫 Dasbor Dosen")
    st.caption(f"Masuk sebagai **{user['nama']}** — "
               f"{len(daftar_mahasiswa())} mahasiswa terdaftar")

    t1, t2, t3, t4 = st.tabs(
        ["📝 Input Nilai", "🏆 Ranking IPK", "⬇️ Unduh Rekap", "👥 Data Mahasiswa"]
    )
    with t1:
        tab_input_nilai()
    with t2:
        tab_ranking()
    with t3:
        tab_unduh()
    with t4:
        tab_data_mahasiswa()


# ---------------------------------------------------------------------------
# 10. ROUTER UTAMA
# ---------------------------------------------------------------------------
user = st.session_state.user

if user is None:
    halaman_login()
else:
    with st.sidebar:
        st.markdown(f"### 👤 {user['nama']}")
        st.caption(("Mahasiswa · " + user["nim"]) if user["role"] == "mahasiswa"
                   else "Dosen")
        st.divider()
        if st.button("🚪 Keluar", width="stretch"):
            logout()
        st.divider()
        st.caption("Sistem Informasi Nilai & IPK · Tugas Pemrograman Dasar")

    if user["role"] == "mahasiswa":
        tampilkan_hasil_mahasiswa(user["nim"], user["nama"])
    else:
        halaman_dosen(user)
