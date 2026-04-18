"""Einheitstests für alle Metriken und den Analysator."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from qs_images.analyzer import analysiere_datei
from qs_images.metrics.color import analysiere_farbe, _bittiefe_aus_bild
from qs_images.metrics.noise import analysiere_rauschen, _rauschen_sigma
from qs_images.metrics.resolution import ppi_aus_bild, analysiere_aufloesung
from qs_images.metrics.sharpness import analysiere_schaerfe, _laplace_varianz
from qs_images.metrics.tone import analysiere_tonwerte
from qs_images.models import Status
from qs_images.standards.iso19264 import ISO_STUFEN


STUFE2 = ISO_STUFEN[2]
STUFE3 = ISO_STUFEN[3]


# ── Auflösung ───────────────────────────────────────────────────────────────

class TestAufloesung:
    def test_ppi_aus_tiff_mit_400_dpi(self, scharfes_rgb_bild: Path) -> None:
        img = Image.open(scharfes_rgb_bild)
        x, y = ppi_aus_bild(img)
        assert x is not None and abs(x - 400) < 2
        assert y is not None and abs(y - 400) < 2

    def test_niedrige_aufloesung_fehlschlaegt_stufe2(self, bild_niedrige_aufloesung: Path) -> None:
        img = Image.open(bild_niedrige_aufloesung)
        metriken = analysiere_aufloesung(img, STUFE2, "foto")
        x_metrik = next(m for m in metriken if m.name == "x_ppi")
        assert x_metrik.status == Status.FEHLGESCHLAGEN

    def test_400ppi_besteht_stufe2(self, scharfes_rgb_bild: Path) -> None:
        img = Image.open(scharfes_rgb_bild)
        metriken = analysiere_aufloesung(img, STUFE2, "foto")
        x_metrik = next(m for m in metriken if m.name == "x_ppi")
        assert x_metrik.status == Status.BESTANDEN

    def test_400ppi_fehlschlaegt_stufe3_foto(self, scharfes_rgb_bild: Path) -> None:
        img = Image.open(scharfes_rgb_bild)
        metriken = analysiere_aufloesung(img, STUFE3, "foto")
        x_metrik = next(m for m in metriken if m.name == "x_ppi")
        # Stufe 3 Foto: min 600 PPI → 400 PPI schlägt fehl
        assert x_metrik.status == Status.FEHLGESCHLAGEN


# ── Farbe / ICC-Profil ───────────────────────────────────────────────────────

class TestFarbe:
    def test_icc_vorhanden_besteht(self, scharfes_rgb_bild: Path) -> None:
        img = Image.open(scharfes_rgb_bild)
        metriken = analysiere_farbe(img, STUFE2)
        icc = next(m for m in metriken if m.name == "icc_profil")
        assert icc.status == Status.BESTANDEN

    def test_kein_icc_fehlschlaegt(self, bild_ohne_icc: Path) -> None:
        img = Image.open(bild_ohne_icc)
        metriken = analysiere_farbe(img, STUFE2)
        icc = next(m for m in metriken if m.name == "icc_profil")
        assert icc.status == Status.FEHLGESCHLAGEN

    def test_8bit_besteht_stufe2(self, scharfes_rgb_bild: Path) -> None:
        img = Image.open(scharfes_rgb_bild)
        metriken = analysiere_farbe(img, STUFE2)
        bt = next(m for m in metriken if m.name == "bittiefe")
        assert bt.status == Status.BESTANDEN

    def test_8bit_fehlschlaegt_stufe3(self, scharfes_rgb_bild: Path) -> None:
        img = Image.open(scharfes_rgb_bild)
        metriken = analysiere_farbe(img, STUFE3)
        bt = next(m for m in metriken if m.name == "bittiefe")
        # Stufe 3 benötigt 16-Bit/Kanal
        assert bt.status == Status.FEHLGESCHLAGEN

    def test_bittiefe_aus_rgb(self) -> None:
        img = Image.new("RGB", (10, 10))
        assert _bittiefe_aus_bild(img) == 8


# ── Schärfe ──────────────────────────────────────────────────────────────────

class TestSchaerfe:
    def test_schachbrett_hat_hohe_varianz(self) -> None:
        arr = np.tile([[0, 255], [255, 0]], (50, 50)).astype(np.float32)
        varianz = _laplace_varianz(arr)
        assert varianz > 100

    def test_uniforms_bild_hat_nullvarianz(self) -> None:
        arr = np.full((50, 50), 128, dtype=np.float32)
        varianz = _laplace_varianz(arr)
        assert varianz < 1.0

    def test_scharfes_bild_besteht_stufe1(self, scharfes_rgb_bild: Path) -> None:
        img = Image.open(scharfes_rgb_bild)
        metriken = analysiere_schaerfe(img, ISO_STUFEN[1])
        score_m = next(m for m in metriken if m.name == "schaerfe_score")
        assert score_m.status == Status.BESTANDEN

    def test_unscharfes_bild_fehlschlaegt(self, unscharfes_bild: Path) -> None:
        img = Image.open(unscharfes_bild)
        metriken = analysiere_schaerfe(img, STUFE2)
        score_m = next(m for m in metriken if m.name == "schaerfe_score")
        assert score_m.status in (Status.FEHLGESCHLAGEN, Status.WARNUNG)


# ── Rauschen ────────────────────────────────────────────────────────────────

class TestRauschen:
    def test_rauschfreies_bild_hat_niedriges_sigma(self) -> None:
        arr = np.full((100, 100), 128, dtype=np.float32)
        sigma = _rauschen_sigma(arr)
        assert sigma < 1.0

    def test_stark_verrauschtes_bild_erkennt_rauschen(self) -> None:
        rng = np.random.default_rng(42)
        arr = rng.normal(128, 20, (200, 200)).clip(0, 255).astype(np.float32)
        sigma = _rauschen_sigma(arr)
        assert sigma > 5.0

    def test_snr_vorhanden_in_metriken(self, scharfes_rgb_bild: Path) -> None:
        img = Image.open(scharfes_rgb_bild)
        metriken = analysiere_rauschen(img, STUFE2)
        assert any(m.name == "snr_db" for m in metriken)


# ── Tonwerte ─────────────────────────────────────────────────────────────────

class TestTonwerte:
    def test_clipping_erkennt_vollweiss(self) -> None:
        arr = np.full((100, 100, 3), 255, dtype=np.uint8)
        img = Image.fromarray(arr, "RGB")
        metriken = analysiere_tonwerte(img, STUFE2)
        hl = next(m for m in metriken if m.name == "highlight_clipping")
        assert hl.status == Status.FEHLGESCHLAGEN

    def test_gutes_bild_besteht_clipping(self, scharfes_rgb_bild: Path) -> None:
        img = Image.open(scharfes_rgb_bild)
        metriken = analysiere_tonwerte(img, STUFE2)
        shadow = next(m for m in metriken if m.name == "shadow_clipping")
        assert shadow.status == Status.BESTANDEN

    def test_dynamikumfang_vorhanden(self, scharfes_rgb_bild: Path) -> None:
        img = Image.open(scharfes_rgb_bild)
        metriken = analysiere_tonwerte(img, STUFE2)
        dyn = next(m for m in metriken if m.name == "dynamikumfang")
        assert dyn.wert is not None and isinstance(dyn.wert, float)


# ── Vollständige Analyse ──────────────────────────────────────────────────────

class TestAnalysator:
    def test_gute_datei_hat_ergebnis(self, scharfes_rgb_bild: Path) -> None:
        ergebnis = analysiere_datei(scharfes_rgb_bild, iso_zielstufe=2)
        assert ergebnis.datei_info.dateiname == "testbild_scharf.tif"
        assert len(ergebnis.metriken) > 0
        assert ergebnis.gesamtstatus != Status.NA

    def test_nicht_existierende_datei_gibt_fehler(self, tmp_path: Path) -> None:
        pfad = tmp_path / "existiert_nicht.tif"
        pfad.touch()  # leere Datei
        ergebnis = analysiere_datei(pfad, iso_zielstufe=2)
        assert ergebnis.gesamtstatus == Status.FEHLGESCHLAGEN
        assert len(ergebnis.fehler) > 0

    def test_stufe1_weniger_streng_als_stufe3(self, scharfes_rgb_bild: Path) -> None:
        e1 = analysiere_datei(scharfes_rgb_bild, iso_zielstufe=1)
        e3 = analysiere_datei(scharfes_rgb_bild, iso_zielstufe=3)
        # Stufe 3 muss mindestens so viele Fehlschläge produzieren wie Stufe 1
        assert e3.fehlgeschlagen >= e1.fehlgeschlagen
