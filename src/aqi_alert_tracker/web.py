"""FastAPI AQI dashboard, city watchlist API, and EPA calculator endpoint."""

from __future__ import annotations

import html

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from aqi_alert_tracker.config import AqiConfig
from aqi_alert_tracker.models import MonitoredLocation
from aqi_alert_tracker.services.calculator import compute_composite_aqi
from aqi_alert_tracker.services.monitor import AqiMonitor, render_aqi_svg


def create_web_app(
    config: AqiConfig | None = None,
    monitor: AqiMonitor | None = None,
    seed_sample: bool = True,
) -> FastAPI:
    """Create the FastAPI AQI Alert Tracker dashboard."""
    mon = monitor or AqiMonitor(config=config or AqiConfig.from_env())
    if seed_sample:
        mon.seed_defaults()
        if not mon.storage.latest_readings():
            mon.poll_all(use_sample=True)

    app = FastAPI(title="AQI Alert Tracker", version="0.1.0")
    app.state.monitor = mon

    @app.get("/", response_class=HTMLResponse)
    def dashboard() -> str:
        readings = mon.storage.latest_readings()
        alerts = mon.storage.list_alerts(limit=20)
        svg = render_aqi_svg(readings)
        rows = (
            "".join(
                f"<tr><td>{html.escape(r.location)}</td><td><strong>{r.aqi}</strong></td>"
                f"<td>{html.escape(r.category)}</td><td>{html.escape(r.dominant_pollutant)}</td>"
                f"<td>{r.pm25_ugm3 if r.pm25_ugm3 is not None else '-'} µg/m³</td></tr>"
                for r in readings
            )
            or "<tr><td colspan='5'>No AQI readings yet</td></tr>"
        )
        a_items = (
            "".join(
                f"<li><strong>[{html.escape(a.category)}]</strong> {html.escape(a.message)}</li>"
                for a in alerts
            )
            or "<li>No active AQI threshold breaches</li>"
        )
        return (
            "<!doctype html><html><head><meta charset='utf-8'>"
            "<title>AQI Alert Tracker</title>"
            "<style>body{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;"
            "padding:0 1rem;background:#0f172a;color:#e2e8f0}table{width:100%;"
            "border-collapse:collapse;margin:1rem 0}th,td{border:1px solid #334155;"
            "padding:.55rem;text-align:left}th{background:#1e293b}</style></head><body>"
            "<h1>Air Quality Index (AQI) Alert Tracker</h1>"
            f"{svg}<h2>Active Alerts</h2><ul>{a_items}</ul>"
            "<h2>City Readings</h2><table><thead><tr><th>City</th><th>AQI</th>"
            "<th>Category</th><th>Dominant</th><th>PM2.5</th></tr></thead>"
            f"<tbody>{rows}</tbody></table></body></html>"
        )

    @app.get("/api/cities")
    def list_cities() -> dict[str, object]:
        return {"cities": [c.model_dump(mode="json") for c in mon.storage.list_locations()]}

    @app.post("/api/cities")
    def add_city(loc: MonitoredLocation) -> dict[str, object]:
        mon.storage.upsert_location(loc)
        return loc.model_dump(mode="json")

    @app.post("/api/check")
    def run_check(sample: bool = False) -> dict[str, object]:
        readings, alerts = mon.poll_all(use_sample=sample)
        return {
            "readings": [r.model_dump(mode="json") for r in readings],
            "new_alerts": [a.model_dump(mode="json") for a in alerts],
        }

    @app.get("/api/alerts")
    def get_alerts() -> dict[str, object]:
        return {"alerts": [a.model_dump(mode="json") for a in mon.storage.list_alerts()]}

    @app.get("/api/calc")
    def calc_aqi(
        pm25: float | None = None,
        pm10: float | None = None,
        ozone_ppb: float | None = None,
    ) -> dict[str, object]:
        aqi, dom, cat, adv = compute_composite_aqi(pm25, pm10, ozone_ppb)
        return {
            "aqi": aqi,
            "dominant_pollutant": dom,
            "category": cat,
            "health_advice": adv,
        }

    return app
