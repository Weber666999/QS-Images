"""Tonwertanalyse: Histogramm, Dynamikumfang, Clipping-Erkennung."""

from __future__ import annotations

import numpy as np
from PIL import Image

from qs_images.models import MetrikErgebnis, Status
from qs_images.standards.iso19264 import ISOSchwellenwerte


def analysiere_tonwerte(
    img: Image.Image,
    schwellen: ISOSchwellenwerte,
) -> list[MetrikErgebnis]:
    """
    Analysiert die Tonwertverteilung des Bildes.

    Gemessene Größen:
    - Shadow-Clipping: Anteil vollschwarz geclippter Pixel
    - Highlight-Clipping: Anteil vollweiß geclippter Pixel
    - Dynamikumfang (5.–95. Perzentil, normiert 0–1)
    - Mittlere Helligkeit
    - Kontrast (Standardabweichung der Helligkeit)
    """
    ergebnisse: list[MetrikErgebnis] = []

    gray = np.array(img.convert("L"), dtype=np.float32)
    total = gray.size

    hist, _ = np.histogram(gray, bins=256, range=(0, 256))
    cumsum = np.cumsum(hist)

    def _clipping_status(pct: float, schwelle: float) -> Status:
        if pct <= schwelle:
            return Status.BESTANDEN
        if pct <= 10.0:  # Warnung bis 10 %, darüber eindeutiger Fehler
            return Status.WARNUNG
        return Status.FEHLGESCHLAGEN

    # Shadow-Clipping (Pixel bei 0 = reines Schwarz)
    shadow_pct = float(hist[0]) / total * 100
    ergebnisse.append(MetrikErgebnis(
        name="shadow_clipping",
        bezeichnung="Tiefenclipping",
        wert=round(shadow_pct, 3),
        einheit="%",
        status=_clipping_status(shadow_pct, schwellen.max_clipping_pct),
        schwellenwert=f"≤ {schwellen.max_clipping_pct} %",
        details="Anteil vollschwarz geclippter Pixel (Tonwert 0).",
    ))

    # Highlight-Clipping (Pixel bei 255 = reines Weiß)
    highlight_pct = float(hist[255]) / total * 100
    ergebnisse.append(MetrikErgebnis(
        name="highlight_clipping",
        bezeichnung="Lichterclipping",
        wert=round(highlight_pct, 3),
        einheit="%",
        status=_clipping_status(highlight_pct, schwellen.max_clipping_pct),
        schwellenwert=f"≤ {schwellen.max_clipping_pct} %",
        details="Anteil vollweiß geclippter Pixel (Tonwert 255).",
    ))

    # Dynamikumfang: 5.–95. Perzentil (robust gegenüber extremen Ausreißern)
    p05_idx = int(np.searchsorted(cumsum, total * 0.05))
    p95_idx = int(np.searchsorted(cumsum, total * 0.95))
    dynamik = (p95_idx - p05_idx) / 255.0
    ergebnisse.append(MetrikErgebnis(
        name="dynamikumfang",
        bezeichnung="Dynamikumfang (5.–95. Pz.)",
        wert=round(dynamik, 3),
        status=(
            Status.BESTANDEN
            if dynamik >= schwellen.min_dynamik
            else Status.WARNUNG
        ),
        schwellenwert=f"≥ {schwellen.min_dynamik:.2f} (normiert)",
        details=(
            f"Tonwerte von {p05_idx} bis {p95_idx} "
            f"({p95_idx - p05_idx} Stufen genutzt)."
        ),
    ))

    # Mittlere Helligkeit
    mittlere_helligkeit = float(np.mean(gray))
    ergebnisse.append(MetrikErgebnis(
        name="mittlere_helligkeit",
        bezeichnung="Mittlere Helligkeit",
        wert=round(mittlere_helligkeit, 1),
        einheit="Tonwert (0–255)",
        status=Status.NA,
        details="Informativ – kein ISO-Schwellenwert.",
    ))

    # Kontrast (Standardabweichung)
    kontrast = float(np.std(gray))
    ergebnisse.append(MetrikErgebnis(
        name="kontrast",
        bezeichnung="Kontrast (Standardabweichung)",
        wert=round(kontrast, 1),
        einheit="Tonwert",
        status=Status.NA,
        details="Informativ – kein ISO-Schwellenwert.",
    ))

    return ergebnisse
