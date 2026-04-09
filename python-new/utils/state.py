"""
Streamlit session state yönetimi.
"""

import streamlit as st


def init_session_state():
    """Tüm session state anahtarlarını güvenli şekilde başlat."""
    defaults = {
        # Analiz durumu
        "zone_images": {"left": None, "center": None, "right": None},
        "zone_data": None,
        "analysis_done": False,

        # Seçimler
        "selected_customer": "nike_labdip",
        "selected_formula": "cmc",

        # Ölçüm kaydetme
        "last_results": None,
        "last_all_results": None,

        # Geçmiş
        "measurement_count": 0,
    }

    for key, default in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = default


def reset_analysis():
    """Analiz sonuçlarını sıfırla (yeni fotoğraf yüklendiğinde)."""
    st.session_state.zone_data = None
    st.session_state.analysis_done = False
    st.session_state.last_results = None
    st.session_state.last_all_results = None
