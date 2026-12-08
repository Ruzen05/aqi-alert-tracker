"""Typer + Rich CLI for monitoring AQI feeds and threshold alerts."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from aqi_alert_tracker.config import AqiConfig
from aqi_alert_tracker.models import MonitoredLocation
from aqi_alert_tracker.services.calculator import compute_composite_aqi
from aqi_alert_tracker.services.monitor import AqiMonitor
from aqi_alert_tracker.web import create_web_app

app = typer.Typer(
    name="aqi-watch",
    help="Track air quality levels and trigger alerts above AQI thresholds.",
    no_args_is_help=True,
)
console = Console()


def _make_monitor(db_path: Path | None) -> AqiMonitor:
    cfg = AqiConfig.from_env()
    if db_path is not None:
        cfg = cfg.model_copy(update={"db_path": db_path})
    return AqiMonitor(config=cfg)


@app.command("add-city")
def add_city(
    name: Annotated[str, typer.Argument()],
    lat: Annotated[float, typer.Argument()],
    lon: Annotated[float, typer.Argument()],
    threshold: Annotated[int, typer.Option()] = 150,
    db_path: Annotated[Path | None, typer.Option()] = None,
) -> None:
    """Register a city and custom AQI alert threshold."""
    mon = _make_monitor(db_path)
    mon.storage.upsert_location(
        MonitoredLocation(name=name, latitude=lat, longitude=lon, threshold_aqi=threshold)
    )
    console.print(f"[green]Added {name}[/green] (threshold AQI >= {threshold})")


@app.command()
def calc(
    pm25: Annotated[float | None, typer.Option()] = None,
    pm10: Annotated[float | None, typer.Option()] = None,
    ozone: Annotated[float | None, typer.Option()] = None,
) -> None:
    """Compute US-EPA composite AQI from pollutant concentrations."""
    aqi, dom, cat, adv = compute_composite_aqi(pm25, pm10, ozone)
    console.print(f"AQI=[bold cyan]{aqi}[/bold cyan] ({cat}) | Dominant={dom}\n{adv}")


@app.command()
def demo(db_path: Annotated[Path | None, typer.Option()] = None) -> None:
    """Run an offline multi-city AQI survey and print threshold alerts."""
    mon = _make_monitor(db_path)
    mon.seed_defaults()
    readings, alerts = mon.poll_all(use_sample=True)

    table = Table(title="City Air Quality Snapshot")
    table.add_column("City", style="cyan")
    table.add_column("AQI", justify="right")
    table.add_column("Category")
    table.add_column("Dominant")
    table.add_column("PM2.5", justify="right")
    for r in readings:
        table.add_row(r.location, str(r.aqi), r.category, r.dominant_pollutant, f"{r.pm25_ugm3}")
    console.print(table)
    for a in alerts:
        console.print(f"[bold red]{a.message}[/bold red]")


@app.command()
def serve(
    host: Annotated[str, typer.Option()] = "127.0.0.1",
    port: Annotated[int, typer.Option()] = 8000,
) -> None:
    """Launch the FastAPI AQI Alert Tracker dashboard."""
    uvicorn.run(create_web_app(), host=host, port=port)
