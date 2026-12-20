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
    # Akun demo versi lama yang harus dibersihkan otomatis
    conn.execute(
        "INSERT INTO mahasiswa (nim, nama, password_hash) VALUES (?, ?, ?)",
        ("L300260046", "Aisyah Syifa Kusumastuti", sha("L300260046")))
    conn.execute(
        "INSERT INTO nilai (nim, semester, mata_kuliah, sks, nilai) "
        "VALUES ('L300260046', 1, 'Demo', 3, 'A')")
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


def pertanyaan_tersimpan(tabel: str, kolom: str, nilai: str):
    conn = sqlite3.connect(DB)
    row = conn.execute(
        f"SELECT pertanyaan, jawaban_hash FROM {tabel} WHERE {kolom} = ?",
        (nilai,),
    ).fetchone()
    conn.close()
    return row if row else (None, None)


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
    cek("akun demo versi lama otomatis dibersihkan",
        sqlite3.connect(DB).execute(
            "SELECT COUNT(*) FROM mahasiswa WHERE nim = 'L300260046'"
        ).fetchone()[0] == 0
        and sqlite3.connect(DB).execute(
            "SELECT COUNT(*) FROM nilai WHERE nim = 'L300260046'"
        ).fetchone()[0] == 0)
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
    cek("mahasiswa hanya melihat nilai (tidak ada editor input)",
        len(at.data_editor) == 0, f"editor: {len(at.data_editor)}")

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
        and "Password salah" in teks(at.error))

    at.text_input(key="login_nim").set_value("L300299999")
    at.text_input(key="login_pw_mhs").set_value("apa-saja")
    tombol(at, "Masuk sebagai Mahasiswa").click()
    jalan(at)
    cek("NIM tak terdaftar dapat pesan yang jelas",
        at.session_state["user"] is None
        and "NIM belum terdaftar" in teks(at.error), teks(at.error))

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
    cek("dosen punya editor input nilai",
        len(at.data_editor) >= 1, f"editor: {len(at.data_editor)}")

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

    # -- 8. Daftar mahasiswa baru + pertanyaan keamanan --------------------
    tombol(at, "🚪 Keluar").click()
    jalan(at)
    at.text_input(key="daftar_nim").set_value("L300260222")
    at.text_input(key="daftar_nama").set_value("Mhs Baru")
    at.text_input(key="daftar_pw").set_value("mhs12345")
    at.text_input(key="daftar_pw2").set_value("mhs12345")
    at.selectbox(key="daftar_q").select("Kota tempat lahir?")
    at.text_input(key="daftar_ans").set_value("Bandung")
    tombol(at, "Daftar sebagai Mahasiswa").click()
    jalan(at)
    cek("daftar mahasiswa berhasil + pertanyaan keamanan tersimpan",
        "berhasil dibuat" in teks(at.success)
        and pertanyaan_tersimpan("mahasiswa", "nim", "L300260222")[0]
        == "Kota tempat lahir?")
    cek("jawaban keamanan disimpan sebagai hash 64 hex",
        len(pertanyaan_tersimpan("mahasiswa", "nim", "L300260222")[1]
            or "") == 64)

    # -- 9. Lupa password mahasiswa baru via pertanyaan keamanan -----------
    at.radio(key="lupa_peran").set_value("Mahasiswa")
    at.text_input(key="lupa_id").set_value("L300260222")
    jalan(at)
    cek("pertanyaan keamanan tampil di tab Lupa Password",
        "Kota tempat lahir?" in teks(at.info), teks(at.info))

    at.text_input(key="lupa_jawaban").set_value("Jakarta")
    at.text_input(key="lupa_baru").set_value("resetmhs1")
    at.text_input(key="lupa_ulang").set_value("resetmhs1")
    tombol(at, "🔓 Reset password").click()
    jalan(at)
    cek("tolak jawaban keamanan salah",
        "Jawaban pertanyaan keamanan salah" in teks(at.error), teks(at.error))
    cek("jawaban salah tidak mengubah password",
        hash_tersimpan("mahasiswa", "nim", "L300260222") == sha("mhs12345"))

    at.text_input(key="lupa_jawaban").set_value("  BANDUNG  ")
    at.text_input(key="lupa_baru").set_value("resetmhs1")
    at.text_input(key="lupa_ulang").set_value("resetmhs1")
    tombol(at, "🔓 Reset password").click()
    jalan(at)
    cek("reset password lewat jawaban keamanan berhasil (flash sukses)",
        "berhasil direset" in teks(at.success), teks(at.success))
    cek("hash password berubah setelah reset",
        hash_tersimpan("mahasiswa", "nim", "L300260222") == sha("resetmhs1"))

    # -- 10. Akun lama tanpa pertanyaan keamanan tidak bisa reset sendiri --
    at.text_input(key="lupa_id").set_value("L300260111")
    jalan(at)
    cek("akun tanpa pertanyaan keamanan diberi arahan",
        "belum mengatur pertanyaan keamanan" in teks(at.warning),
        teks(at.warning))

    # -- 11. Akun lama mengatur pertanyaan keamanan lalu reset sendiri -----
    at.text_input(key="login_nim").set_value("L300260111")
    at.text_input(key="login_pw_mhs").set_value("baru12345")
    tombol(at, "Masuk sebagai Mahasiswa").click()
    jalan(at)
    at.selectbox(key="keamanan_pertanyaan").select(
        "Nama hewan peliharaan pertama?")
    at.text_input(key="keamanan_jawaban").set_value("Si Putih")
    tombol(at, "💾 Simpan pertanyaan keamanan").click()
    jalan(at)
    cek("akun lama bisa mengatur pertanyaan keamanan",
        "Pertanyaan keamanan disimpan" in teks(at.success), teks(at.success))

    tombol(at, "🚪 Keluar").click()
    jalan(at)
    at.text_input(key="lupa_id").set_value("L300260111")
    jalan(at)
    cek("pertanyaan hasil pengaturan tampil",
        "Nama hewan peliharaan pertama?" in teks(at.info), teks(at.info))
    at.text_input(key="lupa_jawaban").set_value("si putih")
    at.text_input(key="lupa_baru").set_value("pulih123")
    at.text_input(key="lupa_ulang").set_value("pulih123")
    tombol(at, "🔓 Reset password").click()
    jalan(at)
    cek("reset password akun lama berhasil",
        "berhasil direset" in teks(at.success), teks(at.success))

    at.text_input(key="login_nim").set_value("L300260111")
    at.text_input(key="login_pw_mhs").set_value("pulih123")
    tombol(at, "Masuk sebagai Mahasiswa").click()
    jalan(at)
    cek("login dengan password hasil reset berhasil",
        at.session_state["user"] is not None
        and at.session_state["user"]["role"] == "mahasiswa")
    tombol(at, "🚪 Keluar").click()
    jalan(at)

    # -- 12. Dosen: atur pertanyaan keamanan lalu reset sendiri ------------
    at.text_input(key="login_username_dosen").set_value("dosenlama")
    at.text_input(key="login_pw_dosen").set_value("dosenbaru1")
    tombol(at, "Masuk sebagai Dosen").click()
    jalan(at)
    at.selectbox(key="keamanan_pertanyaan").select("Makanan favorit?")
    at.text_input(key="keamanan_jawaban").set_value("Nasi goreng")
    tombol(at, "💾 Simpan pertanyaan keamanan").click()
    jalan(at)
    cek("dosen bisa mengatur pertanyaan keamanan",
        "Pertanyaan keamanan disimpan" in teks(at.success), teks(at.success))
    tombol(at, "🚪 Keluar").click()
    jalan(at)

    at.radio(key="lupa_peran").set_value("Dosen")
    at.text_input(key="lupa_id").set_value("DosenLama")
    jalan(at)
    cek("pertanyaan keamanan dosen tampil",
        "Makanan favorit?" in teks(at.info), teks(at.info))
    at.text_input(key="lupa_jawaban").set_value("nasi goreng")
    at.text_input(key="lupa_baru").set_value("dosenpulih1")
    at.text_input(key="lupa_ulang").set_value("dosenpulih1")
    tombol(at, "🔓 Reset password").click()
    jalan(at)
    cek("reset password dosen lewat pertanyaan keamanan berhasil",
        "berhasil direset" in teks(at.success), teks(at.success))

    at.text_input(key="login_username_dosen").set_value("dosenlama")
    at.text_input(key="login_pw_dosen").set_value("dosenpulih1")
    tombol(at, "Masuk sebagai Dosen").click()
    jalan(at)
    cek("login dosen dengan password hasil reset berhasil",
        at.session_state["user"] is not None
        and at.session_state["user"]["role"] == "dosen")

    # -- 13. Semua password & jawaban di database sudah berupa hash --------
    conn = sqlite3.connect(DB)
    rows = conn.execute(
        "SELECT nim, password_hash FROM mahasiswa "
        "UNION ALL SELECT username, password_hash FROM dosen"
    ).fetchall()
    jawaban = conn.execute(
        "SELECT jawaban_hash FROM mahasiswa WHERE jawaban_hash IS NOT NULL "
        "UNION ALL SELECT jawaban_hash FROM dosen "
        "WHERE jawaban_hash IS NOT NULL"
    ).fetchall()
    conn.close()
    cek("semua password tersimpan sebagai hash 64 hex",
        all(len(h) == 64 and all(c in "0123456789abcdef" for c in h)
            for _, h in rows), str(rows))
    cek("semua jawaban keamanan tersimpan sebagai hash",
        len(jawaban) >= 3
        and all(len(h) == 64 and all(c in "0123456789abcdef" for c in h)
                for (h,) in jawaban), str(jawaban))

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
