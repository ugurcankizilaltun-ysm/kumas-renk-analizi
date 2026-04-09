"""
CSS ve tema yönetimi.
"""

import streamlit as st


def inject_css():
    """Uygulamanın genel CSS stillerini enjekte et."""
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
        .status-pass {
            color: #4ade80;
            background: rgba(34,197,94,0.15);
            padding: 2px 10px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: 600;
        }
        .status-fail {
            color: #f87171;
            background: rgba(239,68,68,0.15);
            padding: 2px 10px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: 600;
        }
        .status-warn {
            color: #facc15;
            background: rgba(234,179,8,0.15);
            padding: 2px 10px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: 600;
        }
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
        .quality-warn {
            background: linear-gradient(135deg, rgba(234,179,8,0.08), rgba(234,179,8,0.04));
            border: 1px solid rgba(234,179,8,0.25);
            border-radius: 12px; padding: 12px 16px;
        }
        div[data-testid="stFileUploader"] label p { font-size: 13px; }
    </style>
    """, unsafe_allow_html=True)
