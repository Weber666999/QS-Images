"""CLI-Einstiegspunkt: qs-images Kommandozeilenprogramm."""

from __future__ import annotations

import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box

from qs_images import __version__
from qs_images.analyzer import analysiere_datei, analysiere_verzeichnis
from qs_images.models import Status
from qs_images.report.generator import erstelle_bericht
from qs_images.standards.iso19264 import ISO_STUFEN

console = Console()

STATUS_FARBE = {
    Status.BESTANDEN: "green",
    Status.WARNUNG: "yellow",
    Status.FEHLGESCHLAGEN: "red",
    Status.NA: "dim",
}

STATUS_SYMBOL = {
    Status.BESTANDEN: "✓",
    Status.WARNUNG: "⚠",
    Status.FEHLGESCHLAGEN: "✗",
    Status.NA: "–",
}

VORLAGENTYPEN = click.Choice(["text", "foto", "fein"], case_sensitive=False)


def _status_markup(status: Status) -> str:
    farbe = STATUS_FARBE[status]
    symbol = STATUS_SYMBOL[status]
    return f"[{farbe}]{symbol} {status.value.capitalize()}[/{farbe}]"


@click.group()
@click.version_option(__version__, prog_name="qs-images")
def main() -> None:
    """QS-Images – Qualitätssicherung für archivale Bildproduktion nach ISO 19264-1:2017."""


@main.command("analysiere")
@click.argument("bilddatei", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--stufe", "-s",
    type=click.IntRange(1, 4),
    default=3,
    show_default=True,
    help="ISO-19264-Zielstufe (1–4).",
)
@click.option(
    "--vorlage", "-v",
    type=VORLAGENTYPEN,
    default="foto",
    show_default=True,
    help="Vorlagentyp für PPI-Anforderung.",
)
@click.option(
    "--bericht", "-b",
    type=click.Path(path_type=Path),
    default=None,
    help="HTML-Bericht speichern unter diesem Pfad.",
)
def cmd_analysiere(bilddatei: Path, stufe: int, vorlage: str, bericht: Path | None) -> None:
    """Analysiert eine einzelne BILDDATEI nach ISO 19264-1:2017."""
    console.print(
        Panel(
            f"[bold]QS-Images[/bold] – ISO 19264-1 Analyse\n"
            f"Datei: [cyan]{bilddatei}[/cyan]\n"
            f"Zielstufe: [bold]{ISO_STUFEN[stufe].bezeichnung}[/bold]",
            expand=False,
        )
    )

    with console.status("Analysiere…"):
        ergebnis = analysiere_datei(bilddatei, stufe, vorlage)

    # Dateiinfo
    di = ergebnis.datei_info
    console.print(
        f"\n[bold]Datei:[/bold] {di.dateiname}  |  "
        f"Format: [cyan]{di.format}[/cyan]  |  "
        f"{di.breite}×{di.hoehe} px  |  "
        f"{di.bittiefe} Bit  |  "
        f"{di.groesse_bytes / 1024 / 1024:.1f} MB"
    )

    # Metriken-Tabelle
    tabelle = Table(box=box.SIMPLE, show_header=True, header_style="bold")
    tabelle.add_column("Metrik", style="white", min_width=35)
    tabelle.add_column("Wert", justify="right", min_width=18)
    tabelle.add_column("Schwellenwert", min_width=20)
    tabelle.add_column("Status", min_width=20)
    tabelle.add_column("Details")

    for m in ergebnis.metriken:
        wert_str = ""
        if m.wert is not None:
            wert_str = f"{m.wert}"
            if m.einheit:
                wert_str += f" {m.einheit}"
        tabelle.add_row(
            m.bezeichnung,
            wert_str,
            m.schwellenwert or "",
            _status_markup(m.status),
            m.details[:60] + "…" if len(m.details) > 60 else m.details,
        )

    console.print(tabelle)

    # Zusammenfassung
    gesamtstatus = ergebnis.gesamtstatus
    farbe = STATUS_FARBE[gesamtstatus]
    console.print(
        f"\n[bold]Gesamtergebnis:[/bold] [{farbe}]{STATUS_SYMBOL[gesamtstatus]} "
        f"{gesamtstatus.value.upper()}[/{farbe}]  |  "
        f"[green]✓ {ergebnis.bestanden}[/green]  "
        f"[yellow]⚠ {ergebnis.warnungen}[/yellow]  "
        f"[red]✗ {ergebnis.fehlgeschlagen}[/red]"
    )

    if ergebnis.fehler:
        for f in ergebnis.fehler:
            console.print(f"[red]Fehler:[/red] {f}")

    # HTML-Bericht
    if bericht:
        from qs_images.models import BatchErgebnis
        batch = BatchErgebnis(
            quellverzeichnis=bilddatei.parent,
            ergebnisse=[ergebnis],
            gesamtdateien=1,
            bestanden=ergebnis.bestanden > 0 and ergebnis.fehlgeschlagen == 0,
            warnungen=ergebnis.warnungen,
            fehlgeschlagen=ergebnis.fehlgeschlagen,
        )
        erstelle_bericht(batch, bericht, iso_zielstufe=stufe)
        console.print(f"\n[bold]Bericht gespeichert:[/bold] [cyan]{bericht}[/cyan]")

    sys.exit(0 if gesamtstatus != Status.FEHLGESCHLAGEN else 1)


@main.command("batch")
@click.argument("verzeichnis", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option("--stufe", "-s", type=click.IntRange(1, 4), default=3, show_default=True)
@click.option("--vorlage", "-v", type=VORLAGENTYPEN, default="foto", show_default=True)
@click.option(
    "--bericht", "-b",
    type=click.Path(path_type=Path),
    default=None,
    help="HTML-Bericht ausgeben.",
)
@click.option(
    "--rekursiv", "-r",
    is_flag=True,
    default=False,
    help="Unterordner einbeziehen.",
)
def cmd_batch(
    verzeichnis: Path,
    stufe: int,
    vorlage: str,
    bericht: Path | None,
    rekursiv: bool,
) -> None:
    """Analysiert alle Bilder in einem VERZEICHNIS (Batch-Modus)."""
    console.print(
        Panel(
            f"[bold]QS-Images Batch[/bold] – ISO 19264-1 Massenanalyse\n"
            f"Verzeichnis: [cyan]{verzeichnis}[/cyan]\n"
            f"Zielstufe: [bold]{ISO_STUFEN[stufe].bezeichnung}[/bold]",
            expand=False,
        )
    )

    with console.status("Analysiere Dateien…"):
        batch = analysiere_verzeichnis(verzeichnis, stufe, vorlage, rekursiv)

    if batch.gesamtdateien == 0:
        console.print("[yellow]Keine unterstützten Bilddateien gefunden.[/yellow]")
        sys.exit(0)

    # Ergebnistabelle
    tabelle = Table(box=box.SIMPLE, show_header=True, header_style="bold")
    tabelle.add_column("Datei", min_width=35)
    tabelle.add_column("Format", width=8)
    tabelle.add_column("PPI", justify="right", width=8)
    tabelle.add_column("Bit", justify="right", width=5)
    tabelle.add_column("✓", justify="right", width=4)
    tabelle.add_column("⚠", justify="right", width=4)
    tabelle.add_column("✗", justify="right", width=4)
    tabelle.add_column("Gesamt", width=20)

    for e in batch.ergebnisse:
        di = e.datei_info
        ppi_metrik = next(
            (m for m in e.metriken if m.name == "x_ppi"),
            None,
        )
        ppi_str = str(ppi_metrik.wert) if ppi_metrik and ppi_metrik.wert else "–"
        tabelle.add_row(
            di.dateiname[:40],
            di.format,
            ppi_str,
            str(di.bittiefe),
            str(e.bestanden),
            str(e.warnungen),
            str(e.fehlgeschlagen),
            _status_markup(e.gesamtstatus),
        )

    console.print(tabelle)

    # Gesamtübersicht
    console.print(
        f"\n[bold]Gesamtübersicht[/bold]: {batch.gesamtdateien} Dateien  |  "
        f"[green]✓ {batch.bestanden} bestanden[/green]  "
        f"[yellow]⚠ {batch.warnungen} Warnungen[/yellow]  "
        f"[red]✗ {batch.fehlgeschlagen} fehlgeschlagen[/red]"
    )

    if bericht:
        erstelle_bericht(batch, bericht, iso_zielstufe=stufe)
        console.print(f"[bold]Bericht gespeichert:[/bold] [cyan]{bericht}[/cyan]")

    sys.exit(0 if batch.fehlgeschlagen == 0 else 1)


@main.command("stufen")
def cmd_stufen() -> None:
    """Zeigt die ISO-19264-1 Qualitätsstufen und ihre Anforderungen."""
    tabelle = Table(
        title="ISO 19264-1:2017 Qualitätsstufen",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold cyan",
    )
    tabelle.add_column("Stufe", justify="center", width=6)
    tabelle.add_column("Bezeichnung", min_width=30)
    tabelle.add_column("PPI Text", justify="right")
    tabelle.add_column("PPI Foto", justify="right")
    tabelle.add_column("PPI Fein", justify="right")
    tabelle.add_column("Bit/Kanal", justify="right")
    tabelle.add_column("Min. SNR", justify="right")
    tabelle.add_column("Max. ΔE", justify="right")

    for nr, s in ISO_STUFEN.items():
        tabelle.add_row(
            str(nr),
            s.bezeichnung,
            str(s.min_ppi_text),
            str(s.min_ppi_foto),
            str(s.min_ppi_fein),
            f"≥ {s.min_bittiefe_farbe}",
            f"≥ {s.min_snr_db} dB",
            f"≤ {s.max_delta_e}",
        )

    console.print(tabelle)
    console.print(
        "\n[dim]Stufe 3 (Archivqualität) ist die empfohlene Mindeststufe "
        "für archivale Masterfiles nach ISO 19264-1:2017.[/dim]"
    )
