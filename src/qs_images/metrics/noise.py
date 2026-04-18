"""Rauschanalyse: SNR-Schätzung nach Immerkaer (1996), vereinfacht."""

from __future__ import annotations

import math

import numpy as np
from PIL import Image
from scipy.ndimage import median_filter

from qs_images.models import MetrikErgebnis, Status
from qs_images.standards.iso19264 import ISOSchwellenwerte


def _rauschen_sigma(gray: np.ndarray) -> float:
    """
    Schätzt die Rauschstandardabweichung sigma per Medianfilter-Residual.

    Robuste Methode: Residual = Bild - Median(3×3).
    Der MAD (Median Absolute Deviation) des Residuals gibt sigma.
    """
    if gray.size == 0:
        return 0.0
    median = median_filter(gray, size=3, mode="reflect")
    residual = gray - median
    # MAD → sigma (Gaußnäherung: sigma ≈ MAD / 0.6745)
    mad = float(np.median(np.abs(residual)))
    return mad / 0.6745


def analysiere_rauschen(
    img: Image.Image,
    schwellen: ISOSchwellenwerte,
) -> list[MetrikErgebnis]:
    """
    Schätzt das Bildrauschen und berechnet das SNR.

    Formel: SNR (dB) = 20 · log10(μ_signal / σ_rauschen)
    """
    ergebnisse: list[MetrikErgebnis] = []

    gray = np.array(img.convert("L"), dtype=np.float32)

    # Für Performance: Stichprobe aus dem Bildzentrum
    if gray.shape[0] > 2000 or gray.shape[1] > 2000:
        y0 = (gray.shape[0] - 2000) // 2
        x0 = (gray.shape[1] - 2000) // 2
        gray = gray[y0: y0 + 2000, x0: x0 + 2000]

    sigma = _rauschen_sigma(gray)
    mittlere_helligkeit = float(np.mean(gray))

    # SNR berechnen
    if sigma > 0 and mittlere_helligkeit > 0:
        snr_db = 20.0 * math.log10(mittlere_helligkeit / sigma)
    elif sigma == 0:
        snr_db = 99.0  # Kein Rauschen messbar (z.B. synthetisches Bild)
    else:
        snr_db = 0.0

    snr_db = round(snr_db, 1)

    if snr_db >= schwellen.min_snr_db:
        snr_status = Status.BESTANDEN
        snr_detail = ""
    elif snr_db >= schwellen.min_snr_db - 5:
        snr_status = Status.WARNUNG
        snr_detail = "SNR knapp unter Schwellenwert – Beleuchtung oder ISO-Einstellung prüfen."
    else:
        snr_status = Status.FEHLGESCHLAGEN
        snr_detail = (
            "Hohes Bildrauschen festgestellt. "
            "ISO-Wert reduzieren oder Beleuchtung verbessern."
        )

    ergebnisse.append(MetrikErgebnis(
        name="snr_db",
        bezeichnung="Signal-Rausch-Verhältnis (SNR)",
        wert=snr_db,
        einheit="dB",
        status=snr_status,
        schwellenwert=f"≥ {schwellen.min_snr_db} dB",
        details=snr_detail or f"σ_Rauschen ≈ {sigma:.2f} Tonwerte",
    ))

    ergebnisse.append(MetrikErgebnis(
        name="rauschen_sigma",
        bezeichnung="Rausch-Sigma (geschätzt)",
        wert=round(sigma, 3),
        einheit="Tonwert",
        status=Status.NA,
        details="Schätzung per Medianfilter-Residual nach Immerkaer (1996).",
    ))

    return ergebnisse
