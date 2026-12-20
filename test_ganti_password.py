"""Uji otomatis fitur Ganti Password (mahasiswa & dosen) dengan AppTest.

Jalankan dari folder ini:
    python test_ganti_password.py

Skrip ini menyalin app.py ke folder sementara, membuat database "versi lama"
(password masih teks biasa), lalu menjalankan aplikasi lewat
streamlit.testing.v1.AppTest. Database asli (data_ipk.db) tidak disentuh.
"""

import hashlib
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

from streamlit.testing.v1 import AppTest

SUMBER = Path(__file__).with_name("app.py")
KERJA = Path(tempfile.mkdtemp(prefix="ipk_apptest_"))
DB = KERJA / "data_ipk.db"

HASIL: list[tuple[str, bool, str]] = []


def sha(password: str) -> str:
    """Hash SHA-256, sama seperti hash_password() di app.py."""
    return hashlib.sha256(password.strip().encode("utf-8")).hexdigest()


def siapkan_database_lama() -> None:
    """Membuat database dengan password masih teks biasa (akun lama)."""
    conn = sqlite3.connect(DB)
    conn.executescript(
        """
        CREATE TABLE mahasiswa (
            nim TEXT PRIMARY KEY, nama TEXT NOT NULL,
            password_hash TEXT NOT NULL);
        CREATE TABLE nilai (
            id INTEGER PRIMARY KEY AUTOINCREMENT, nim TEXT NOT NULL,
            semester INTEGER NOT NULL, mata_kuliah TEXT NOT NULL,
            sks INTEGER NOT NULL, nilai TEXT NOT NULL);
        CREATE TABLE dosen (
            username TEXT PRIMARY KEY, nama TEXT NOT NULL,
            password_hash TEXT NOT NULL);
        """
    )
    conn.execute(
        "INSERT INTO mahasiswa VALUES ('L300260111','Legacy Mhs','legacypw')")
    conn.execute(
        "INSERT INTO dosen VALUES ('dosenlama','Dosen Legacy','dosenlama')")
    conn.commit()
    conn.close()


def hash_tersimpan(tabel: str, kolom: str, nilai: str) -> str:
    conn = sqlite3.connect(DB)
    row = conn.execute(
        f"SELECT password_hash FROM {tabel} WHERE {kolom} = ?", (nilai,)
    ).fetchone()
    conn.close()
    assert row, f"akun {nilai} tidak ada di tabel {tabel}"
    return row[0]


def jalan(at: AppTest) -> AppTest:
    """Rerun app dan pastikan tidak ada exception."""
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def tombol(at: AppTest, label: str):
    cocok = [b for b in at.button if b.label == label]
    assert cocok, f"tombol {label!r} tidak ditemukan"
    return cocok[0]


def isi_ganti(at: AppTest, lama: str, baru: str, konfirmasi: str) -> None:
    at.text_input(key="ganti_lama").set_value(lama)
    at.text_input(key="ganti_baru").set_value(baru)
    at.text_input(key="ganti_konfirmasi").set_value(konfirmasi)


def ada_key(at: AppTest, jenis: str, key: str) -> bool:
    try:
        getattr(at, jenis)(key=key)
        return True
    except KeyError:
        return False


def teks(elemen) -> str:
    return " | ".join(e.value for e in elemen)


def cek(nama: str, kondisi: bool, detail: str = "") -> None:
    HASIL.append((nama, kondisi, detail))
    assert kondisi, f"GAGAL: {nama} {detail}"


def main() -> int:
    siapkan_database_lama()
    shutil.copy(SUMBER, KERJA / "app.py")

    # -- 1. Halaman login: tidak ada akun demo ------------------------------
    at = jalan(AppTest.from_file(str(KERJA / "app.py"), default_timeout=60))
    semua_teks = " ".join(m.value for m in at.markdown)
    cek("halaman login tampil", at.session_state["user"] is None)
    cek("tidak ada akun demo dosen123", "dosen123" not in semua_teks)
    cek("tidak ada akun demo L300260046", "L300260046" not in semua_teks)
    label_tombol = [b.label for b in at.button]
    cek("tombol login mahasiswa & dosen ada",
        "Masuk sebagai Mahasiswa" in label_tombol
        and "Masuk sebagai Dosen" in label_tombol, str(label_tombol))
    cek("pendaftaran dosen tambahan terkunci tanpa KODE_DOSEN",
        "Daftar sebagai Dosen" not in label_tombol, str(label_tombol))

    # -- 2. Login mahasiswa akun lama -> migrasi ke hash --------------------
    at.text_input(key="login_nim").set_value("L300260111")
    at.text_input(key="login_pw_mhs").set_value("legacypw")
    tombol(at, "Masuk sebagai Mahasiswa").click()
    jalan(at)
    cek("login mahasiswa berhasil",
        at.session_state["user"] is not None
        and at.session_state["user"]["role"] == "mahasiswa")
    cek("password lama dimigrasikan ke hash SHA-256",
        hash_tersimpan("mahasiswa", "nim", "L300260111") == sha("legacypw"),
        hash_tersimpan("mahasiswa", "nim", "L300260111"))
    cek("tab Ganti Password muncul untuk mahasiswa",
        ada_key(at, "text_input", "ganti_lama"))

    # -- 3. Validasi ganti password mahasiswa ------------------------------
    isi_ganti(at, "salahbanget", "baru12345", "baru12345")
    tombol(at, "🔑 Simpan password baru").click()
    jalan(at)
    cek("tolak password lama salah",
        "Password lama salah" in teks(at.error), teks(at.error))
    cek("password lama salah tidak mengubah hash",
        hash_tersimpan("mahasiswa", "nim", "L300260111") == sha("legacypw"))

    isi_ganti(at, "legacypw", "12345", "12345")
    tombol(at, "🔑 Simpan password baru").click()
    jalan(at)
    cek("tolak password baru < 6 karakter",
        "minimal 6 karakter" in teks(at.error), teks(at.error))

    isi_ganti(at, "legacypw", "legacypw", "legacypw")
    tombol(at, "🔑 Simpan password baru").click()
    jalan(at)
    cek("tolak password baru sama dengan lama",
        "tidak boleh sama dengan password lama" in teks(at.error),
        teks(at.error))

    isi_ganti(at, "legacypw", "baru12345", "beda12345")
    tombol(at, "🔑 Simpan password baru").click()
    jalan(at)
    cek("tolak konfirmasi tidak sama",
        "Konfirmasi password baru tidak sama" in teks(at.error),
        teks(at.error))

    # -- 4. Ganti password mahasiswa berhasil (flash message) --------------
    isi_ganti(at, "legacypw", "baru12345", "baru12345")
    tombol(at, "🔑 Simpan password baru").click()
    jalan(at)
    cek("flash sukses ganti password mahasiswa",
        "Password berhasil diganti" in teks(at.success), teks(at.success))
    cek("hash mahasiswa berubah ke password baru",
        hash_tersimpan("mahasiswa", "nim", "L300260111") == sha("baru12345"))

    # -- 5. Logout: password lama gagal, password baru berhasil ------------
    tombol(at, "🚪 Keluar").click()
    jalan(at)
    cek("logout kembali ke halaman login", at.session_state["user"] is None)

    at.text_input(key="login_nim").set_value("L300260111")
    at.text_input(key="login_pw_mhs").set_value("legacypw")
    tombol(at, "Masuk sebagai Mahasiswa").click()
    jalan(at)
    cek("password lama tidak bisa dipakai lagi",
        at.session_state["user"] is None
        and "NIM atau password salah" in teks(at.error))

    at.text_input(key="login_nim").set_value("L300260111")
    at.text_input(key="login_pw_mhs").set_value("baru12345")
    tombol(at, "Masuk sebagai Mahasiswa").click()
    jalan(at)
    cek("login dengan password baru berhasil",
        at.session_state["user"] is not None
        and at.session_state["user"]["role"] == "mahasiswa")

    tombol(at, "🚪 Keluar").click()
    jalan(at)

    # -- 6. Login dosen akun lama -> migrasi ke hash -----------------------
    at.text_input(key="login_username_dosen").set_value("DosenLama")
    at.text_input(key="login_pw_dosen").set_value("dosenlama")
    tombol(at, "Masuk sebagai Dosen").click()
    jalan(at)
    cek("login dosen berhasil",
        at.session_state["user"] is not None
        and at.session_state["user"]["role"] == "dosen")
    cek("password dosen lama dimigrasikan ke hash",
        hash_tersimpan("dosen", "username", "dosenlama") == sha("dosenlama"))
    cek("tab Ganti Password muncul untuk dosen",
        ada_key(at, "text_input", "ganti_lama"))

    # -- 7. Ganti password dosen: gagal lalu berhasil ----------------------
    isi_ganti(at, "salah", "dosenbaru1", "dosenbaru1")
    tombol(at, "🔑 Simpan password baru").click()
    jalan(at)
    cek("dosen: tolak password lama salah",
        "Password lama salah" in teks(at.error), teks(at.error))

    isi_ganti(at, "dosenlama", "dosenbaru1", "dosenbaru1")
    tombol(at, "🔑 Simpan password baru").click()
    jalan(at)
    cek("flash sukses ganti password dosen",
        "Password berhasil diganti" in teks(at.success), teks(at.success))
    cek("hash dosen berubah ke password baru",
        hash_tersimpan("dosen", "username", "dosenlama") == sha("dosenbaru1"))

    # -- 8. Semua password di database sudah berupa hash -------------------
    conn = sqlite3.connect(DB)
    rows = conn.execute(
        "SELECT nim, password_hash FROM mahasiswa "
        "UNION ALL SELECT username, password_hash FROM dosen"
    ).fetchall()
    conn.close()
    cek("semua password tersimpan sebagai hash 64 hex",
        all(len(h) == 64 and all(c in "0123456789abcdef" for c in h)
            for _, h in rows), str(rows))

    print("\nHASIL PENGUJIAN AppTest")
    print("=" * 64)
    for nama, ok, _ in HASIL:
        print(f"[{'PASS' if ok else 'FAIL'}] {nama}")
    print("=" * 64)
    print(f"{sum(1 for _, ok, _ in HASIL if ok)}/{len(HASIL)} pengujian lulus")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        shutil.rmtree(KERJA, ignore_errors=True)
