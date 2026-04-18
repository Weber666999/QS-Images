"""Datenmodelle für QS-Ergebnisse."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional, Union

from pydantic import BaseModel, Field


class Status(str, Enum):
    BESTANDEN = "bestanden"
    WARNUNG = "warnung"
    FEHLGESCHLAGEN = "fehlgeschlagen"
    NA = "n/a"


class MetrikErgebnis(BaseModel):
    name: str
    bezeichnung: str  # Deutschsprachige Bezeichnung
    wert: Optional[Union[float, str, int, bool]] = None
    einheit: Optional[str] = None
    status: Status
    schwellenwert: Optional[str] = None
    details: str = ""


class DateiInfo(BaseModel):
    pfad: Path
    dateiname: str
    groesse_bytes: int
    format: str
    modus: str  # RGB, L, CMYK etc.
    breite: int
    hoehe: int
    bittiefe: int
    farbkanaele: int


class AnalyseErgebnis(BaseModel):
    datei_info: DateiInfo
    zeitstempel: datetime = Field(default_factory=datetime.now)
    metriken: list[MetrikErgebnis] = []
    gesamtstatus: Status = Status.NA
    iso_stufe_erreicht: Optional[int] = None  # 1-4
    bestanden: int = 0
    warnungen: int = 0
    fehlgeschlagen: int = 0
    fehler: list[str] = []


class BatchErgebnis(BaseModel):
    zeitstempel: datetime = Field(default_factory=datetime.now)
    quellverzeichnis: Path
    ergebnisse: list[AnalyseErgebnis] = []
    gesamtdateien: int = 0
    bestanden: int = 0
    warnungen: int = 0
    fehlgeschlagen: int = 0
    fehler: int = 0
