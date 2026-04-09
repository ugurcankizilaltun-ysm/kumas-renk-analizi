"""
Ölçüm Geçmişi ve Trend Takibi Sayfası
SPC (Statistical Process Control) uyarıları ile renk sapması tespiti.
"""

import streamlit as st
import pandas as pd
from datetime import datetime, timedelta

from utils.style import inject_css
from utils.state import init_session_state


def run():
    init_session_state()
    inject_css()

    st.markdown("# 📈 Ölçüm Geçmişi ve Trend Takibi")

    from utils.db import (
        get_history, get_batch_list, get_batch_measurements,
        get_trend_data, get_spc_alerts, get_statistics,
    )

    # ──────────────────────────────────────────────
    # Filtreler
    # ──────────────────────────────────────────────
    with st.sidebar:
        st.markdown("## 📈 Geçmiş Filtreleri")
        st.markdown("---")

        filter_customer = st.text_input("Müşteri", placeholder="Tümü")
        filter_batch = st.text_input("Parti No", placeholder="Tümü")

        col1, col2 = st.columns(2)
        date_from = col1.date_input("Başlangıç", value=datetime.now() - timedelta(days=30))
        date_to = col2.date_input("Bitiş", value=datetime.now())

    customer_filter = filter_customer if filter_customer else None
    batch_filter = filter_batch if filter_batch else None

    # ──────────────────────────────────────────────
    # İstatistik Kartları
    # ──────────────────────────────────────────────
    stats = get_statistics(customer_filter)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Toplam Ölçüm", stats["total"])
    col2.metric("Başarı Oranı", f"{stats['pass_rate']:.1f}%")
    col3.metric("Ort. ΔE", f"{stats['avg_de']:.3f}")
    col4.metric("Maks. ΔE", f"{stats['max_de']:.3f}")

    # ──────────────────────────────────────────────
    # SPC Uyarıları
    # ──────────────────────────────────────────────
    alerts = get_spc_alerts(customer_filter)
    if alerts:
        st.markdown("---")
        st.markdown("## ⚠️ SPC Uyarıları")
        st.caption("3 ardışık artan ΔE değeri tespit edilen bölgeler:")
        for alert in alerts[-5:]:
            st.warning(
                f"**{alert['batch_id']}** — {alert['message']}",
                icon="📈",
            )

    # ──────────────────────────────────────────────
    # Trend Grafiği
    # ──────────────────────────────────────────────
    st.markdown("---")
    st.markdown("## 📊 ΔE Trend Grafiği")

    trend_data = get_trend_data(customer_filter, limit=200)

    if trend_data:
        df_trend = pd.DataFrame(trend_data)
        df_trend["timestamp"] = pd.to_datetime(df_trend["timestamp"])

        try:
            import plotly.express as px
            import plotly.graph_objects as go

            fig = px.line(
                df_trend,
                x="timestamp",
                y="de",
                color="zone_pair",
                markers=True,
                labels={"de": "ΔE", "timestamp": "Zaman", "zone_pair": "Bölge Çifti"},
                title="ΔE Zaman Serisi",
            )

            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(10,14,23,0.8)",
                font=dict(color="#94a3b8"),
                height=400,
                legend=dict(bgcolor="rgba(0,0,0,0.3)"),
            )

            # Status renklerini ayarla
            for trace in fig.data:
                trace.update(line=dict(width=2))

            st.plotly_chart(fig, use_container_width=True)

        except ImportError:
            st.line_chart(df_trend.set_index("timestamp")["de"])

        # Bileşen trend grafikleri
        with st.expander("📐 Bileşen Trendleri (ΔL, ΔC, ΔH)"):
            try:
                fig2 = go.Figure()
                for comp, name, color in [
                    ("dl", "ΔL", "#3b82f6"),
                    ("dc", "ΔC", "#10b981"),
                    ("dh", "ΔH", "#f59e0b"),
                ]:
                    fig2.add_trace(go.Scatter(
                        x=df_trend["timestamp"],
                        y=df_trend[comp].abs(),
                        mode="lines+markers",
                        name=name,
                        line=dict(color=color, width=2),
                        marker=dict(size=4),
                    ))

                fig2.update_layout(
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(10,14,23,0.8)",
                    font=dict(color="#94a3b8"),
                    height=350,
                    yaxis_title="Mutlak Değer",
                    xaxis_title="Zaman",
                    legend=dict(bgcolor="rgba(0,0,0,0.3)"),
                )
                st.plotly_chart(fig2, use_container_width=True)
            except Exception:
                st.info("Plotly yüklü değil — bileşen grafikleri gösterilemiyor.")

    else:
        st.info("Henüz ölçüm kaydı bulunmuyor. Analiz sayfasından ölçüm kaydedebilirsiniz.")

    # ──────────────────────────────────────────────
    # Parti Listesi
    # ──────────────────────────────────────────────
    st.markdown("---")
    st.markdown("## 📦 Parti Listesi")

    batches = get_batch_list()
    if batches:
        df_batches = pd.DataFrame(batches)
        st.dataframe(df_batches, use_container_width=True, hide_index=True)

        selected_batch = st.selectbox(
            "Parti seçin (detay görüntüleme)",
            options=[b["batch_name"] for b in batches],
            index=None,
            placeholder="Parti seçin...",
        )

        if selected_batch:
            batch_measurements = get_batch_measurements(selected_batch)
            if batch_measurements:
                st.markdown(f"### Parti: {selected_batch}")
                df_bm = pd.DataFrame(batch_measurements)
                st.dataframe(df_bm, use_container_width=True, hide_index=True)
    else:
        st.info("Henüz parti kaydı bulunmuyor.")

    # ──────────────────────────────────────────────
    # Geçmiş Tablosu
    # ──────────────────────────────────────────────
    st.markdown("---")
    st.markdown("## 📋 Tüm Ölçümler")

    history = get_history(
        customer=customer_filter,
        batch_id=batch_filter,
        date_from=str(date_from) if date_from else None,
        date_to=str(date_to) if date_to else None,
    )

    if history:
        df = pd.DataFrame(history)
        st.dataframe(df, use_container_width=True, hide_index=True)

        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button("📥 Geçmişi CSV İndir", csv, "olcum_gecmisi.csv", "text/csv")
    else:
        st.info("Filtrelere uygun ölçüm bulunamadı.")
