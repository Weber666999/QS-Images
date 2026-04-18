"""Test-Fixtures: synthetische Testbilder für Einheitstests."""

from __future__ import annotations

import io
import struct
from pathlib import Path

import numpy as np
import pytest
from PIL import Image


def _icc_srgb_minimal() -> bytes:
    """Minimales synthetisches ICC-Profil (sRGB-Stub) für Tests."""
    # Einfacher 128-Byte-Header + 'desc'-Tag
    header = bytearray(128)
    header[36:40] = b"mntr"        # Klasse
    header[16:20] = b"RGB "        # Farbraum
    # Profile description tag
    desc = b"desc" + b"\x00" * 8 + b"\x00\x00\x00\x05" + b"sRGB" + b"\x00"
    return bytes(header) + desc


@pytest.fixture
def scharfes_rgb_bild(tmp_path: Path) -> Path:
    """Scharfes, gut belichtetes RGB-Bild (300×300, 8-Bit) als TIFF."""
    arr = np.zeros((300, 300, 3), dtype=np.uint8)
    # Schachbrettmuster → hohe Laplace-Varianz (scharf)
    for i in range(0, 300, 20):
        for j in range(0, 300, 20):
            wert = 200 if (i // 20 + j // 20) % 2 == 0 else 50
            arr[i: i + 20, j: j + 20] = wert
    arr[:, :, 1] = arr[:, :, 0] // 2 + 30
    arr[:, :, 2] = 100

    img = Image.fromarray(arr, "RGB")
    img.info["icc_profile"] = _icc_srgb_minimal()

    pfad = tmp_path / "testbild_scharf.tif"
    img.save(
        pfad,
        format="TIFF",
        dpi=(400, 400),
        compression="tiff_lzw",
        icc_profile=_icc_srgb_minimal(),
    )
    return pfad


@pytest.fixture
def unscharfes_bild(tmp_path: Path) -> Path:
    """Stark unscharfes (uniformes) Bild – Laplace-Varianz ≈ 0."""
    arr = np.full((200, 200, 3), 128, dtype=np.uint8)
    img = Image.fromarray(arr, "RGB")
    pfad = tmp_path / "testbild_unscharf.jpg"
    img.save(pfad, format="JPEG", quality=95)
    return pfad


@pytest.fixture
def bild_ohne_icc(tmp_path: Path) -> Path:
    """RGB-Bild ohne eingebettetes ICC-Profil."""
    arr = np.random.randint(30, 220, (100, 100, 3), dtype=np.uint8)
    img = Image.fromarray(arr, "RGB")
    pfad = tmp_path / "ohne_icc.tif"
    img.save(pfad, format="TIFF", dpi=(300, 300))
    return pfad


@pytest.fixture
def bild_niedrige_aufloesung(tmp_path: Path) -> Path:
    """Bild mit nur 72 PPI – unterhalb aller ISO-Schwellenwerte."""
    arr = np.random.randint(20, 240, (100, 100, 3), dtype=np.uint8)
    img = Image.fromarray(arr, "RGB")
    pfad = tmp_path / "niedrige_aufloesung.tif"
    img.save(pfad, format="TIFF", dpi=(72, 72))
    return pfad
