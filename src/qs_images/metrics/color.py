"""Farbanalyse: ICC-Profil, Farbraum, Bittiefe, Komprimierung."""

from __future__ import annotations

from PIL import Image

from qs_images.models import MetrikErgebnis, Status
from qs_images.standards.iso19264 import (
    ARCHIV_FORMATE,
    TIFF_KOMPRIMIERUNG_OK,
    TIFF_KOMPRIMIERUNG_WARN,
    ISOSchwellenwerte,
)


def _bittiefe_aus_bild(img: Image.Image) -> int:
    """Gibt die Bittiefe pro Kanal zurück."""
    # TIFF: BitsPerSample-Tag (258)
    if hasattr(img, "tag_v2"):
        bps = img.tag_v2.get(258)
        if bps is not None:
            if isinstance(bps, (list, tuple)):
                return int(bps[0])
            return int(bps)

    # Modus-basiert als Fallback
    modus_bittiefe = {
        "1": 1,
        "L": 8,
        "P": 8,
        "RGB": 8,
        "RGBA": 8,
        "CMYK": 8,
        "YCbCr": 8,
        "LAB": 8,
        "HSV": 8,
        "I": 32,    # Pillow repräsentiert 16-Bit-TIFF oft als 32-Bit-Int
        "F": 32,
        "I;16": 16,
        "I;16B": 16,
        "I;16L": 16,
        "I;32": 32,
    }
    return modus_bittiefe.get(img.mode, 8)


def _icc_profil_info(img: Image.Image) -> tuple[bool, str]:
    """Gibt (vorhanden, Profilname) zurück."""
    icc = img.info.get("icc_profile")
    if not icc:
        return False, ""
    # Versuche Profilbeschreibung aus ICC-Daten zu lesen (Offset 128, 4 bytes = 'desc')
    try:
        idx = icc.find(b"desc")
        if idx >= 0 and idx + 12 < len(icc):
            laenge = int.from_bytes(icc[idx + 8: idx + 12], "big")
            name_bytes = icc[idx + 12: idx + 12 + laenge]
            name = name_bytes.rstrip(b"\x00").decode("latin-1", errors="replace")
            return True, name[:80]
    except Exception:
        pass
    return True, "unbekanntes ICC-Profil"


def analysiere_farbe(
    img: Image.Image,
    schwellen: ISOSchwellenwerte,
) -> list[MetrikErgebnis]:
    """Prüft Farbmodus, Bittiefe, ICC-Profil und Dateiformat."""
    ergebnisse: list[MetrikErgebnis] = []

    # --- Dateiformat ---
    fmt = (img.format or "").upper()
    if fmt in ARCHIV_FORMATE:
        fmt_status = Status.BESTANDEN
        fmt_detail = "Geeignetes Archivformat."
    else:
        fmt_status = Status.WARNUNG
        fmt_detail = (
            f"'{fmt}' ist kein empfohlenes Archivformat. "
            "Für Masterfiles: TIFF oder JPEG2000 verwenden."
        )
    ergebnisse.append(MetrikErgebnis(
        name="dateiformat",
        bezeichnung="Dateiformat",
        wert=fmt or "unbekannt",
        status=fmt_status,
        schwellenwert="TIFF oder JPEG2000",
        details=fmt_detail,
    ))

    # --- TIFF-Komprimierung prüfen ---
    if fmt in {"TIFF", "TIF"} and hasattr(img, "tag_v2"):
        komprimierung_tag = img.tag_v2.get(259, 1)
        if isinstance(komprimierung_tag, (list, tuple)):
            komprimierung_tag = komprimierung_tag[0]
        komprimierung_id = int(komprimierung_tag)

        if komprimierung_id in TIFF_KOMPRIMIERUNG_OK:
            k_status = Status.BESTANDEN
            k_detail = TIFF_KOMPRIMIERUNG_OK[komprimierung_id]
        elif komprimierung_id in TIFF_KOMPRIMIERUNG_WARN:
            k_status = Status.WARNUNG
            k_detail = TIFF_KOMPRIMIERUNG_WARN[komprimierung_id]
        else:
            k_status = Status.WARNUNG
            k_detail = f"Unbekannte Komprimierung (ID {komprimierung_id})."

        ergebnisse.append(MetrikErgebnis(
            name="tiff_komprimierung",
            bezeichnung="TIFF-Komprimierung",
            wert=k_detail.split(" –")[0],
            status=k_status,
            schwellenwert="Unkomprimiert oder LZW/Deflate",
            details=k_detail,
        ))

    # --- Farbmodus ---
    modus = img.mode
    farb_ok = modus in ("RGB", "RGBA", "CMYK", "LAB", "YCbCr", "I", "I;16", "I;16B")
    grau_ok = modus in ("L", "I", "I;16", "F")
    if farb_ok or grau_ok:
        m_status = Status.BESTANDEN
        m_detail = ""
    elif modus == "P":
        m_status = Status.WARNUNG
        m_detail = "Paletten-Modus (P) – für Archivierung in RGB oder Graustufen konvertieren."
    else:
        m_status = Status.WARNUNG
        m_detail = f"Ungewöhnlicher Modus '{modus}'."

    ergebnisse.append(MetrikErgebnis(
        name="farbmodus",
        bezeichnung="Farbmodus",
        wert=modus,
        status=m_status,
        schwellenwert="RGB, CMYK oder Graustufen",
        details=m_detail,
    ))

    # --- Bittiefe ---
    bittiefe = _bittiefe_aus_bild(img)
    ist_grau = modus in ("L", "I", "I;16", "F", "1")
    min_bt = schwellen.min_bittiefe_grau if ist_grau else schwellen.min_bittiefe_farbe

    bt_status = Status.BESTANDEN if bittiefe >= min_bt else Status.FEHLGESCHLAGEN
    ergebnisse.append(MetrikErgebnis(
        name="bittiefe",
        bezeichnung="Bittiefe pro Kanal",
        wert=bittiefe,
        einheit="Bit",
        status=bt_status,
        schwellenwert=f"≥ {min_bt} Bit",
        details=f"Modus: {modus}",
    ))

    # --- ICC-Profil ---
    icc_vorhanden, icc_name = _icc_profil_info(img)
    if icc_vorhanden:
        icc_status = Status.BESTANDEN
        icc_detail = icc_name
    else:
        icc_status = Status.FEHLGESCHLAGEN
        icc_detail = (
            "Kein ICC-Profil eingebettet. "
            "Für farbverbindliche Archivierung ist ein eingebettetes ICC-Profil Pflicht."
        )
    ergebnisse.append(MetrikErgebnis(
        name="icc_profil",
        bezeichnung="ICC-Farbprofil",
        wert="eingebettet" if icc_vorhanden else "fehlt",
        status=icc_status,
        schwellenwert="ICC-Profil eingebettet",
        details=icc_detail,
    ))

    # --- Anzahl Kanäle ---
    kanaele = len(img.getbands())
    ergebnisse.append(MetrikErgebnis(
        name="farbkanaele",
        bezeichnung="Farbkanäle",
        wert=kanaele,
        status=Status.NA,
        details=", ".join(img.getbands()),
    ))

    return ergebnisse
