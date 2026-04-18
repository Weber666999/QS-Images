"""HTML-Berichtgenerierung mit Jinja2."""

from __future__ import annotations

import importlib.resources
from pathlib import Path

from jinja2 import Environment, PackageLoader, select_autoescape

from qs_images.models import BatchErgebnis, Status
from qs_images.standards.iso19264 import ISO_STUFEN


def erstelle_bericht(
    batch: BatchErgebnis,
    ausgabepfad: Path,
    iso_zielstufe: int = 3,
) -> None:
    """Generiert einen HTML-QS-Bericht und speichert ihn unter ausgabepfad."""
    env = Environment(
        loader=PackageLoader("qs_images", "report/templates"),
        autoescape=select_autoescape(["html", "j2"]),
    )

    env.filters["status_klasse"] = _status_klasse
    env.filters["status_symbol"] = _status_symbol
    env.filters["groesse_human"] = _groesse_human

    template = env.get_template("report.html.j2")

    kontext = {
        "batch": batch,
        "iso_stufe": ISO_STUFEN.get(iso_zielstufe),
        "iso_zielstufe": iso_zielstufe,
        "status_bestanden": Status.BESTANDEN,
        "status_warnung": Status.WARNUNG,
        "status_fehlgeschlagen": Status.FEHLGESCHLAGEN,
        "status_na": Status.NA,
    }

    ausgabepfad.parent.mkdir(parents=True, exist_ok=True)
    ausgabepfad.write_text(template.render(**kontext), encoding="utf-8")


def _status_klasse(status: Status) -> str:
    return {
        Status.BESTANDEN: "bestanden",
        Status.WARNUNG: "warnung",
        Status.FEHLGESCHLAGEN: "fehlgeschlagen",
        Status.NA: "na",
    }.get(status, "na")


def _status_symbol(status: Status) -> str:
    return {
        Status.BESTANDEN: "✓",
        Status.WARNUNG: "⚠",
        Status.FEHLGESCHLAGEN: "✗",
        Status.NA: "–",
    }.get(status, "–")


def _groesse_human(bytes_: int) -> str:
    if bytes_ < 1024:
        return f"{bytes_} B"
    if bytes_ < 1024 ** 2:
        return f"{bytes_ / 1024:.1f} KB"
    if bytes_ < 1024 ** 3:
        return f"{bytes_ / 1024 ** 2:.1f} MB"
    return f"{bytes_ / 1024 ** 3:.2f} GB"
