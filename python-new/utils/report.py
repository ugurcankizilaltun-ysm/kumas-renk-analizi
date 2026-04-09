"""
PDF rapor üretimi — fpdf2 kullanır (pure Python, Windows uyumlu).
"""

from datetime import datetime
from fpdf import FPDF


def _sanitize(text: str) -> str:
    """Unicode karakterleri ASCII karşılıklarıyla değiştir (Helvetica uyumu)."""
    replacements = {
        "\u2014": "--",   # em dash —
        "\u2013": "-",    # en dash –
        "\u2018": "'",    # left single quote '
        "\u2019": "'",    # right single quote '
        "\u201c": '"',    # left double quote "
        "\u201d": '"',    # right double quote "
        "\u2026": "...",  # ellipsis …
        "\u00b0": "o",    # degree °
        "\u0394": "D",    # Delta Δ
        "\u2192": "->",   # arrow →
        "\u2194": "<->",  # double arrow ↔
        "\u00d7": "x",    # multiplication ×
        "\u00b1": "+/-",  # plus-minus ±
    }
    for char, repl in replacements.items():
        text = text.replace(char, repl)
    # Kalan non-ASCII karakterleri kaldır (güvenlik ağı)
    return text.encode("latin-1", errors="replace").decode("latin-1")


class ColorReportPDF(FPDF):
    """Kumaş Renk Analizi PDF raporu."""

    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=15)

    def header(self):
        self.set_font("Helvetica", "B", 14)
        self.cell(0, 10, "Kumas Renk Analizi Raporu", new_x="LMARGIN", new_y="NEXT", align="C")
        self.set_font("Helvetica", "", 8)
        self.cell(0, 5, f"Olusturulma: {datetime.now().strftime('%Y-%m-%d %H:%M')}", new_x="LMARGIN", new_y="NEXT", align="C")
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.cell(0, 10, f"Sayfa {self.page_no()}/{{nb}}", align="C")


def generate_report(
    customer_name: str,
    formula_label: str,
    zone_data: dict,
    pairs: list,
    results: list,
    tol: dict,
    overall_pass: bool,
    max_de: float,
    max_dl: float,
    max_dc: float,
    max_dh: float,
    batch_id: str = "",
    operator: str = "",
    notes: str = "",
) -> bytes:
    """
    Analiz sonuçlarından PDF rapor üret.
    Döndürür: PDF bytes
    """
    pdf = ColorReportPDF()
    pdf.alias_nb_pages()
    pdf.add_page()

    # ─── Genel Bilgiler ───
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, "Genel Bilgiler", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)

    info_data = [
        ("Musteri", _sanitize(customer_name)),
        ("Formul", _sanitize(formula_label)),
        ("Parti No", _sanitize(batch_id) if batch_id else "-"),
        ("Operator", _sanitize(operator) if operator else "-"),
        ("Tarih", datetime.now().strftime("%Y-%m-%d %H:%M")),
    ]

    for label, value in info_data:
        pdf.cell(40, 6, f"{label}:", new_x="RIGHT")
        pdf.cell(0, 6, value, new_x="LMARGIN", new_y="NEXT")

    pdf.ln(5)

    # ─── Genel Sonuç ───
    pdf.set_font("Helvetica", "B", 12)
    verdict = "KANAT FARKI KABUL EDILEBILIR" if overall_pass else "KANAT FARKI TESPIT EDILDI"
    verdict_color = (34, 197, 94) if overall_pass else (239, 68, 68)
    pdf.set_text_color(*verdict_color)
    pdf.cell(0, 10, verdict, new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_text_color(0, 0, 0)

    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, f"Maks DE: {max_de:.3f} | DL: {max_dl:.3f} | DC: {max_dc:.3f} | DH: {max_dh:.3f}",
             new_x="LMARGIN", new_y="NEXT", align="C")

    pdf.ln(5)

    # ─── Toleranslar ───
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, "Toleranslar", new_x="LMARGIN", new_y="NEXT")

    _add_table(pdf, ["Parametre", "Tolerans"], [
        ["DE", f"<= {tol['DE']}"],
        ["DL", f"+/- {tol['DL']}"],
        ["DC", f"+/- {tol['DC']}"],
        ["DH", f"+/- {tol['DH']}"],
    ])

    pdf.ln(5)

    # ─── Bölge Renk Parametreleri ───
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, "Bolge Renk Parametreleri", new_x="LMARGIN", new_y="NEXT")

    zone_keys = ["left", "center", "right"]
    zone_names = ["Sol Kanat", "Orta", "Sag Kanat"]

    if zone_data:
        first_ill = list(list(zone_data.values())[0]["lab_by_ill"].keys())[0]
        zone_rows = []
        for key, name in zip(zone_keys, zone_names):
            if key in zone_data:
                z = zone_data[key]["lab_by_ill"][first_ill]
                lab = z["lab"]
                rgb = z["rgb"]
                zone_rows.append([
                    name,
                    f"{lab[0]:.2f}",
                    f"{lab[1]:.2f}",
                    f"{lab[2]:.2f}",
                    f"{rgb[0]},{rgb[1]},{rgb[2]}",
                ])

        _add_table(pdf, ["Bolge", "L*", "a*", "b*", "RGB"], zone_rows)

    pdf.ln(5)

    # ─── Karşılaştırma Sonuçları ───
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, "Kanat Farki Karsilastirmasi", new_x="LMARGIN", new_y="NEXT")

    if results and pairs:
        result_rows = []
        for idx, (from_key, to_key, label) in enumerate(pairs):
            if idx < len(results):
                r = results[idx]
                status = "UYUMLU" if (
                    r["DE"] <= tol["DE"]
                    and abs(r["DL"]) <= tol["DL"]
                    and abs(r["DC"]) <= tol["DC"]
                    and abs(r["DH"]) <= tol["DH"]
                ) else "UYUMSUZ"
                result_rows.append([
                    label,
                    f"{r['DE']:.4f}",
                    f"{r['DL']:.4f}",
                    f"{r['DC']:.4f}",
                    f"{r['DH']:.4f}",
                    status,
                ])

        _add_table(pdf, ["Karsilastirma", "DE", "DL", "DC", "DH", "Sonuc"], result_rows)

    # ─── Notlar ───
    if notes:
        pdf.ln(5)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 8, "Notlar", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9)
        pdf.multi_cell(0, 5, _sanitize(notes))

    return bytes(pdf.output())


def _add_table(pdf: FPDF, headers: list, rows: list):
    """Basit tablo çiz."""
    pdf.set_font("Helvetica", "B", 9)
    col_width = (pdf.w - 2 * pdf.l_margin) / len(headers)

    # Başlık
    pdf.set_fill_color(240, 240, 240)
    for h in headers:
        pdf.cell(col_width, 7, _sanitize(str(h)), border=1, fill=True, align="C")
    pdf.ln()

    # Satırlar
    pdf.set_font("Helvetica", "", 9)
    for row in rows:
        for cell in row:
            pdf.cell(col_width, 6, _sanitize(str(cell)), border=1, align="C")
        pdf.ln()
