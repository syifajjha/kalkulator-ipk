"""
Entry point Streamlit untuk Kalkulator IPK.

Jalankan lokal:
    streamlit run app.py

Logika aplikasi ada di streamlit_app.py. File ini menjaga agar
Streamlit Community Cloud yang memakai app.py sebagai main file tetap
menjalankan kalkulator terbaru.
"""

from streamlit_app import main


if __name__ == "__main__":
    main()
