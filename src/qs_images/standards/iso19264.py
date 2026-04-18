"""
ISO 19264-1:2017 – Archivierung von Kulturgut – Scannen von Kulturgut.
Qualitätsanforderungen und Schwellenwerte.

Quelle: ISO 19264-1:2017 sowie FADGI Technical Guidelines for Digitizing
Cultural Heritage Materials (ergänzend).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ISOSchwellenwerte:
    """Schwellenwerte einer ISO-19264-Qualitätsstufe."""

    stufe: int
    bezeichnung: str

    # Räumliche Auflösung in PPI (Samples per inch)
    min_ppi_text: int        # Schrift/Textdokumente
    min_ppi_foto: int        # Fotografien, Halbtonvorlagen
    min_ppi_fein: int        # Feine Details, Grafiken, Karten

    # Bittiefe
    min_bittiefe_grau: int   # Graustufen-Bilder (Bit pro Kanal)
    min_bittiefe_farbe: int  # Farb-Bilder (Bit pro Kanal)

    # Tonwiedergabe (vereinfacht ohne Testtafel – Clipping-Toleranz)
    max_clipping_pct: float  # Max. akzeptabler Anteil geclippter Pixel (%)

    # Dynamikumfang (normiert 0.0–1.0, gemessen über 5.–95. Perzentil)
    min_dynamik: float

    # Schärfe (normierter Laplace-Varianz-Score 0.0–1.0)
    min_schaerfe: float

    # Rauschen (geschätztes SNR in dB)
    min_snr_db: float

    # Farbwiedergabe ΔE00 (nur mit IT8/ColorChecker-Testtafel messbar)
    max_delta_e: float


ISO_STUFEN: dict[int, ISOSchwellenwerte] = {
    1: ISOSchwellenwerte(
        stufe=1,
        bezeichnung="Stufe 1 – Grundanforderung",
        min_ppi_text=200,
        min_ppi_foto=300,
        min_ppi_fein=400,
        min_bittiefe_grau=8,
        min_bittiefe_farbe=8,
        max_clipping_pct=2.0,
        min_dynamik=0.40,
        min_schaerfe=0.20,
        min_snr_db=25.0,
        max_delta_e=10.0,
    ),
    2: ISOSchwellenwerte(
        stufe=2,
        bezeichnung="Stufe 2 – Standardqualität",
        min_ppi_text=300,
        min_ppi_foto=400,
        min_ppi_fein=600,
        min_bittiefe_grau=8,
        min_bittiefe_farbe=8,
        max_clipping_pct=1.0,
        min_dynamik=0.55,
        min_schaerfe=0.40,
        min_snr_db=35.0,
        max_delta_e=6.0,
    ),
    3: ISOSchwellenwerte(
        stufe=3,
        bezeichnung="Stufe 3 – Archivqualität (empfohlen)",
        min_ppi_text=400,
        min_ppi_foto=600,
        min_ppi_fein=800,
        min_bittiefe_grau=16,
        min_bittiefe_farbe=16,
        max_clipping_pct=0.5,
        min_dynamik=0.65,
        min_schaerfe=0.55,
        min_snr_db=45.0,
        max_delta_e=3.0,
    ),
    4: ISOSchwellenwerte(
        stufe=4,
        bezeichnung="Stufe 4 – Höchstqualität",
        min_ppi_text=600,
        min_ppi_foto=800,
        min_ppi_fein=1200,
        min_bittiefe_grau=16,
        min_bittiefe_farbe=16,
        max_clipping_pct=0.2,
        min_dynamik=0.75,
        min_schaerfe=0.70,
        min_snr_db=55.0,
        max_delta_e=1.5,
    ),
}

# Zulässige Archivformate (Masterformat)
ARCHIV_FORMATE = {"TIFF", "TIF", "JP2", "JPX", "J2K", "J2C"}

# Akzeptable Formate (Derivate)
AKZEPTIERTE_FORMATE = ARCHIV_FORMATE | {"JPEG", "JPG", "PNG"}

# Pflicht-EXIF-Felder für Archivbilder
PFLICHT_METADATEN = [
    "XResolution",
    "YResolution",
    "ResolutionUnit",
    "BitsPerSample",
]

# Empfohlene Metadaten-Felder
EMPFOHLENE_METADATEN = [
    "ImageDescription",
    "Artist",
    "Copyright",
    "DateTime",
    "Software",
    "Make",
    "Model",
]

# Zulässige Komprimierungsarten für TIFF-Masterfiles
TIFF_KOMPRIMIERUNG_OK = {
    1: "Unkomprimiert",
    5: "LZW (verlustfrei)",
    8: "Deflate/ZIP (verlustfrei)",
    32946: "Deflate/ZIP (verlustfrei)",
}

TIFF_KOMPRIMIERUNG_WARN = {
    6: "JPEG (verlustbehaftet – nicht für Masterfiles empfohlen)",
    7: "JPEG (verlustbehaftet – nicht für Masterfiles empfohlen)",
}
