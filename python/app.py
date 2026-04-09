"""
Kumaş Renk Analizi — Streamlit Uygulaması
Kanat farkı ve renk devamlılığı tespit aracı.

Çalıştırmak için:  streamlit run app.py
"""

import streamlit as st
import numpy as np
from PIL import Image
from color_engine import (
    CUSTOMERS, ILLUMINANT_LABELS, ILLUMINANT_WP,
    compute_zone_lab, compute_delta, check_tolerance, interpret_delta_e,
)

# ──────────────────────────────────────────────
# Sayfa Ayarları
# ──────────────────────────────────────────────
st.set_page_config(
    page_title="Kumaş Renk Analizi",
    page_icon="🧵",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ──────────────────────────────────────────────
# CSS
# ──────────────────────────────────────────────
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&display=swap');
    .main { background-color: #0a0e17; }
    .stApp { background: linear-gradient(160deg, #0a0e17, #121928, #0d1520); }
    h1, h2, h3 { font-family: 'Space Grotesk', sans-serif !important; }
    .metric-card {
        background: rgba(255,255,255,0.04);
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 10px;
        padding: 12px 14px;
        margin-bottom: 8px;
    }
    .status-pass { color: #4ade80; background: rgba(34,197,94,0.15); padding: 2px 10px; border-radius: 12px; font-size: 12px; font-weight: 600; }
    .status-fail { color: #f87171; background: rgba(239,68,68,0.15); padding: 2px 10px; border-radius: 12px; font-size: 12px; font-weight: 600; }
    .status-warn { color: #facc15; background: rgba(234,179,8,0.15); padding: 2px 10px; border-radius: 12px; font-size: 12px; font-weight: 600; }
    .color-swatch {
        display: inline-block;
        width: 28px; height: 28px;
        border-radius: 6px;
        border: 2px solid rgba(255,255,255,0.15);
        vertical-align: middle;
        margin-right: 8px;
    }
    .result-box-pass {
        background: linear-gradient(135deg, rgba(34,197,94,0.08), rgba(16,185,129,0.04));
        border: 1px solid rgba(34,197,94,0.25);
        border-radius: 12px; padding: 20px; text-align: center;
    }
    .result-box-fail {
        background: linear-gradient(135deg, rgba(239,68,68,0.08), rgba(249,115,22,0.04));
        border: 1px solid rgba(239,68,68,0.25);
        border-radius: 12px; padding: 20px; text-align: center;
    }
    div[data-testid="stFileUploader"] label p { font-size: 13px; }
</style>
""", unsafe_allow_html=True)

# ──────────────────────────────────────────────
# Sidebar — Müşteri & Formül Seçimi
# ──────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🧵 Kumaş Renk Analizi")
    st.markdown("---")

    st.markdown("### Müşteri Standardı")
    customer_key = st.selectbox(
        "Müşteri seçin",
        options=list(CUSTOMERS.keys()),
        format_func=lambda k: CUSTOMERS[k]["name"],
        label_visibility="collapsed",
    )
    preset = CUSTOMERS[customer_key]

    st.markdown("---")
    st.markdown("### Formül Seçimi")
    formula = st.radio(
        "Renk farkı formülü",
        options=["cmc", "de2000"],
        format_func=lambda x: "CMC 2:1" if x == "cmc" else "CIEDE2000",
        horizontal=True,
        label_visibility="collapsed",
    )
    if formula == "de2000":
        st.warning("⚠️ Toleranslar müşterinin CMC standardına göre tanımlıdır.", icon="⚠️")

    st.markdown("---")
    st.markdown("### Toleranslar")
    tol = preset["tol"]
    c1, c2 = st.columns(2)
    c1.metric("ΔE", f"≤ {tol['DE']}")
    c2.metric("ΔL", f"± {tol['DL']}")
    c1.metric("ΔC", f"± {tol['DC']}")
    c2.metric("ΔH", f"± {tol['DH']}")

    st.markdown("---")
    st.markdown("### Işık Kaynakları")
    for ill in preset["illuminants"]:
        st.markdown(f"- {ILLUMINANT_LABELS[ill]}")

# ──────────────────────────────────────────────
# Ana İçerik — Başlık
# ──────────────────────────────────────────────
formula_label = "CMC 2:1" if formula == "cmc" else "CIEDE2000"

st.markdown(f"""
# Kumaş Renk Analizi
**{preset['name']}** • {formula_label} • {', '.join(ILLUMINANT_LABELS[i] for i in preset['illuminants'])}
""")

# ──────────────────────────────────────────────
# Fotoğraf Yükleme
# ──────────────────────────────────────────────
st.markdown("## 📷 Bölge Fotoğrafları")
zone_names = ["Sol Kanat", "Orta", "Sağ Kanat"]
zone_keys = ["left", "center", "right"]

cols = st.columns(3)
uploaded = {}
for i, (col, name, key) in enumerate(zip(cols, zone_names, zone_keys)):
    with col:
        st.markdown(f"**{name}**")
        f = st.file_uploader(f"{name} fotoğrafı", type=["png", "jpg", "jpeg", "webp"], key=key, label_visibility="collapsed")
        if f:
            img = Image.open(f)
            st.image(img, use_container_width=True)
            uploaded[key] = img

# ──────────────────────────────────────────────
# Analiz
# ──────────────────────────────────────────────
if len(uploaded) == 3:
    if st.button("🔬 Analizi Başlat", type="primary", use_container_width=True):
        with st.spinner("Renk analizi yapılıyor..."):

            # Her bölge için her illuminant altında Lab hesapla
            zone_data = {}
            for key, name in zip(zone_keys, zone_names):
                lab_by_ill = {}
                for ill in preset["illuminants"]:
                    lab_by_ill[ill] = compute_zone_lab(uploaded[key], ill)
                zone_data[key] = {"name": name, "lab_by_ill": lab_by_ill}

            # ─── Bölge Renk Parametreleri ───
            st.markdown("---")
            st.markdown("## 🎨 Bölge Renk Parametreleri")

            primary_ill = preset["illuminants"][0]
            param_cols = st.columns(3)

            for i, (key, name) in enumerate(zip(zone_keys, zone_names)):
                z = zone_data[key]["lab_by_ill"][primary_ill]
                lab = z["lab"]
                lch = z["lch"]
                rgb = z["rgb"]

                with param_cols[i]:
                    hex_color = f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"
                    st.markdown(f"""
                    <div class="metric-card">
                        <div style="margin-bottom:8px;">
                            <span class="color-swatch" style="background:{hex_color};"></span>
                            <strong>{name}</strong>
                        </div>
                        <div style="font-size:12px; color:#94a3b8; line-height:1.9;">
                            <b>L*:</b> {lab[0]:.2f}<br>
                            <b>a*:</b> {lab[1]:.2f}<br>
                            <b>b*:</b> {lab[2]:.2f}<br>
                            <b>C*:</b> {lch[1]:.2f} &nbsp; <b>h°:</b> {lch[2]:.1f}<br>
                            <b>RGB:</b> {rgb[0]}, {rgb[1]}, {rgb[2]}
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

            # ─── Kanat Farkı Karşılaştırması ───
            st.markdown("---")
            st.markdown(f"## 📊 Kanat Farkı Karşılaştırması ({formula_label})")

            pairs = [
                ("left", "center", "Sol ↔ Orta"),
                ("center", "right", "Orta ↔ Sağ"),
                ("left", "right", "Sol ↔ Sağ"),
            ]

            all_results = []

            for from_key, to_key, label in pairs:
                st.markdown(f"### {label}")

                for ill in preset["illuminants"]:
                    is_primary = ill == preset["illuminants"][0]
                    lab1 = zone_data[from_key]["lab_by_ill"][ill]["lab"]
                    lab2 = zone_data[to_key]["lab_by_ill"][ill]["lab"]

                    result = compute_delta(lab1, lab2, formula)
                    de_tol = tol["DE"] if is_primary else preset["secondary_de"].get(ill, tol["DE"])

                    de_status = check_tolerance(result["DE"], de_tol, is_de=True)
                    dl_status = check_tolerance(result["DL"], tol["DL"]) if is_primary else None
                    dc_status = check_tolerance(result["DC"], tol["DC"]) if is_primary else None
                    dh_status = check_tolerance(result["DH"], tol["DH"]) if is_primary else None

                    all_pass = de_status == "pass" and (
                        not is_primary or (dl_status == "pass" and dc_status == "pass" and dh_status == "pass")
                    )

                    if is_primary:
                        all_results.append(result)

                    status_html = f'<span class="status-{"pass" if all_pass else "fail"}">{"UYUMLU" if all_pass else "UYUMSUZ"}</span>'

                    st.markdown(f"**{ILLUMINANT_LABELS[ill]}** {status_html}", unsafe_allow_html=True)

                    if is_primary:
                        mc = st.columns(4)
                        items = [
                            (f"ΔE {formula_label}", result["DE"], de_tol, de_status, True),
                            ("ΔL (Açıklık)", result["DL"], tol["DL"], dl_status, False),
                            ("ΔC (Kroma)", result["DC"], tol["DC"], dc_status, False),
                            ("ΔH (Ton)", result["DH"], tol["DH"], dh_status, False),
                        ]
                        for col, (lbl, val, tlr, sts, is_de) in zip(mc, items):
                            color = {"pass": "🟢", "warn": "🟡", "fail": "🔴"}[sts]
                            sign = "" if is_de else ("+" if val >= 0 else "")
                            tol_str = f"≤ {tlr}" if is_de else f"± {tlr}"
                            col.metric(
                                label=f"{color} {lbl}",
                                value=f"{sign}{val:.3f}",
                                delta=f"tol {tol_str}",
                                delta_color="off",
                            )
                        # Yorum satırı
                        interp = interpret_delta_e(result["DE"])
                        st.caption(f"💡 {interp}")
                    else:
                        mc = st.columns(1)
                        color = {"pass": "🟢", "warn": "🟡", "fail": "🔴"}[de_status]
                        mc[0].metric(
                            label=f"{color} ΔE {formula_label}",
                            value=f"{result['DE']:.3f}",
                            delta=f"tol ≤ {de_tol}",
                            delta_color="off",
                        )

                    st.markdown("")

            # ─── Genel Sonuç ───
            st.markdown("---")
            if all_results:
                max_de = max(r["DE"] for r in all_results)
                max_dl = max(abs(r["DL"]) for r in all_results)
                max_dc = max(abs(r["DC"]) for r in all_results)
                max_dh = max(abs(r["DH"]) for r in all_results)

                overall_pass = (
                    max_de <= tol["DE"]
                    and max_dl <= tol["DL"]
                    and max_dc <= tol["DC"]
                    and max_dh <= tol["DH"]
                )

                box_class = "result-box-pass" if overall_pass else "result-box-fail"
                icon = "✅" if overall_pass else "❌"
                msg = "KANAT FARKI KABUL EDİLEBİLİR" if overall_pass else "KANAT FARKI TESPİT EDİLDİ"
                color = "#4ade80" if overall_pass else "#f87171"

                st.markdown(f"""
                <div class="{box_class}">
                    <h2 style="color:{color}; margin:0;">{icon} {msg}</h2>
                    <p style="color:#94a3b8; margin-top:8px; font-size:13px;">
                        {preset['name']} • {formula_label} •
                        Maks ΔE: {max_de:.3f} | ΔL: {max_dl:.3f} | ΔC: {max_dc:.3f} | ΔH: {max_dh:.3f}
                    </p>
                </div>
                """, unsafe_allow_html=True)

            # ─── Detay Tablosu ───
            st.markdown("---")
            with st.expander("📋 Detaylı Veri Tablosu"):
                import pandas as pd
                rows = []
                for from_key, to_key, label in pairs:
                    for ill in preset["illuminants"]:
                        lab1 = zone_data[from_key]["lab_by_ill"][ill]["lab"]
                        lab2 = zone_data[to_key]["lab_by_ill"][ill]["lab"]
                        r = compute_delta(lab1, lab2, formula)
                        rows.append({
                            "Karşılaştırma": label,
                            "Işık Kaynağı": ILLUMINANT_LABELS[ill],
                            "ΔE": round(r["DE"], 4),
                            "ΔL": round(r["DL"], 4),
                            "ΔC": round(r["DC"], 4),
                            "ΔH": round(r["DH"], 4),
                        })
                df = pd.DataFrame(rows)
                st.dataframe(df, use_container_width=True, hide_index=True)

                csv = df.to_csv(index=False).encode("utf-8")
                st.download_button("📥 CSV İndir", csv, "renk_analiz_sonuc.csv", "text/csv")

else:
    remaining = 3 - len(uploaded)
    st.info(f"📷 Analiz için {remaining} fotoğraf daha yükleyin (Sol Kanat, Orta, Sağ Kanat).")
