"""Schärfemessung: Laplacian-Varianz-Methode (Fokusqualität)."""

from __future__ import annotations

import math

import numpy as np
from PIL import Image
from scipy.ndimage import convolve

from qs_images.models import MetrikErgebnis, Status
from qs_images.standards.iso19264 import ISOSchwellenwerte

# Laplace-Operator (4-er Nachbarschaft)
_LAPLACE_KERN = np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], dtype=np.float32)

# Normierungskonstante: Laplace-Varianz-Score 1.0 entspricht diesem Rohwert.
# Empirisch: sehr scharfe Archivscans liegen typischerweise bei > 500.
_NORMIERUNGSWERT = 800.0


def _laplace_varianz(gray: np.ndarray) -> float:
    """Berechnet die Laplacian-Varianz als Schärfemaß."""
    conv = convolve(gray, _LAPLACE_KERN, mode="reflect")
    return float(np.var(conv))


def _schaerfe_score(varianz: float) -> float:
    """Normiert die Laplace-Varianz auf [0, 1] mit logarithmischer Skala."""
    if varianz <= 0:
        return 0.0
    score = math.log1p(varianz) / math.log1p(_NORMIERUNGSWERT)
    return min(1.0, score)


def analysiere_schaerfe(
    img: Image.Image,
    schwellen: ISOSchwellenwerte,
) -> list[MetrikErgebnis]:
    """
    Misst die Bildschärfe (Fokusqualität) anhand der Laplacian-Varianz.

    Hinweis: Dies ist eine pixel-basierte Schärfeschätzung und kein Ersatz für
    eine MTF-Messung mit normierten Testtafeln nach ISO 19264.
    """
    ergebnisse: list[MetrikErgebnis] = []

    gray = np.array(img.convert("L"), dtype=np.float32)

    # Bei sehr großen Bildern: Zentrumsausschnitt (3000×3000 max) für Performance
    if gray.shape[0] > 3000 or gray.shape[1] > 3000:
        y0 = (gray.shape[0] - 3000) // 2
        x0 = (gray.shape[1] - 3000) // 2
        gray = gray[y0: y0 + 3000, x0: x0 + 3000]

    varianz = _laplace_varianz(gray)
    score = _schaerfe_score(varianz)

    # Bewertung
    if score >= schwellen.min_schaerfe:
        s_status = Status.BESTANDEN
        s_detail = ""
    elif score >= schwellen.min_schaerfe * 0.6:
        s_status = Status.WARNUNG
        s_detail = "Bild erscheint leicht unscharf. Fokus und Stabilisierung prüfen."
    else:
        s_status = Status.FEHLGESCHLAGEN
        s_detail = (
            "Bild ist deutlich unscharf oder stark verrauscht. "
            "Aufnahme prüfen (Bewegungsunschärfe, Defokus, Kameravibration)."
        )

    ergebnisse.append(MetrikErgebnis(
        name="schaerfe_score",
        bezeichnung="Schärfe-Score (normiert)",
        wert=round(score, 3),
        status=s_status,
        schwellenwert=f"≥ {schwellen.min_schaerfe:.2f}",
        details=s_detail or f"Laplace-Varianz: {varianz:.1f}",
    ))

    ergebnisse.append(MetrikErgebnis(
        name="laplace_varianz",
        bezeichnung="Laplace-Varianz (Rohwert)",
        wert=round(varianz, 1),
        status=Status.NA,
        details=(
            "Pixel-basierte Schärfeschätzung. "
            "MTF-Messung mit ISO-Testtafel nicht ersetzt."
        ),
    ))

    return ergebnisse
