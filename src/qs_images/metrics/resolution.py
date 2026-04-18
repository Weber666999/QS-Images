"""Auflösungsanalyse: PPI-Extraktion aus Metadaten und Konformitätsprüfung."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PIL import Image

from qs_images.models import MetrikErgebnis, Status
from qs_images.standards.iso19264 import ISOSchwellenwerte


def _ies_rational(wert: object) -> Optional[float]:
    """Wandelt IFDRational, Tuple oder float in float um."""
    if wert is None:
        return None
    if isinstance(wert, tuple) and len(wert) == 2:
        nenner = wert[1]
        return float(wert[0]) / float(nenner) if nenner else None
    try:
        return float(wert)
    except (TypeError, ValueError):
        return None


def ppi_aus_bild(img: Image.Image) -> tuple[Optional[float], Optional[float]]:
    """Gibt (x_ppi, y_ppi) aus EXIF/TIFF-Tags zurück, oder (None, None)."""
    xres = yres = None
    einheit = 2  # Standard: Zoll (2=Zoll, 3=cm)

    # TIFF: tag_v2 direkt auslesen (Tag 282=XRes, 283=YRes, 296=Unit)
    if hasattr(img, "tag_v2"):
        tags = img.tag_v2
        xres = _ies_rational(tags.get(282))
        yres = _ies_rational(tags.get(283))
        einheit = int(tags.get(296, 2))

    # JPEG/PNG: _getexif() oder info dict
    elif hasattr(img, "_getexif"):
        exif = img._getexif() or {}
        xres = _ies_rational(exif.get(282))
        yres = _ies_rational(exif.get(283))
        einheit = int(exif.get(296, 2))

    # Fallback: PIL info-Dictionary (PNG, etc.)
    elif "dpi" in img.info:
        dpi = img.info["dpi"]
        if isinstance(dpi, (tuple, list)):
            xres, yres = float(dpi[0]), float(dpi[1])
            einheit = 2

    # Einheit cm → PPI umrechnen
    if einheit == 3:
        if xres is not None:
            xres = xres * 2.54
        if yres is not None:
            yres = yres * 2.54

    return xres, yres


def analysiere_aufloesung(
    img: Image.Image,
    schwellen: ISOSchwellenwerte,
    vorlagentyp: str = "foto",
) -> list[MetrikErgebnis]:
    """
    Prüft die Abtastfrequenz (PPI) gegen ISO-19264-Anforderungen.

    vorlagentyp: 'text' | 'foto' | 'fein'
    """
    x_ppi, y_ppi = ppi_aus_bild(img)
    ergebnisse: list[MetrikErgebnis] = []

    min_ppi_map = {
        "text": schwellen.min_ppi_text,
        "foto": schwellen.min_ppi_foto,
        "fein": schwellen.min_ppi_fein,
    }
    min_ppi = min_ppi_map.get(vorlagentyp, schwellen.min_ppi_foto)

    # --- X-Auflösung ---
    if x_ppi is None:
        ergebnisse.append(MetrikErgebnis(
            name="x_ppi",
            bezeichnung="Horizontale Auflösung (PPI)",
            wert=None,
            einheit="PPI",
            status=Status.WARNUNG,
            schwellenwert=f"≥ {min_ppi} PPI",
            details="Kein XResolution-EXIF-Tag vorhanden.",
        ))
    else:
        ergebnisse.append(MetrikErgebnis(
            name="x_ppi",
            bezeichnung="Horizontale Auflösung (PPI)",
            wert=round(x_ppi, 1),
            einheit="PPI",
            status=Status.BESTANDEN if x_ppi >= min_ppi else Status.FEHLGESCHLAGEN,
            schwellenwert=f"≥ {min_ppi} PPI",
            details=f"Vorlagentyp: {vorlagentyp}",
        ))

    # --- Y-Auflösung ---
    if y_ppi is None:
        ergebnisse.append(MetrikErgebnis(
            name="y_ppi",
            bezeichnung="Vertikale Auflösung (PPI)",
            wert=None,
            einheit="PPI",
            status=Status.WARNUNG,
            schwellenwert=f"≥ {min_ppi} PPI",
            details="Kein YResolution-EXIF-Tag vorhanden.",
        ))
    else:
        ergebnisse.append(MetrikErgebnis(
            name="y_ppi",
            bezeichnung="Vertikale Auflösung (PPI)",
            wert=round(y_ppi, 1),
            einheit="PPI",
            status=Status.BESTANDEN if y_ppi >= min_ppi else Status.FEHLGESCHLAGEN,
            schwellenwert=f"≥ {min_ppi} PPI",
            details=f"Vorlagentyp: {vorlagentyp}",
        ))

    # --- Seitenverhältnis-Warnung bei Diskrepanz ---
    if x_ppi and y_ppi and abs(x_ppi - y_ppi) / max(x_ppi, y_ppi) > 0.02:
        ergebnisse.append(MetrikErgebnis(
            name="ppi_diskrepanz",
            bezeichnung="PPI-Diskrepanz X/Y",
            wert=round(abs(x_ppi - y_ppi), 1),
            einheit="PPI",
            status=Status.WARNUNG,
            schwellenwert="< 2 % Abweichung",
            details=f"X={x_ppi:.1f} PPI ≠ Y={y_ppi:.1f} PPI – nicht-quadratische Pixel.",
        ))

    # --- Pixelgröße in Megapixel ---
    mp = (img.width * img.height) / 1_000_000
    ergebnisse.append(MetrikErgebnis(
        name="megapixel",
        bezeichnung="Bildgröße",
        wert=round(mp, 2),
        einheit="MP",
        status=Status.NA,
        details=f"{img.width} × {img.height} Pixel",
    ))

    return ergebnisse
