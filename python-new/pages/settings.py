"""
Ayarlar Sayfası — Özel tolerans düzenleyicisi ve sistem yapılandırması.
"""

import streamlit as st

from color_engine import (
    CUSTOMERS, ILLUMINANT_LABELS,
    save_custom_preset, delete_custom_preset, load_custom_presets,
)
from utils.style import inject_css
from utils.state import init_session_state

BUILTIN_KEYS = {"nike_labdip", "nike_prod", "lacoste", "custom"}


def run():
    init_session_state()
    inject_css()

    st.markdown("# ⚙️ Ayarlar")

    tab1, tab2, tab3 = st.tabs(["Müşteri Presetleri", "Yeni Preset Oluştur", "Sistem Bilgisi"])

    # ──────────────────────────────────────────────
    # Tab 1: Mevcut presetler
    # ──────────────────────────────────────────────
    with tab1:
        st.markdown("### Kayıtlı Müşteri Tolerans Presetleri")

        for key, preset in CUSTOMERS.items():
            is_builtin = key in BUILTIN_KEYS
            badge = "🔒 Yerleşik" if is_builtin else "✏️ Özel"

            with st.expander(f"{preset['name']} ({badge})", expanded=False):
                col1, col2, col3, col4 = st.columns(4)
                col1.metric("ΔE", f"≤ {preset['tol']['DE']}")
                col2.metric("ΔL", f"± {preset['tol']['DL']}")
                col3.metric("ΔC", f"± {preset['tol']['DC']}")
                col4.metric("ΔH", f"± {preset['tol']['DH']}")

                st.markdown("**Işık Kaynakları:** " + ", ".join(
                    ILLUMINANT_LABELS.get(i, i) for i in preset["illuminants"]
                ))

                if preset.get("secondary_de"):
                    st.markdown("**İkincil ΔE Toleransları:**")
                    for ill, de in preset["secondary_de"].items():
                        st.markdown(f"- {ILLUMINANT_LABELS.get(ill, ill)}: ≤ {de}")

                if not is_builtin:
                    if st.button(f"🗑️ Sil: {preset['name']}", key=f"delete_{key}"):
                        delete_custom_preset(key)
                        st.success(f"'{preset['name']}' silindi.")
                        st.rerun()

    # ──────────────────────────────────────────────
    # Tab 2: Yeni preset oluştur
    # ──────────────────────────────────────────────
    with tab2:
        st.markdown("### Yeni Özel Tolerans Preseti")

        with st.form("new_preset_form"):
            name = st.text_input("Preset Adı", placeholder="ör: H&M — Prodüksiyon")
            key_input = st.text_input("Preset Anahtarı (küçük harf, alt çizgi)", placeholder="ör: hm_prod")

            st.markdown("#### Toleranslar")
            tc1, tc2, tc3, tc4 = st.columns(4)
            de_tol = tc1.number_input("ΔE", value=1.0, min_value=0.1, max_value=10.0, step=0.1)
            dl_tol = tc2.number_input("ΔL", value=1.0, min_value=0.1, max_value=5.0, step=0.1)
            dc_tol = tc3.number_input("ΔC", value=1.0, min_value=0.1, max_value=5.0, step=0.1)
            dh_tol = tc4.number_input("ΔH", value=0.5, min_value=0.1, max_value=5.0, step=0.1)

            st.markdown("#### Işık Kaynakları")
            available_ills = list(ILLUMINANT_LABELS.keys())
            selected_ills = st.multiselect(
                "Kullanılacak ışık kaynakları (ilki birincil)",
                options=available_ills,
                default=["D65"],
                format_func=lambda x: ILLUMINANT_LABELS[x],
            )

            st.markdown("#### İkincil ΔE Toleransları")
            secondary_de = {}
            if len(selected_ills) > 1:
                for ill in selected_ills[1:]:
                    sec_de = st.number_input(
                        f"{ILLUMINANT_LABELS[ill]} ΔE",
                        value=1.0, min_value=0.1, max_value=10.0, step=0.1,
                        key=f"sec_de_{ill}",
                    )
                    secondary_de[ill] = sec_de

            submitted = st.form_submit_button("💾 Preset Kaydet", use_container_width=True)

            if submitted:
                if not name or not key_input:
                    st.error("Preset adı ve anahtarı zorunludur.")
                elif key_input in BUILTIN_KEYS:
                    st.error("Yerleşik preset anahtarları kullanılamaz.")
                elif not selected_ills:
                    st.error("En az bir ışık kaynağı seçin.")
                else:
                    preset = {
                        "name": name,
                        "illuminants": selected_ills,
                        "tol": {"DE": de_tol, "DL": dl_tol, "DC": dc_tol, "DH": dh_tol},
                        "secondary_de": secondary_de,
                    }
                    save_custom_preset(key_input, preset)
                    st.success(f"✅ '{name}' preseti kaydedildi!")
                    st.rerun()

    # ──────────────────────────────────────────────
    # Tab 3: Sistem bilgisi
    # ──────────────────────────────────────────────
    with tab3:
        st.markdown("### Sistem Bilgisi")

        import colour
        import numpy as np
        import streamlit

        st.markdown(f"""
        | Bileşen | Sürüm |
        |---------|-------|
        | Streamlit | {streamlit.__version__} |
        | colour-science | {colour.__version__} |
        | NumPy | {np.__version__} |
        """)

        st.markdown("### Desteklenen Formüller")
        st.markdown("""
        | Formül | STRESS | Durum |
        |--------|--------|-------|
        | CMC 2:1 | ~35 | Endüstri standardı (tekstil) |
        | CIEDE2000 | 29.18 | CIE standardı |
        | CAM16-UCS | ~27 | Referans (deneysel) |
        """)

        st.markdown("### Sınırlamalar")
        st.warning("""
        - RGB kamera verisi spektral veri yerine geçmez
        - Metamerizm tespiti RGB ile yapılamaz — spektrofotometre gerektirir
        - Aydınlatma ortamı standardize değilse sonuçlar güvenilir olmayabilir
        - Endüstriyel seviye hassasiyet ancak spektrofotometre ile sağlanır
        """)
