"""
Canlı Kamera Entegrasyonu Sayfası
WebRTC ile canlı kamera görüntüsü ve bölge yakalama.
"""

import streamlit as st
import numpy as np
from PIL import Image

from utils.style import inject_css
from utils.state import init_session_state


def run():
    init_session_state()
    inject_css()

    st.markdown("# 📹 Canlı Kamera")

    # WebRTC kontrolü
    try:
        from streamlit_webrtc import webrtc_streamer, VideoTransformerBase
        import cv2
        HAS_WEBRTC = True
    except ImportError:
        HAS_WEBRTC = False

    if not HAS_WEBRTC:
        st.warning(
            "Canlı kamera için `streamlit-webrtc` ve `opencv-python` gereklidir.\n\n"
            "Yükleme:\n```\npip install streamlit-webrtc opencv-python\n```",
            icon="📹",
        )
        st.markdown("---")
        _render_static_capture()
        return

    # ──────────────────────────────────────────────
    # WebRTC Canlı Yayın
    # ──────────────────────────────────────────────
    st.markdown("### Canlı Görüntü")
    st.caption("Kumaşı kamera altına yerleştirin. Bölge çizgileri otomatik gösterilir.")

    class ZoneOverlay(VideoTransformerBase):
        """Canlı görüntüye bölge çizgileri ekle."""

        def transform(self, frame):
            img = frame.to_ndarray(format="bgr24")
            h, w = img.shape[:2]

            # 3 bölge çizgisi (sol kanat | orta | sağ kanat)
            third = w // 3
            cv2.line(img, (third, 0), (third, h), (0, 255, 0), 2)
            cv2.line(img, (2 * third, 0), (2 * third, h), (0, 255, 0), 2)

            # Bölge etiketleri
            font = cv2.FONT_HERSHEY_SIMPLEX
            cv2.putText(img, "SOL", (third // 2 - 20, 30), font, 0.7, (0, 255, 0), 2)
            cv2.putText(img, "ORTA", (third + third // 2 - 25, 30), font, 0.7, (0, 255, 0), 2)
            cv2.putText(img, "SAG", (2 * third + third // 2 - 20, 30), font, 0.7, (0, 255, 0), 2)

            return img

    ctx = webrtc_streamer(
        key="fabric-camera",
        video_transformer_factory=ZoneOverlay,
        media_stream_constraints={"video": True, "audio": False},
    )

    st.markdown("---")

    # ──────────────────────────────────────────────
    # Kare Yakalama
    # ──────────────────────────────────────────────
    st.markdown("### 📸 Bölge Yakalama")
    st.caption("Canlı yayın aktifken aşağıdaki butona basarak kare yakalayabilirsiniz.")

    if ctx.video_transformer:
        if st.button("📸 Kare Yakala", type="primary", use_container_width=True):
            st.info(
                "Kare yakalama özelliği, WebRTC async yapısı nedeniyle "
                "şu an doğrudan snapshot desteklemiyor. "
                "Alternatif olarak aşağıdaki statik yakalama modunu kullanın."
            )

    st.markdown("---")
    _render_static_capture()


def _render_static_capture():
    """Statik kamera yakalama (Streamlit camera_input)."""
    st.markdown("### 📷 Statik Yakalama")
    st.caption("Tarayıcı kameranızı kullanarak tek seferde fotoğraf çekin.")

    zone_names = ["Sol Kanat", "Orta", "Sağ Kanat"]
    zone_keys = ["left", "center", "right"]

    cols = st.columns(3)
    captured = {}

    for i, (col, name, key) in enumerate(zip(cols, zone_names, zone_keys)):
        with col:
            st.markdown(f"**{name}**")
            img_file = st.camera_input(f"{name} yakala", key=f"cam_{key}", label_visibility="collapsed")
            if img_file:
                img = Image.open(img_file)
                captured[key] = img
                st.image(img, width=None)

    if len(captured) == 3:
        st.success("3 bölge yakalandı! Analiz sayfasına geçerek sonuçları görebilirsiniz.")

        if st.button("📸 Fotoğrafları Analiz Sayfasına Aktar", type="primary", use_container_width=True):
            st.session_state.zone_images = captured
            st.info("Fotoğraflar session state'e kaydedildi. Analiz sayfasına geçin.")
    elif len(captured) > 0:
        remaining = 3 - len(captured)
        st.info(f"📷 {remaining} bölge daha yakalayın.")
