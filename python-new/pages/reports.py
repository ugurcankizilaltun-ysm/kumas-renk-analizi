"""
Raporlar Sayfası — PDF rapor üretimi ve geçmiş ölçüm raporları.
"""

import streamlit as st
import pandas as pd
from datetime import datetime

from utils.style import inject_css
from utils.state import init_session_state


def run():
    init_session_state()
    inject_css()

    st.markdown("# 📄 Raporlar")

    tab1, tab2 = st.tabs(["Son Analiz Raporu", "Geçmiş Ölçüm Raporu"])

    # ──────────────────────────────────────────────
    # Tab 1: Son analiz sonucundan rapor
    # ──────────────────────────────────────────────
    with tab1:
        _render_current_analysis_report()

    # ──────────────────────────────────────────────
    # Tab 2: Geçmiş ölçümlerden rapor
    # ──────────────────────────────────────────────
    with tab2:
        _render_history_report()


def _render_current_analysis_report():
    """Son analiz sonucundan PDF rapor üret."""
    last = st.session_state.get("last_results")
    all_results = st.session_state.get("last_all_results")

    if not last or not all_results:
        st.info("Henüz analiz yapılmadı. Önce Analiz sayfasından bir analiz çalıştırın.")
        return

    st.markdown("### Son Analiz Sonucu")

    formula_labels = {"cmc": "CMC 2:1", "de2000": "CIEDE2000", "cam16ucs": "CAM16-UCS"}
    formula_label = formula_labels.get(last["formula"], last["formula"])

    col1, col2, col3 = st.columns(3)
    col1.metric("Müşteri", last["preset"]["name"])
    col2.metric("Formül", formula_label)

    icon = "✅" if last["overall_pass"] else "❌"
    col3.metric("Sonuç", f"{icon} {'UYUMLU' if last['overall_pass'] else 'UYUMSUZ'}")

    st.markdown("---")

    with st.form("report_form"):
        col1, col2 = st.columns(2)
        batch_id = col1.text_input("Parti No", placeholder="ör: BATCH-2026-001")
        operator = col2.text_input("Operatör", placeholder="ör: Mehmet")
        notes = st.text_area("Rapor Notları", placeholder="Opsiyonel notlar...")

        if st.form_submit_button("📄 PDF Rapor Oluştur", use_container_width=True):
            from utils.report import generate_report

            pdf_bytes = generate_report(
                customer_name=last["preset"]["name"],
                formula_label=formula_label,
                zone_data=last["zone_data"],
                pairs=last["pairs"],
                results=all_results,
                tol=last["tol"],
                overall_pass=last["overall_pass"],
                max_de=last["max_de"],
                max_dl=last["max_dl"],
                max_dc=last["max_dc"],
                max_dh=last["max_dh"],
                batch_id=batch_id,
                operator=operator,
                notes=notes,
            )

            filename = f"renk_rapor_{batch_id or 'analiz'}_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
            st.download_button(
                "📥 PDF İndir",
                data=pdf_bytes,
                file_name=filename,
                mime="application/pdf",
                use_container_width=True,
            )
            st.success("PDF rapor oluşturuldu!")


def _render_history_report():
    """Geçmiş ölçümlerden toplu rapor."""
    try:
        from utils.db import get_batch_list, get_batch_measurements
    except ImportError:
        st.info("Veritabanı modülü yüklenemedi.")
        return

    batches = get_batch_list()
    if not batches:
        st.info("Henüz kayıtlı parti bulunmuyor.")
        return

    st.markdown("### Parti Bazlı Rapor")

    selected = st.selectbox(
        "Rapor üretilecek parti seçin",
        options=[b["batch_name"] for b in batches],
        index=None,
        placeholder="Parti seçin...",
    )

    if selected:
        measurements = get_batch_measurements(selected)
        if measurements:
            df = pd.DataFrame(measurements)
            st.dataframe(df, use_container_width=True, hide_index=True)

            # CSV export
            csv = df.to_csv(index=False).encode("utf-8")
            st.download_button(
                "📥 CSV İndir",
                data=csv,
                file_name=f"parti_{selected}_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
            )

            # Basit PDF (geçmiş ölçüm özeti)
            if st.button("📄 Parti Özet PDF", use_container_width=True):
                from utils.report import generate_report

                avg_de = df["de"].mean()
                max_de = df["de"].max()
                max_dl = df["dl"].abs().max()
                max_dc = df["dc"].abs().max()
                max_dh = df["dh"].abs().max()
                all_pass = all(r["status"] == "pass" for r in measurements)

                customer = measurements[0].get("customer", "-")
                formula = measurements[0].get("formula", "cmc")
                formula_labels = {"cmc": "CMC 2:1", "de2000": "CIEDE2000", "cam16ucs": "CAM16-UCS"}

                # Sonuçları pairs formatına dönüştür
                result_list = [{"DE": m["de"], "DL": m["dl"], "DC": m["dc"], "DH": m["dh"]} for m in measurements]
                pair_list = [(m["zone_pair"], "", m["zone_pair"]) for m in measurements]

                # Tolerans bilgisi (ilk kaydın müşterisinden al)
                from color_engine import CUSTOMERS
                tol = {"DE": 1.0, "DL": 1.0, "DC": 1.0, "DH": 1.0}
                for cust in CUSTOMERS.values():
                    if cust["name"] == customer:
                        tol = cust["tol"]
                        break

                pdf_bytes = generate_report(
                    customer_name=customer,
                    formula_label=formula_labels.get(formula, formula),
                    zone_data={},
                    pairs=pair_list,
                    results=result_list,
                    tol=tol,
                    overall_pass=all_pass,
                    max_de=max_de,
                    max_dl=max_dl,
                    max_dc=max_dc,
                    max_dh=max_dh,
                    batch_id=selected,
                    notes=f"Toplam {len(measurements)} olcum. Ort. DE: {avg_de:.3f}",
                )

                st.download_button(
                    "📥 PDF İndir",
                    data=pdf_bytes,
                    file_name=f"parti_rapor_{selected}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )
        else:
            st.warning("Bu partiye ait ölçüm bulunamadı.")
