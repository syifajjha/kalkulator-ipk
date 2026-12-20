import pandas as pd
import streamlit as st

# Kalkulator IPK Mahasiswa (Streamlit)
# Jalankan dengan: streamlit run app.py

st.set_page_config(page_title="Kalkulator IPK", page_icon="🎓", layout="centered")

# Skala nilai (bisa disesuaikan dengan aturan kampus)
BOBOT = {"A": 4.0, "AB": 3.5, "B": 3.0, "BC": 2.5, "C": 2.0, "D": 1.0, "E": 0.0}


def predikat(ipk):
    if ipk >= 3.51:
        return "Dengan Pujian (Cumlaude)"
    if ipk >= 3.00:
        return "Sangat Memuaskan"
    if ipk >= 2.50:
        return "Memuaskan"
    return "Cukup"


st.title("🎓 Kalkulator IPK Mahasiswa")
st.write(
    "Isi tabel di bawah. Klik baris kosong paling bawah untuk menambah mata kuliah, "
    "atau pilih baris lalu tekan Delete untuk menghapus."
)

with st.sidebar:
    st.header("Skala Nilai")
    st.table(pd.DataFrame({"Nilai": list(BOBOT.keys()), "Bobot": list(BOBOT.values())}))
    st.caption("Rumus: IPK = Σ(bobot × SKS) ÷ Σ SKS")

nama = st.text_input("Nama mahasiswa (opsional)")

# Data awal sebagai contoh
if "data_awal" not in st.session_state:
    st.session_state.data_awal = pd.DataFrame(
        {
            "Semester": [1, 1, 1],
            "Mata Kuliah": ["Dasar Pemrograman", "Pengantar Teknologi Informasi", "EAP"],
            "SKS": [3, 3, 2],
            "Nilai": ["A", "AB", "B"],
        }
    )

df_input = st.data_editor(
    st.session_state.data_awal,
    num_rows="dynamic",
    width="stretch",
    column_config={
        "Semester": st.column_config.NumberColumn("Semester", min_value=1, max_value=14, step=1),
        "Mata Kuliah": st.column_config.TextColumn("Mata Kuliah"),
        "SKS": st.column_config.NumberColumn("SKS", min_value=1, max_value=6, step=1),
        "Nilai": st.column_config.SelectboxColumn("Nilai", options=list(BOBOT.keys())),
    },
    key="editor",
)

if st.button("Hitung IPK", type="primary"):
    df = df_input.dropna(subset=["Semester", "SKS", "Nilai"]).copy()

    if df.empty:
        st.warning("Isi minimal satu mata kuliah lengkap (semester, SKS, dan nilai) dulu ya.")
        st.stop()

    df["Bobot"] = df["Nilai"].map(BOBOT)
    df["Mutu"] = df["Bobot"] * df["SKS"]

    total_sks = df["SKS"].sum()
    ipk = df["Mutu"].sum() / total_sks

    # Hasil utama
    judul = "Hasil" + (" untuk " + nama if nama else "")
    st.subheader(judul)
    c1, c2, c3 = st.columns(3)
    c1.metric("IPK", f"{ipk:.2f}")
    c2.metric("Total SKS", int(total_sks))
    c3.metric("Jumlah MK", len(df))
    st.success("Predikat: **" + predikat(ipk) + "**")

    # IPS per semester
    ips = df.groupby("Semester").agg(SKS=("SKS", "sum"), Mutu=("Mutu", "sum")).reset_index()
    ips["IPS"] = (ips["Mutu"] / ips["SKS"]).round(2)
    ips["SKS"] = ips["SKS"].astype(int)
    ips = ips[["Semester", "SKS", "IPS"]]

    st.subheader("IPS per Semester")
    st.dataframe(ips, width="stretch", hide_index=True)
    st.bar_chart(ips.set_index("Semester")["IPS"])

    # Rincian perhitungan
    with st.expander("Lihat rincian perhitungan"):
        st.dataframe(
            df[["Semester", "Mata Kuliah", "SKS", "Nilai", "Bobot", "Mutu"]],
            width="stretch",
            hide_index=True,
        )

    # Unduh hasil
    st.download_button(
        "Unduh rincian (CSV)",
        df.to_csv(index=False).encode("utf-8"),
        file_name="rincian_ipk.csv",
        mime="text/csv",
    )