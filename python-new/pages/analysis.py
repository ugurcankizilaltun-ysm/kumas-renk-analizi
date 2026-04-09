"""
Kumaş Renk Analizi — Ana Analiz Sayfası
Kanat farkı ve renk devamlılığı tespit aracı.
"""

import streamlit as st
import numpy as np
import hashlib
from PIL import Image

from color_engine import (
    CUSTOMERS, ILLUMINANT_LABELS, ILLUMINANT_WP,
    compute_zone_lab, compute_delta, check_tolerance, interpret_delta_e,
)
from utils.style import inject_css
from utils.state import init_session_state, reset_analysis


# ──────────────────────────────────────────────
# Cache: Görüntü Lab hesaplama
# ──────────────────────────────────────────────
@st.cache_data(show_spinner=False)
def cached_compute_zone_lab(image_bytes: bytes, illuminant: str) -> dict:
    """Görüntü byte + illuminant bazlı cache'li Lab hesaplama."""
    img = Image.open(__import__("io").BytesIO(image_bytes))
    result = compute_zone_lab(img, illuminant)
    # numpy array'leri serialize edilebilir hale getir
    return {
        "lab": result["lab"].tolist(),
        "lab_clean": result["lab_clean"].tolist(),
        "lch": result["lch"].tolist(),
        "lch_clean": result["lch_clean"].tolist(),
        "cam16ucs": result["cam16ucs"].tolist(),
        "cam16ucs_clean": result["cam16ucs_clean"].tolist(),
        "rgb": result["rgb"].tolist(),
        "quality": {
            "lab_std": result["quality"]["lab_std"].tolist(),
            "overall_std": result["quality"]["overall_std"],
            "outlier_count": result["quality"]["outlier_count"],
            "total_cells": result["quality"]["total_cells"],
            "is_uniform": result["quality"]["is_uniform"],
        },
    }


def run():
    """Analiz sayfasının ana fonksiyonu."""
    init_session_state()
    inject_css()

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
            options=["cmc", "de2000", "cam16ucs"],
            format_func=lambda x: {"cmc": "CMC 2:1", "de2000": "CIEDE2000", "cam16ucs": "CAM16-UCS"}[x],
            horizontal=True,
            label_visibility="collapsed",
        )
        if formula == "de2000":
            st.warning("Toleranslar müşterinin CMC standardına göre tanımlıdır.", icon="⚠️")
        elif formula == "cam16ucs":
            st.info("CAM16-UCS referans amaçlıdır. Toleranslar CMC standardına göre tanımlıdır.", icon="ℹ️")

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
    formula_label = {"cmc": "CMC 2:1", "de2000": "CIEDE2000", "cam16ucs": "CAM16-UCS"}[formula]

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
    uploaded_bytes = {}
    for i, (col, name, key) in enumerate(zip(cols, zone_names, zone_keys)):
        with col:
            st.markdown(f"**{name}**")
            f = st.file_uploader(
                f"{name} fotoğrafı",
                type=["png", "jpg", "jpeg", "webp"],
                key=f"upload_{key}",
                label_visibility="collapsed",
            )
            if f:
                raw_bytes = f.getvalue()
                img = Image.open(f)
                st.image(img, width="stretch")
                uploaded[key] = img
                uploaded_bytes[key] = raw_bytes

    # ──────────────────────────────────────────────
    # Analiz
    # ──────────────────────────────────────────────
    if len(uploaded) == 3:
        if st.button("🔬 Analizi Başlat", type="primary", use_container_width=True):
            with st.spinner("Renk analizi yapılıyor..."):

                # Her bölge için her illuminant altında Lab hesapla (cache'li)
                zone_data = {}
                for key, name in zip(zone_keys, zone_names):
                    lab_by_ill = {}
                    for ill in preset["illuminants"]:
                        lab_by_ill[ill] = cached_compute_zone_lab(uploaded_bytes[key], ill)
                    zone_data[key] = {"name": name, "lab_by_ill": lab_by_ill}

                st.session_state.zone_data = zone_data
                st.session_state.analysis_done = True

    # ──────────────────────────────────────────────
    # Sonuçlar (session state'den)
    # ──────────────────────────────────────────────
    if st.session_state.analysis_done and st.session_state.zone_data:
        zone_data = st.session_state.zone_data

        # ─── Görüntü Kalite Uyarıları ───
        quality_warnings = []
        for key, name in zip(zone_keys, zone_names):
            primary_ill = preset["illuminants"][0]
            q = zone_data[key]["lab_by_ill"][primary_ill]["quality"]
            if not q["is_uniform"]:
                quality_warnings.append(
                    f"**{name}**: Yüksek renk varyansı (σ={q['overall_std']:.2f}). "
                    f"Aydınlatma dengesizliği veya doku artefaktı olabilir."
                )
            if q["outlier_count"] > 0:
                quality_warnings.append(
                    f"**{name}**: {q['outlier_count']}/{q['total_cells']} hücre aykırı değer olarak tespit edildi."
                )

        if quality_warnings:
            st.markdown("---")
            for warn in quality_warnings:
                st.markdown(f"""
                <div class="quality-warn">⚠️ {warn}</div>
                """, unsafe_allow_html=True)
                st.markdown("")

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
                cam16 = z["cam16ucs"]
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
                        <b>J':</b> {cam16[0]:.2f} &nbsp; <b>a':</b> {cam16[1]:.2f} &nbsp; <b>b':</b> {cam16[2]:.2f}<br>
                        <b>RGB:</b> {rgb[0]}, {rgb[1]}, {rgb[2]}
                    </div>
                </div>
                """, unsafe_allow_html=True)

        # ─── 3D Lab Renk Uzayı ───
        _render_3d_lab_plot(zone_data, zone_keys, zone_names, primary_ill, tol)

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
                lab1 = np.array(zone_data[from_key]["lab_by_ill"][ill]["lab"])
                lab2 = np.array(zone_data[to_key]["lab_by_ill"][ill]["lab"])
                cam1 = np.array(zone_data[from_key]["lab_by_ill"][ill]["cam16ucs"])
                cam2 = np.array(zone_data[to_key]["lab_by_ill"][ill]["cam16ucs"])

                result = compute_delta(lab1, lab2, formula, cam16ucs1=cam1, cam16ucs2=cam2)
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

                comp_label_de = f"ΔE {formula_label}"
                comp_label_dl = "ΔJ' (Açıklık)" if formula == "cam16ucs" else "ΔL (Açıklık)"
                comp_label_dc = "ΔC' (Kroma)" if formula == "cam16ucs" else "ΔC (Kroma)"
                comp_label_dh = "ΔH' (Ton)" if formula == "cam16ucs" else "ΔH (Ton)"

                if is_primary:
                    mc = st.columns(4)
                    items = [
                        (comp_label_de, result["DE"], de_tol, de_status, True),
                        (comp_label_dl, result["DL"], tol["DL"], dl_status, False),
                        (comp_label_dc, result["DC"], tol["DC"], dc_status, False),
                        (comp_label_dh, result["DH"], tol["DH"], dh_status, False),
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
                    interp = interpret_delta_e(result["DE"])
                    st.caption(f"💡 {interp}")
                else:
                    mc = st.columns(1)
                    color = {"pass": "🟢", "warn": "🟡", "fail": "🔴"}[de_status]
                    mc[0].metric(
                        label=f"{color} {comp_label_de}",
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

            dl_label = "ΔJ'" if formula == "cam16ucs" else "ΔL"
            dc_label = "ΔC'" if formula == "cam16ucs" else "ΔC"
            dh_label = "ΔH'" if formula == "cam16ucs" else "ΔH"

            st.markdown(f"""
            <div class="{box_class}">
                <h2 style="color:{color}; margin:0;">{icon} {msg}</h2>
                <p style="color:#94a3b8; margin-top:8px; font-size:13px;">
                    {preset['name']} • {formula_label} •
                    Maks ΔE: {max_de:.3f} | {dl_label}: {max_dl:.3f} | {dc_label}: {max_dc:.3f} | {dh_label}: {max_dh:.3f}
                </p>
            </div>
            """, unsafe_allow_html=True)

            # Session state'e kaydet (history ve reports için)
            st.session_state.last_results = {
                "zone_data": zone_data,
                "pairs": pairs,
                "preset": preset,
                "formula": formula,
                "tol": tol,
                "overall_pass": overall_pass,
                "max_de": max_de,
                "max_dl": max_dl,
                "max_dc": max_dc,
                "max_dh": max_dh,
            }
            st.session_state.last_all_results = all_results

        # ─── Ölçümü Kaydet ───
        _render_save_measurement(preset, formula, formula_label, all_results, tol, zone_data, pairs)

        # ─── Detay Tablosu ───
        st.markdown("---")
        with st.expander("📋 Detaylı Veri Tablosu"):
            import pandas as pd
            rows = []
            for from_key, to_key, label in pairs:
                for ill in preset["illuminants"]:
                    lab1 = np.array(zone_data[from_key]["lab_by_ill"][ill]["lab"])
                    lab2 = np.array(zone_data[to_key]["lab_by_ill"][ill]["lab"])
                    cam1 = np.array(zone_data[from_key]["lab_by_ill"][ill]["cam16ucs"])
                    cam2 = np.array(zone_data[to_key]["lab_by_ill"][ill]["cam16ucs"])
                    r = compute_delta(lab1, lab2, formula, cam16ucs1=cam1, cam16ucs2=cam2)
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
        if remaining > 0:
            st.info(f"📷 Analiz için {remaining} fotoğraf daha yükleyin (Sol Kanat, Orta, Sağ Kanat).")


# ──────────────────────────────────────────────
# 3D Lab Renk Uzayı Görselleştirmesi
# ──────────────────────────────────────────────
def _render_3d_lab_plot(zone_data, zone_keys, zone_names, primary_ill, tol):
    """Plotly ile 3D Lab renk uzayı görselleştirmesi."""
    try:
        import plotly.graph_objects as go
    except ImportError:
        return

    with st.expander("🌐 3D Lab Renk Uzayı", expanded=False):
        fig = go.Figure()

        colors = ["#3b82f6", "#10b981", "#f59e0b"]

        for i, (key, name) in enumerate(zip(zone_keys, zone_names)):
            z = zone_data[key]["lab_by_ill"][primary_ill]
            lab = z["lab"]
            rgb = z["rgb"]
            hex_color = f"rgb({rgb[0]},{rgb[1]},{rgb[2]})"

            fig.add_trace(go.Scatter3d(
                x=[lab[1]], y=[lab[2]], z=[lab[0]],
                mode="markers+text",
                marker=dict(size=12, color=hex_color, line=dict(width=2, color=colors[i])),
                text=[name],
                textposition="top center",
                name=name,
                hovertemplate=f"<b>{name}</b><br>L*: {lab[0]:.2f}<br>a*: {lab[1]:.2f}<br>b*: {lab[2]:.2f}<extra></extra>",
            ))

        # Tolerans elipsoidi (orta bölge etrafında wireframe)
        center_lab = zone_data["center"]["lab_by_ill"][primary_ill]["lab"]
        u = np.linspace(0, 2 * np.pi, 20)
        v = np.linspace(0, np.pi, 20)
        a_radius = tol["DC"]
        b_radius = tol["DH"]
        l_radius = tol["DL"]

        x = center_lab[1] + a_radius * np.outer(np.cos(u), np.sin(v))
        y = center_lab[2] + b_radius * np.outer(np.sin(u), np.sin(v))
        z = center_lab[0] + l_radius * np.outer(np.ones_like(u), np.cos(v))

        fig.add_trace(go.Surface(
            x=x, y=y, z=z,
            opacity=0.15,
            colorscale=[[0, "rgba(34,197,94,0.3)"], [1, "rgba(34,197,94,0.3)"]],
            showscale=False,
            name="Tolerans Bölgesi",
            hoverinfo="skip",
        ))

        fig.update_layout(
            scene=dict(
                xaxis_title="a* (Yeşil-Kırmızı)",
                yaxis_title="b* (Mavi-Sarı)",
                zaxis_title="L* (Açıklık)",
                bgcolor="rgba(10,14,23,0.8)",
            ),
            margin=dict(l=0, r=0, t=30, b=0),
            height=450,
            paper_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#94a3b8"),
            showlegend=True,
            legend=dict(bgcolor="rgba(0,0,0,0.3)"),
        )

        st.plotly_chart(fig, use_container_width=True)


# ──────────────────────────────────────────────
# Ölçüm Kaydetme
# ──────────────────────────────────────────────
def _render_save_measurement(preset, formula, formula_label, all_results, tol, zone_data, pairs):
    """Ölçüm kaydetme formu."""
    st.markdown("---")
    with st.expander("💾 Ölçümü Kaydet", expanded=False):
        try:
            from utils.db import save_measurement
        except ImportError:
            st.info("Veritabanı modülü yükleniyor...")
            return

        with st.form("save_measurement_form"):
            col1, col2 = st.columns(2)
            batch_id = col1.text_input("Parti No", placeholder="ör: BATCH-2026-001")
            operator = col2.text_input("Operatör", placeholder="ör: Mehmet")
            fabric_type = col1.text_input("Kumaş Tipi", placeholder="ör: Pamuk Jersey")
            color_ref = col2.text_input("Renk Referansı", placeholder="ör: Pantone 19-4052")
            notes = st.text_area("Notlar", placeholder="Opsiyonel notlar...")

            if st.form_submit_button("Kaydet", use_container_width=True):
                if not batch_id:
                    st.error("Parti No zorunludur.")
                elif not all_results:
                    st.error("Önce analiz yapın.")
                else:
                    primary_ill = preset["illuminants"][0]
                    for idx, (from_key, to_key, label) in enumerate(pairs):
                        if idx < len(all_results):
                            r = all_results[idx]
                            overall_pass = (
                                r["DE"] <= tol["DE"]
                                and abs(r["DL"]) <= tol["DL"]
                                and abs(r["DC"]) <= tol["DC"]
                                and abs(r["DH"]) <= tol["DH"]
                            )
                            save_measurement(
                                batch_id=batch_id,
                                customer=preset["name"],
                                formula=formula,
                                illuminant=primary_ill,
                                zone_pair=label,
                                de=r["DE"],
                                dl=r["DL"],
                                dc=r["DC"],
                                dh=r["DH"],
                                status="pass" if overall_pass else "fail",
                                operator=operator,
                                fabric_type=fabric_type,
                                color_ref=color_ref,
                                notes=notes,
                            )
                    st.success(f"✅ {len(pairs)} ölçüm kaydedildi (Parti: {batch_id})")
                    st.session_state.measurement_count += len(pairs)
