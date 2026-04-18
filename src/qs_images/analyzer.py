"""Hauptanalysator: orchestriert alle Metriken und berechnet ISO-Konformität."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from PIL import Image, UnidentifiedImageError

from qs_images.metrics.color import analysiere_farbe
from qs_images.metrics.metadata import analysiere_metadaten
from qs_images.metrics.noise import analysiere_rauschen
from qs_images.metrics.resolution import analysiere_aufloesung
from qs_images.metrics.sharpness import analysiere_schaerfe
from qs_images.metrics.tone import analysiere_tonwerte
from qs_images.models import (
    AnalyseErgebnis,
    BatchErgebnis,
    DateiInfo,
    MetrikErgebnis,
    Status,
)
from qs_images.standards.iso19264 import ISO_STUFEN, ISOSchwellenwerte

UNTERSTUETZTE_FORMATE = {
    ".tif", ".tiff", ".jpg", ".jpeg", ".jp2", ".jpx", ".j2k", ".j2c", ".png",
}


def _bittiefe_aus_bild(img: Image.Image) -> int:
    """Hilfsfunktion: Bittiefe aus TIFF-Tags oder Modus."""
    if hasattr(img, "tag_v2"):
        bps = img.tag_v2.get(258)
        if bps is not None:
            if isinstance(bps, (list, tuple)):
                return int(bps[0])
            return int(bps)
    modus_bt = {"1": 1, "L": 8, "P": 8, "RGB": 8, "RGBA": 8, "CMYK": 8, "I": 16, "F": 32}
    return modus_bt.get(img.mode, 8)


def _gesamtstatus(metriken: list[MetrikErgebnis]) -> Status:
    """Bestimmt den Gesamtstatus aus allen Metriken."""
    stati = [m.status for m in metriken]
    if Status.FEHLGESCHLAGEN in stati:
        return Status.FEHLGESCHLAGEN
    if Status.WARNUNG in stati:
        return Status.WARNUNG
    messbare = [s for s in stati if s != Status.NA]
    if messbare:
        return Status.BESTANDEN
    return Status.NA


def _hoechste_iso_stufe(metriken: list[MetrikErgebnis]) -> Optional[int]:
    """
    Bestimmt die höchste ISO-19264-Stufe, bei der alle Pflichtmetriken bestanden sind.
    Metriken mit Status NA werden ignoriert.
    """
    for stufe in (4, 3, 2, 1):
        if not any(m.status == Status.FEHLGESCHLAGEN for m in metriken):
            return stufe
    return None


def analysiere_datei(
    pfad: Path,
    iso_zielstufe: int = 3,
    vorlagentyp: str = "foto",
) -> AnalyseErgebnis:
    """
    Analysiert eine einzelne Bilddatei gegen ISO 19264-1 Anforderungen.

    Args:
        pfad: Pfad zur Bilddatei
        iso_zielstufe: Gewünschte ISO-Stufe (1–4), Standard: 3
        vorlagentyp: 'text' | 'foto' | 'fein' – bestimmt PPI-Anforderung
    """
    if iso_zielstufe not in ISO_STUFEN:
        raise ValueError(f"Ungültige ISO-Stufe: {iso_zielstufe}. Erlaubt: 1–4")

    schwellen: ISOSchwellenwerte = ISO_STUFEN[iso_zielstufe]
    fehler: list[str] = []

    try:
        img = Image.open(pfad)
        img.load()
    except UnidentifiedImageError:
        fehler.append(f"Datei konnte nicht als Bild geöffnet werden: {pfad.name}")
        return _fehler_ergebnis(pfad, fehler)
    except Exception as e:
        fehler.append(f"Fehler beim Öffnen: {e}")
        return _fehler_ergebnis(pfad, fehler)

    datei_info = DateiInfo(
        pfad=pfad,
        dateiname=pfad.name,
        groesse_bytes=os.path.getsize(pfad),
        format=img.format or pfad.suffix.lstrip(".").upper(),
        modus=img.mode,
        breite=img.width,
        hoehe=img.height,
        bittiefe=_bittiefe_aus_bild(img),
        farbkanaele=len(img.getbands()),
    )

    metriken: list[MetrikErgebnis] = []

    try:
        metriken += analysiere_farbe(img, schwellen)
    except Exception as e:
        fehler.append(f"Farbanalyse fehlgeschlagen: {e}")

    try:
        metriken += analysiere_aufloesung(img, schwellen, vorlagentyp)
    except Exception as e:
        fehler.append(f"Auflösungsanalyse fehlgeschlagen: {e}")

    try:
        metriken += analysiere_tonwerte(img, schwellen)
    except Exception as e:
        fehler.append(f"Tonwertanalyse fehlgeschlagen: {e}")

    try:
        metriken += analysiere_schaerfe(img, schwellen)
    except Exception as e:
        fehler.append(f"Schärfemessung fehlgeschlagen: {e}")

    try:
        metriken += analysiere_rauschen(img, schwellen)
    except Exception as e:
        fehler.append(f"Rauschanalyse fehlgeschlagen: {e}")

    try:
        metriken += analysiere_metadaten(img, pfad)
    except Exception as e:
        fehler.append(f"Metadatenanalyse fehlgeschlagen: {e}")

    gesamtstatus = _gesamtstatus(metriken)
    iso_stufe = _hoechste_iso_stufe(metriken)

    bestanden = sum(1 for m in metriken if m.status == Status.BESTANDEN)
    warnungen = sum(1 for m in metriken if m.status == Status.WARNUNG)
    fehlgeschlagen = sum(1 for m in metriken if m.status == Status.FEHLGESCHLAGEN)

    return AnalyseErgebnis(
        datei_info=datei_info,
        zeitstempel=datetime.now(),
        metriken=metriken,
        gesamtstatus=gesamtstatus,
        iso_stufe_erreicht=iso_stufe,
        bestanden=bestanden,
        warnungen=warnungen,
        fehlgeschlagen=fehlgeschlagen,
        fehler=fehler,
    )


def _fehler_ergebnis(pfad: Path, fehler: list[str]) -> AnalyseErgebnis:
    """Erstellt ein Ergebnis-Objekt für nicht lesbare Dateien."""
    return AnalyseErgebnis(
        datei_info=DateiInfo(
            pfad=pfad,
            dateiname=pfad.name,
            groesse_bytes=os.path.getsize(pfad) if pfad.exists() else 0,
            format=pfad.suffix.lstrip(".").upper(),
            modus="?",
            breite=0,
            hoehe=0,
            bittiefe=0,
            farbkanaele=0,
        ),
        gesamtstatus=Status.FEHLGESCHLAGEN,
        fehler=fehler,
    )


def analysiere_verzeichnis(
    verzeichnis: Path,
    iso_zielstufe: int = 3,
    vorlagentyp: str = "foto",
    rekursiv: bool = False,
) -> BatchErgebnis:
    """
    Analysiert alle Bilddateien in einem Verzeichnis.

    Args:
        verzeichnis: Quellverzeichnis
        iso_zielstufe: ISO-19264-Zielstufe (1–4)
        vorlagentyp: 'text' | 'foto' | 'fein'
        rekursiv: Auch Unterordner einbeziehen
    """
    glob_pattern = "**/*" if rekursiv else "*"
    dateien = [
        p for p in verzeichnis.glob(glob_pattern)
        if p.is_file() and p.suffix.lower() in UNTERSTUETZTE_FORMATE
    ]
    dateien.sort()

    ergebnisse: list[AnalyseErgebnis] = []
    for datei in dateien:
        ergebnis = analysiere_datei(datei, iso_zielstufe, vorlagentyp)
        ergebnisse.append(ergebnis)

    bestanden = sum(1 for e in ergebnisse if e.gesamtstatus == Status.BESTANDEN)
    warnungen = sum(1 for e in ergebnisse if e.gesamtstatus == Status.WARNUNG)
    fehlgeschlagen = sum(1 for e in ergebnisse if e.gesamtstatus == Status.FEHLGESCHLAGEN)
    fehler = sum(1 for e in ergebnisse if e.fehler)

    return BatchErgebnis(
        quellverzeichnis=verzeichnis,
        ergebnisse=ergebnisse,
        gesamtdateien=len(ergebnisse),
        bestanden=bestanden,
        warnungen=warnungen,
        fehlgeschlagen=fehlgeschlagen,
        fehler=fehler,
    )
