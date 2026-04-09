"""
Kumaş Renk Analizi — Multi-Page Uygulama Giriş Noktası
Çalıştırmak için:  streamlit run app.py
"""

import sys
from pathlib import Path

# Proje kökünü sys.path'e ekle (pages/ altındaki importlar çalışsın)
PROJECT_ROOT = str(Path(__file__).parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import streamlit as st

st.set_page_config(
    page_title="Kumaş Renk Analizi",
    page_icon="🧵",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Sayfa fonksiyonlarını import et
from pages.analysis import run as analysis_run
from pages.history import run as history_run
from pages.reports import run as reports_run
from pages.settings import run as settings_run
from pages.live_capture import run as live_run

# Sayfa tanımları (fonksiyon referansı ile, benzersiz url_path)
nav = st.navigation([
    st.Page(analysis_run, title="Analiz", icon="📸", default=True, url_path="analiz"),
    st.Page(history_run, title="Geçmiş", icon="📈", url_path="gecmis"),
    st.Page(reports_run, title="Raporlar", icon="📄", url_path="raporlar"),
    st.Page(settings_run, title="Ayarlar", icon="⚙️", url_path="ayarlar"),
    st.Page(live_run, title="Canlı Kamera", icon="📹", url_path="kamera"),
])

nav.run()
