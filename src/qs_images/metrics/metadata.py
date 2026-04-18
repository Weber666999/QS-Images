"""Metadaten-Validierung: EXIF-Pflichtfelder und Empfehlungen nach ISO 19264."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from qs_images.models import MetrikErgebnis, Status
from qs_images.standards.iso19264 import (
    EMPFOHLENE_METADATEN,
    PFLICHT_METADATEN,
)

# EXIF-Tag-Nummern → lesbarer Name
EXIF_TAG_NAMEN: dict[int, str] = {
    256: "ImageWidth",
    257: "ImageLength",
    258: "BitsPerSample",
    259: "Compression",
    262: "PhotometricInterpretation",
    270: "ImageDescription",
    271: "Make",
    272: "Model",
    282: "XResolution",
    283: "YResolution",
    296: "ResolutionUnit",
    305: "Software",
    306: "DateTime",
    315: "Artist",
    33432: "Copyright",
}

PFLICHT_TAG_IDS: dict[str, int] = {v: k for k, v in EXIF_TAG_NAMEN.items()
                                    if v in PFLICHT_METADATEN}
EMPFOHLEN_TAG_IDS: dict[str, int] = {v: k for k, v in EXIF_TAG_NAMEN.items()
                                      if v in EMPFOHLENE_METADATEN}


def _tiff_tags(img: Image.Image) -> dict[str, object]:
    """Gibt alle vorhandenen TIFF-Tags als {Name: Wert} zurück."""
    gefunden: dict[str, object] = {}
    if hasattr(img, "tag_v2"):
        for tag_id, name in EXIF_TAG_NAMEN.items():
            val = img.tag_v2.get(tag_id)
            if val is not None:
                gefunden[name] = val
    return gefunden


def _exif_tags(img: Image.Image) -> dict[str, object]:
    """Gibt EXIF-Tags für JPEG/andere Formate zurück."""
    gefunden: dict[str, object] = {}
    if hasattr(img, "_getexif"):
        exif = img._getexif() or {}
        for tag_id, name in EXIF_TAG_NAMEN.items():
            val = exif.get(tag_id)
            if val is not None:
                gefunden[name] = val
    # PNG info dict
    for name in PFLICHT_METADATEN + EMPFOHLENE_METADATEN:
        if name in img.info:
            gefunden[name] = img.info[name]
    return gefunden


def analysiere_metadaten(
    img: Image.Image,
    pfad: Path,
) -> list[MetrikErgebnis]:
    """Prüft Pflicht- und empfohlene Metadatenfelder gemäß ISO 19264."""
    ergebnisse: list[MetrikErgebnis] = []

    fmt = (img.format or "").upper()
    if fmt in {"TIFF", "TIF"}:
        tags = _tiff_tags(img)
    else:
        tags = _exif_tags(img)

    # --- Pflichtfelder ---
    fehlende_pflicht: list[str] = []
    for name in PFLICHT_METADATEN:
        if name not in tags:
            fehlende_pflicht.append(name)

    ergebnisse.append(MetrikErgebnis(
        name="pflichtmetadaten",
        bezeichnung="Pflichtmetadaten",
        wert=f"{len(PFLICHT_METADATEN) - len(fehlende_pflicht)}/{len(PFLICHT_METADATEN)}",
        status=Status.BESTANDEN if not fehlende_pflicht else Status.FEHLGESCHLAGEN,
        schwellenwert="Alle Pflichtfelder vorhanden",
        details=(
            "Fehlend: " + ", ".join(fehlende_pflicht)
            if fehlende_pflicht
            else "Alle Pflichtfelder vorhanden."
        ),
    ))

    # --- Empfohlene Felder ---
    fehlende_empfohlen: list[str] = []
    for name in EMPFOHLENE_METADATEN:
        if name not in tags:
            fehlende_empfohlen.append(name)

    ergebnisse.append(MetrikErgebnis(
        name="empfohlene_metadaten",
        bezeichnung="Empfohlene Metadaten",
        wert=f"{len(EMPFOHLENE_METADATEN) - len(fehlende_empfohlen)}/{len(EMPFOHLENE_METADATEN)}",
        status=Status.BESTANDEN if not fehlende_empfohlen else Status.WARNUNG,
        schwellenwert="Alle empfohlenen Felder vorhanden",
        details=(
            "Fehlend: " + ", ".join(fehlende_empfohlen)
            if fehlende_empfohlen
            else "Alle empfohlenen Felder vorhanden."
        ),
    ))

    # --- DateTime-Plausibilität ---
    dt_wert = tags.get("DateTime")
    if dt_wert:
        dt_str = str(dt_wert)
        # EXIF-Format: "YYYY:MM:DD HH:MM:SS"
        gueltig = len(dt_str) >= 19 and dt_str[4] == ":" and dt_str[7] == ":"
        ergebnisse.append(MetrikErgebnis(
            name="datetime_format",
            bezeichnung="Aufnahmedatum (DateTime)",
            wert=dt_str[:19],
            status=Status.BESTANDEN if gueltig else Status.WARNUNG,
            details="" if gueltig else "Ungewöhnliches Datumsformat.",
        ))

    # --- Dateiname-Konvention (Warnung bei Sonderzeichen/Leerzeichen) ---
    name = pfad.name
    sonderzeichen = [c for c in name if not (c.isalnum() or c in "-_. ")]
    if sonderzeichen:
        ergebnisse.append(MetrikErgebnis(
            name="dateiname",
            bezeichnung="Dateiname",
            wert=name,
            status=Status.WARNUNG,
            details=(
                f"Sonderzeichen im Dateinamen: "
                + "".join(set(sonderzeichen))
                + " – für Langzeitarchivierung nur [A-Za-z0-9_.-] empfohlen."
            ),
        ))
    else:
        ergebnisse.append(MetrikErgebnis(
            name="dateiname",
            bezeichnung="Dateiname",
            wert=name,
            status=Status.BESTANDEN,
            details="Dateiname entspricht Archivierungskonventionen.",
        ))

    return ergebnisse
